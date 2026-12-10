"""Train, select, calibrate (T-15.2, T-15.3) and evaluate once (T-15.4, T-15.5) the 10-year models.

``train`` uses only the train, validation and calibration splits. ``evaluate`` is the only code
that reads the test split; it refuses to run twice unless explicitly allowed (the test split is
read once). Every number is labelled as coming from the simulated cohort (D-048).
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from heartguard.cohort import metrics
from heartguard.cohort.dataset import CVD, SurvivalData, assign_splits, survival_data
from heartguard.cohort.generate import levels_from_manifest, resolve_inputs, true_risk
from heartguard.cohort.models import CifModel, make
from heartguard.cohort.store import StoredCohort, read_cohort
from heartguard.config.cohort_config import load_cohort_config
from heartguard.config.cohort_model_config import CohortModelConfig, load_cohort_model_config
from heartguard.config.settings import Settings
from heartguard.errors import ArtifactError, ReevaluationRefused, TrainingError
from heartguard.risk.who_cvd import RiskInput, WhoCvdEngine, load_who_cvd_config

REPORT_DIR = "cohort"
ARTIFACT_DIR = "cohort_models"
MODEL_FILE = "model.joblib"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def suffix(landmark: int) -> str:
    """File-name suffix: none for the baseline model, ``_L<n>`` for landmark models."""
    return "" if landmark == 0 else f"_L{landmark}"


def _prepare(
    settings: Settings, landmark: int = 0
) -> tuple[CohortModelConfig, StoredCohort, SurvivalData, np.ndarray, int]:
    """Data for one landmark and each person's split. The split is always decided at the
    baseline, so a person stays in the same split for every landmark (no leakage between them)."""
    config = load_cohort_model_config(settings)
    if landmark not in config.landmarks:
        raise TrainingError(
            f"landmark {landmark} is not configured (landmarks: {config.landmarks})"
        )
    stored = read_cohort(settings, config.cohort)
    if stored.manifest.sample:
        raise TrainingError(f"cohort '{config.cohort}' is a sample; generate the full cohort first")
    base = survival_data(config, stored)
    split0 = assign_splits(config, base)
    if landmark == 0:
        return config, stored, base, split0, config.horizon_years
    data = survival_data(config, stored, landmark)
    split = pd.Series(split0, index=base.person_id).loc[data.person_id].to_numpy()
    return config, stored, data, split, config.horizon_years - landmark


def scores(model_cif: np.ndarray, data: SurvivalData, horizon: int, bins: int) -> dict[str, Any]:
    g = metrics.censoring_survival(data.time, data.cause, horizon)
    p = model_cif[:, -1]
    return {
        "integrated_brier": round(metrics.integrated_brier(model_cif, data.time, data.cause, g), 6),
        "brier_10y": round(metrics.brier(p, data.time, data.cause, float(horizon), g), 6),
        "auc_10y": round(metrics.auc_at(p, data.time, data.cause, float(horizon), g), 4),
        "c_index": round(metrics.c_index(p, data.time, data.cause, float(horizon)), 4),
        "calibration": metrics.calibration(p, data.time, data.cause, float(horizon), g, bins),
    }


# --- training (T-15.2, T-15.3) --------------------------------------------------------------


def train(settings: Settings, landmark: int = 0) -> dict[str, Any]:
    """Fit every candidate on train, select on validation, calibrate on the calibration split."""
    config, stored, data, split, h = _prepare(settings, landmark)
    bins = config.evaluation.deciles
    train_data = data.subset(split == "train")
    valid = data.subset(split == "validation")
    calib = data.subset(split == "calibration")
    fitted: dict[str, CifModel] = {}
    comparison = {}
    for name, params in config.candidates.items():
        model = make(name, h, params).fit(train_data)
        fitted[name] = model
        comparison[name] = scores(model.predict_cif(valid.x), valid, h, bins)
    best = min(v["integrated_brier"] for v in comparison.values())
    limit = best * (1 + config.selection.tie_break_relative)
    chosen = next(
        n for n in config.selection.simplicity_order if comparison[n]["integrated_brier"] <= limit
    )

    model = fitted[chosen]
    g = metrics.censoring_survival(calib.time, calib.cause, h)
    cif = model.predict_cif(calib.x)
    a, b = metrics.recalibration_fit(cif[:, -1], calib.time, calib.cause, float(h), g)
    before = scores(cif, calib, h, bins)
    slope_lo, slope_hi = config.calibration.apply_if_slope_outside
    oe_lo, oe_hi = config.calibration.apply_if_oe_outside
    oe = before["calibration"]["o_e"]
    recalibrated = not (slope_lo <= b <= slope_hi and oe_lo <= oe <= oe_hi)
    after = scores(metrics.recalibrate(cif, a, b), calib, h, bins) if recalibrated else before

    version = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{chosen}" + (f"-L{landmark}" if landmark else "")
    payload = io.BytesIO()
    joblib.dump({"model": model, "recalibration": (a, b) if recalibrated else None}, payload)
    out = settings.artifact_dir / ARTIFACT_DIR / version
    out.mkdir(parents=True, exist_ok=True)
    (out / MODEL_FILE).write_bytes(payload.getvalue())
    record = {
        "version": version,
        "selected": chosen,
        "selection_rule": (
            "lowest validation integrated Brier; within "
            f"{config.selection.tie_break_relative:.0%}, the simplest"
        ),
        "features": list(config.features),
        "horizon_years": h,
        "landmark": landmark,
        "window_years": h,
        "cohort": stored.manifest.name,
        "cohort_files": {k: v.sha256 for k, v in stored.manifest.files.items()},
        "split_counts": {s: int((split == s).sum()) for s in np.unique(split)},
        "validation": comparison,
        "calibration_split": {
            "before": before,
            "after": after,
            "recalibrated": recalibrated,
            "intercept": round(a, 4),
            "slope": round(b, 4),
        },
        "model_sha256": _sha256_bytes(payload.getvalue()),
        "trained_at": datetime.now(UTC).isoformat(),
        "label": stored.manifest.label,
    }
    (out / "manifest.json").write_text(json.dumps(record, indent=1) + "\n", "utf-8")
    reports = settings.reports_dir / REPORT_DIR
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"model_comparison{suffix(landmark)}.json").write_text(
        json.dumps(record, indent=1) + "\n", "utf-8"
    )
    return record


def latest_version(settings: Settings, landmark: int = 0) -> str:
    root = settings.artifact_dir / ARTIFACT_DIR
    tag = f"-L{landmark}"

    def wanted(name: str) -> bool:
        return name.endswith(tag) if landmark else "-L" not in name

    versions = (
        sorted(p.name for p in root.iterdir() if (p / "manifest.json").is_file() and wanted(p.name))
        if root.is_dir()
        else []
    )
    if not versions:
        raise ArtifactError("no cohort model; run `heartguard cohort train` first")
    return versions[-1]


def load_model(
    settings: Settings, version: str
) -> tuple[CifModel, tuple[float, float] | None, dict[str, Any]]:
    """Load a cohort model after checking its SHA-256 against the manifest (never unverified)."""
    out = settings.artifact_dir / ARTIFACT_DIR / version
    record = json.loads((out / "manifest.json").read_text("utf-8"))
    raw = (out / MODEL_FILE).read_bytes()
    if _sha256_bytes(raw) != record["model_sha256"]:
        raise ArtifactError(f"cohort model {version} does not match its manifest")
    bundle = joblib.load(io.BytesIO(raw))
    return bundle["model"], bundle["recalibration"], record


# --- final evaluation (T-15.4, T-15.5) ------------------------------------------------------


def _who_risk(settings: Settings, base: pd.DataFrame) -> np.ndarray:
    """WHO 2019 South Asia laboratory model; NaN where the charts do not apply (age 40-74)."""
    engine = WhoCvdEngine(load_who_cvd_config(settings))
    out = np.full(len(base), np.nan)
    for i, row in enumerate(base.itertuples(index=False)):
        result = engine.compute_risk(
            RiskInput(
                age=float(row.age),
                sex="male" if str(row.sex) == "male" else "female",
                smoker=str(row.smoking) == "current",
                sbp=float(np.clip(row.sbp, 70, 270)),
                diabetes=bool(row.diabetes),
                total_cholesterol_mmol=float(np.clip(row.total_cholesterol_mmol, 1.8, 13.0)),
            ),
            "laboratory",
        )
        if result.ten_year_risk is not None:
            out[i] = result.ten_year_risk
    return out


def _point(p: np.ndarray, truth: np.ndarray, data: SurvivalData, h: int) -> dict[str, float]:
    g = metrics.censoring_survival(data.time, data.cause, h)
    observed = float(metrics.aalen_johansen(data.time, data.cause, np.array([float(h)]))[0])
    _, slope = metrics.recalibration_fit(p, data.time, data.cause, float(h), g)
    return {
        "c_index": metrics.c_index(p, data.time, data.cause, float(h)),
        "auc_10y": metrics.auc_at(p, data.time, data.cause, float(h), g),
        "o_e": observed / float(p.mean()),
        "calibration_slope": slope,
        "mae_vs_true_risk": float(np.mean(np.abs(p - truth))),
    }


def _bootstrap(
    p: np.ndarray, truth: np.ndarray, data: SurvivalData, h: int, reps: int, seed: int
) -> dict[str, dict[str, float]]:
    rng = np.random.default_rng(seed)
    runs = []
    for _ in range(reps):
        idx = rng.integers(0, len(p), len(p))
        runs.append(_point(p[idx], truth[idx], data.subset(idx), h))
    point = _point(p, truth, data, h)
    return {
        k: {
            "estimate": round(point[k], 4),
            "bootstrap_se": round(float(np.std([r[k] for r in runs], ddof=1)), 4),
            "ci_low": round(float(np.percentile([r[k] for r in runs], 2.5)), 4),
            "ci_high": round(float(np.percentile([r[k] for r in runs], 97.5)), 4),
        }
        for k in point
    }


def evaluate(
    settings: Settings,
    *,
    landmark: int = 0,
    version: str | None = None,
    allow_reevaluation: bool = False,
) -> dict[str, Any]:
    """Score the selected model once on the test split; write evaluation (and, for the baseline
    model, the model card). Landmark models are scored over their own window."""
    reports = settings.reports_dir / REPORT_DIR
    name = f"evaluation{suffix(landmark)}.json"
    target = reports / name
    if target.exists() and not allow_reevaluation:
        raise ReevaluationRefused(
            f"the test split was already evaluated (reports/cohort/{name}); "
            "use --allow-reevaluation only with a recorded reason"
        )
    config, stored, data, split, h = _prepare(settings, landmark)
    version = version or latest_version(settings, landmark)
    model, recal, record = load_model(settings, version)
    if record.get("landmark", 0) != landmark:
        raise ArtifactError(f"model {version} was trained for another landmark")
    ev = config.evaluation
    test = data.subset(split == "test")

    cif = model.predict_cif(test.x)
    if recal is not None:
        cif = metrics.recalibrate(cif, *recal)
    p = cif[:, -1]
    cohort_config = load_cohort_config(settings)
    inputs = resolve_inputs(settings, cohort_config)
    cuts = {n: np.array(v) for n, v in stored.manifest.lipid_cuts.items()}
    truth, truth_se = true_risk(
        inputs,
        levels_from_manifest(stored.manifest.hazard_levels),
        cuts,
        test.baseline,
        np.random.default_rng(ev.seed),
        ev.true_risk_paths,
        years=h,
    )
    dummy = make("dummy", h, {}).fit(data.subset(split == "train")).predict_cif(test.x)[:, -1]

    comparison = None
    if landmark == 0:  # WHO predicts exactly 10 years; compared only for the baseline model
        who = _who_risk(settings, test.baseline)
        rows = ~np.isnan(who)
        who_rows = test.subset(rows)
        comparison = {
            "rows": int(rows.sum()),
            "ages": "40-74 at baseline (WHO chart range)",
            "who_2019_south_asia": _bootstrap(
                who[rows], truth[rows], who_rows, h, ev.bootstrap, ev.seed + 1
            ),
            "selected_model": _bootstrap(
                p[rows], truth[rows], who_rows, h, ev.bootstrap, ev.seed + 1
            ),
        }

    subgroups = []
    groups = {
        "sex": test.baseline.sex.astype(str),
        "residence": test.baseline.residence.astype(str),
        "age_band": pd.cut(
            test.baseline.age, [0, 49, 59, 200], labels=["30-49", "50-59", "60+"]
        ).astype(str),
        "source": test.baseline.source.astype(str),
    }
    for by, values in groups.items():
        for level in sorted(values.unique()):
            m = (values == level).to_numpy()
            point = _point(p[m], truth[m], test.subset(m), h)
            subgroups.append(
                {
                    "by": by,
                    "group": level,
                    "people": int(m.sum()),
                    "cvd_events": int((test.cause[m] == CVD).sum()),
                    **{k: round(v, 4) for k, v in point.items()},
                }
            )

    g = metrics.censoring_survival(test.time, test.cause, h)
    case = (test.time <= h) & (test.cause == CVD)
    w = metrics.ipcw_weights(test.time, test.cause, float(h), g)  # 0 when status at h is unknown
    thresholds = []
    for thr in ev.illustrative_thresholds:
        flagged = p >= thr
        thresholds.append(
            {
                "threshold": thr,
                "share_flagged": round(float(flagged.mean()), 4),
                "sensitivity": round(float(np.sum(w * case * flagged) / np.sum(w * case)), 4),
                "specificity": round(float(np.sum(w * ~case * ~flagged) / np.sum(w * ~case)), 4),
            }
        )

    sample = np.random.default_rng(ev.seed).choice(
        len(test), min(ev.shap_sample, len(test)), replace=False
    )
    contrib = model.explain(test.x.iloc[sample])
    explanation = None
    if contrib is not None:
        xs = test.x.iloc[sample].to_numpy()
        explanation = sorted(
            (
                {
                    "feature": name,
                    "mean_abs_contribution": round(float(np.abs(contrib[:, j]).mean()), 4),
                    "direction": "raises risk"
                    if np.corrcoef(xs[:, j], contrib[:, j])[0, 1] > 0
                    else "lowers risk",
                }
                for j, name in enumerate(test.x.columns)
                if np.std(xs[:, j]) > 0
            ),
            key=lambda e: -e["mean_abs_contribution"],
        )

    report = {
        "label": stored.manifest.label,
        "landmark": landmark,
        "window_years": h,
        "model_version": version,
        "selected": record["selected"],
        "recalibrated": recal is not None,
        "test_people": len(test),
        "test_cvd_events": int((test.cause == CVD).sum()),
        "true_risk": {
            "mean": round(float(truth.mean()), 4),
            "paths_per_person": ev.true_risk_paths,
            "median_monte_carlo_se": round(float(np.median(truth_se)), 5),
        },
        "selected_model": {
            **_bootstrap(p, truth, test, h, ev.bootstrap, ev.seed),
            "integrated_brier": round(metrics.integrated_brier(cif, test.time, test.cause, g), 6),
        },
        "dummy_mae_vs_true_risk": round(float(np.mean(np.abs(dummy - truth))), 4),
        "calibration": metrics.calibration(p, test.time, test.cause, float(h), g, ev.deciles),
        "who_comparison": comparison,
        "subgroups": subgroups,
        "illustrative_thresholds": thresholds,
        "explanation": explanation,
        "evaluated_at": datetime.now(UTC).isoformat(),
    }
    reports.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1) + "\n", "utf-8")
    from heartguard.cohort.cohort_report import write_reports

    write_reports(settings, report, record, suffix(landmark))
    return report


def report_path(settings: Settings, name: str) -> Path:
    return settings.reports_dir / REPORT_DIR / name
