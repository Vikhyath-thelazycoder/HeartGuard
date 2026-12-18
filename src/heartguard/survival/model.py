"""Models, one-time evaluation, external check and Indian recalibration (T-19.3, T-19.4).

Time is counted in steps of 1/``steps_per_year`` years (half-years by default) so every
horizon (1, 1.5, 2, 3, 5, 7, 10 years) is a whole step; the P15 competing-risk machinery
(``heartguard.cohort``) is reused unchanged on that clock. Cause 1 = death from the outcome's
causes (heart disease for the primary outcome), 2 = any other death, 0 = alive at the end of
follow-up or at the 10-year horizon.

``train`` reads only the train, validation and calibration splits. ``evaluate`` is the only code
that reads the test split and refuses to run twice; ``external`` reads NHANES III once.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from heartguard.cohort import metrics
from heartguard.cohort.dataset import CENSORED, CVD, DEATH, SurvivalData
from heartguard.cohort.models import GRID_STEPS_PER_YEAR, CifModel, CoxModel, make
from heartguard.config.settings import Settings
from heartguard.config.survival_config import (
    AGE_BANDS,
    SPLITS,
    SurvivalConfig,
    load_survival_config,
)
from heartguard.errors import ArtifactError, ConfigError, ReevaluationRefused, TrainingError
from heartguard.survival.harmonise import processed_dir, report_dir

ARTIFACT_DIR = "survival_models"
MODEL_FILE = "model.joblib"
LABEL = "NHANES 1999-2018 with NCHS public-use linked mortality (follow-up to 2019-12-31)"
CAVEAT = (
    "Risk of dying from heart disease, learned from US adults (NHANES). It is not the risk of "
    "a heart attack or stroke that you survive, and it is not a diagnosis."
)


def tag(outcome: str, feature_set: str) -> str:
    return f"{outcome}_{feature_set}"


# --- data -----------------------------------------------------------------------------------


def read_table(settings: Settings, survey: str) -> pd.DataFrame:
    path = processed_dir(settings) / f"{survey}.parquet"
    if not path.is_file():
        raise TrainingError(f"no prepared {survey} table; run `heartguard survival prepare`")
    return pd.read_parquet(path)


def survival_data(
    table: pd.DataFrame, config: SurvivalConfig, outcome: str, feature_set: str
) -> tuple[SurvivalData, int]:
    """Complete rows for the feature set, follow-up on the step clock, capped at the horizon.
    Returns the data and how many rows were dropped for missing features."""
    if outcome not in config.outcomes:
        raise ConfigError(f"unknown outcome {outcome}; configured: {sorted(config.outcomes)}")
    if feature_set not in config.feature_sets:
        raise ConfigError(f"unknown feature set {feature_set}")
    spec = config.outcomes[outcome]
    cols = list(config.feature_sets[feature_set])
    rows = table
    if spec.cycles != "all" and (table.survey == "nhanes").all():
        rows = rows[rows.cycle.isin(spec.cycles)]
    complete = rows[cols].notna().all(axis=1)
    dropped = int((~complete).sum())
    rows = rows[complete].reset_index(drop=True)

    time = rows.months.to_numpy(dtype=float) * config.steps_per_year / 12.0
    dead = rows.mortstat.to_numpy() == 1
    if spec.codes == "any":
        cause = np.where(dead, CVD, CENSORED)
    else:
        hit = rows.ucod_leading.isin(spec.codes).to_numpy()
        cause = np.where(dead & hit, CVD, np.where(dead, DEATH, CENSORED))
    cause = cause.astype(np.int8)
    after = time > config.steps
    cause[after], time[after] = CENSORED, float(config.steps)
    data = SurvivalData(
        np.arange(len(rows), dtype=np.int64),
        rows[cols].astype(float).reset_index(drop=True),
        time,
        cause,
        rows.reset_index(drop=True),
    )
    return data, dropped


def assign_splits(config: SurvivalConfig, data: SurvivalData) -> np.ndarray:
    """Seeded split stratified by outcome and cycle (disjoint by construction)."""
    key = (pd.Series(data.cause).astype(str) + "|" + data.baseline.cycle.astype(str)).to_numpy()
    rng = np.random.default_rng(config.split.seed)
    split = np.empty(len(data), dtype=object)
    bounds = np.cumsum([config.split.fractions[s] for s in SPLITS])
    for stratum in np.unique(key):
        idx = np.flatnonzero(key == stratum)
        idx = idx[rng.permutation(len(idx))]
        cuts = np.round(bounds * len(idx)).astype(int)
        for name, lo, hi in zip(SPLITS, np.r_[0, cuts[:-1]], cuts, strict=True):
            split[idx[lo:hi]] = name
    return split


# --- scores ---------------------------------------------------------------------------------


def at_horizons(cif: np.ndarray, config: SurvivalConfig) -> np.ndarray:
    """Columns of the curve at the configured horizons (n x len(horizons))."""
    return cif[:, [config.step_of(h) - 1 for h in config.horizons_years]]


def horizon_scores(
    cif: np.ndarray, data: SurvivalData, config: SurvivalConfig, bins: int
) -> list[dict[str, Any]]:
    g = metrics.censoring_survival(data.time, data.cause, float(config.steps))
    out = []
    for h in config.horizons_years:
        t = float(config.step_of(h))
        p = cif[:, config.step_of(h) - 1]
        out.append(
            {
                "years": h,
                "events": int(((data.time <= t) & (data.cause == CVD)).sum()),
                "c_index": round(metrics.c_index(p, data.time, data.cause, t), 4),
                "auc": round(metrics.auc_at(p, data.time, data.cause, t, g), 4),
                "brier": round(metrics.brier(p, data.time, data.cause, t, g), 6),
                "calibration": metrics.calibration(p, data.time, data.cause, t, g, bins),
            }
        )
    return out


def scores(cif: np.ndarray, data: SurvivalData, config: SurvivalConfig) -> dict[str, Any]:
    g = metrics.censoring_survival(data.time, data.cause, float(config.steps))
    return {
        "integrated_brier": round(metrics.integrated_brier(cif, data.time, data.cause, g), 6),
        "horizons": horizon_scores(cif, data, config, config.evaluation.deciles),
    }


def _point(p: np.ndarray, data: SurvivalData, t: float) -> dict[str, float]:
    g = metrics.censoring_survival(data.time, data.cause, t)
    observed = float(metrics.aalen_johansen(data.time, data.cause, np.array([t]))[0])
    _, slope = metrics.recalibration_fit(p, data.time, data.cause, t, g)
    return {
        "c_index": metrics.c_index(p, data.time, data.cause, t),
        "auc": metrics.auc_at(p, data.time, data.cause, t, g),
        "o_e": observed / float(p.mean()),
        "calibration_slope": slope,
    }


def bootstrap(
    cif: np.ndarray, data: SurvivalData, config: SurvivalConfig, reps: int, seed: int
) -> list[dict[str, Any]]:
    """Point estimate and 95% percentile interval per horizon (same resamples for all)."""
    rng = np.random.default_rng(seed)
    samples = [rng.integers(0, len(data), len(data)) for _ in range(reps)]
    out = []
    for h in config.horizons_years:
        k, t = config.step_of(h) - 1, float(config.step_of(h))
        p = cif[:, k]
        runs = [_point(p[idx], data.subset(idx), t) for idx in samples]
        point = _point(p, data, t)
        row: dict[str, Any] = {"years": h}
        for key, value in point.items():
            values = np.array([r[key] for r in runs], dtype=float)
            values = values[np.isfinite(values)]
            row[key] = {
                "estimate": round(value, 4),
                "ci_low": round(float(np.percentile(values, 2.5)), 4) if len(values) else None,
                "ci_high": round(float(np.percentile(values, 97.5)), 4) if len(values) else None,
            }
        out.append(row)
    return out


# --- training -------------------------------------------------------------------------------


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def train(
    settings: Settings, outcome: str = "heart", feature_set: str = "laboratory"
) -> dict[str, Any]:
    """Fit every candidate on train, select on validation, calibrate on the calibration split."""
    config = load_survival_config(settings)
    data, dropped = survival_data(read_table(settings, "nhanes"), config, outcome, feature_set)
    return fit_and_select(settings, config, data, dropped, outcome, feature_set)


def fit_and_select(
    settings: Settings,
    config: SurvivalConfig,
    data: SurvivalData,
    dropped: int,
    outcome: str,
    feature_set: str,
) -> dict[str, Any]:
    split = assign_splits(config, data)
    train_data = data.subset(split == "train")
    valid = data.subset(split == "validation")
    calib = data.subset(split == "calibration")
    fitted: dict[str, CifModel] = {}
    comparison = {}
    for name, params in config.candidates.items():
        model = make(name, config.steps, params).fit(train_data)
        fitted[name] = model
        comparison[name] = scores(model.predict_cif(valid.x), valid, config)
    best = min(v["integrated_brier"] for v in comparison.values())
    limit = best * (1 + config.selection.tie_break_relative)
    chosen = next(
        n for n in config.selection.simplicity_order if comparison[n]["integrated_brier"] <= limit
    )
    model = fitted[chosen]

    t_end = float(config.steps)
    g = metrics.censoring_survival(calib.time, calib.cause, t_end)
    cif = model.predict_cif(calib.x)
    a, b = metrics.recalibration_fit(cif[:, -1], calib.time, calib.cause, t_end, g)
    before = scores(cif, calib, config)
    oe = before["horizons"][-1]["calibration"]["o_e"]
    slope_lo, slope_hi = config.calibration.apply_if_slope_outside
    oe_lo, oe_hi = config.calibration.apply_if_oe_outside
    recalibrated = not (slope_lo <= b <= slope_hi and oe_lo <= oe <= oe_hi)
    after = scores(metrics.recalibrate(cif, a, b), calib, config) if recalibrated else before

    version = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{tag(outcome, feature_set)}-{chosen}"
    payload = io.BytesIO()
    joblib.dump(
        {
            "model": model,
            "cox": fitted.get("cox"),
            "recalibration": (a, b) if recalibrated else None,
        },
        payload,
    )
    out = settings.artifact_dir / ARTIFACT_DIR / version
    out.mkdir(parents=True, exist_ok=True)
    (out / MODEL_FILE).write_bytes(payload.getvalue())
    record = {
        "label": LABEL,
        "version": version,
        "outcome": outcome,
        "feature_set": feature_set,
        "features": list(config.feature_sets[feature_set]),
        "horizons_years": list(config.horizons_years),
        "steps_per_year": config.steps_per_year,
        "selected": chosen,
        "selection_rule": (
            "lowest validation integrated Brier; within "
            f"{config.selection.tie_break_relative:.0%}, the simplest"
        ),
        "people": len(data),
        "dropped_incomplete": dropped,
        "split_counts": {s: int((split == s).sum()) for s in SPLITS},
        "split_events": {s: int((data.cause[split == s] == CVD).sum()) for s in SPLITS},
        "validation": comparison,
        "calibration_split": {
            "before": before,
            "after": after,
            "recalibrated": recalibrated,
            "intercept": round(a, 4),
            "slope": round(b, 4),
        },
        "model_sha256": _sha256(payload.getvalue()),
        "trained_at": datetime.now(UTC).isoformat(),
    }
    (out / "manifest.json").write_text(json.dumps(record, indent=1) + "\n", "utf-8")
    folder = report_dir(settings)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"model_comparison_{tag(outcome, feature_set)}.json").write_text(
        json.dumps(record, indent=1) + "\n", "utf-8"
    )
    return record


def latest_version(settings: Settings, outcome: str, feature_set: str) -> str:
    root = settings.artifact_dir / ARTIFACT_DIR
    want = f"-{tag(outcome, feature_set)}-"
    versions = (
        sorted(p.name for p in root.iterdir() if (p / "manifest.json").is_file() and want in p.name)
        if root.is_dir()
        else []
    )
    if not versions:
        raise ArtifactError(
            f"no survival model for {tag(outcome, feature_set)}; run `heartguard survival train`"
        )
    return versions[-1]


def load_model(settings: Settings, version: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The model bundle after checking its SHA-256 against the manifest (never unverified)."""
    out = settings.artifact_dir / ARTIFACT_DIR / version
    record = json.loads((out / "manifest.json").read_text("utf-8"))
    raw = (out / MODEL_FILE).read_bytes()
    if _sha256(raw) != record["model_sha256"]:
        raise ArtifactError(f"survival model {version} does not match its manifest")
    bundle: dict[str, Any] = joblib.load(io.BytesIO(raw))
    return bundle, record


def predict(bundle: dict[str, Any], x: pd.DataFrame) -> np.ndarray:
    cif: np.ndarray = bundle["model"].predict_cif(x)
    if bundle["recalibration"] is not None:
        cif = metrics.recalibrate(cif, *bundle["recalibration"])
    return cif


# --- one-time evaluation (test split) and external check (NHANES III) -----------------------


def _once(path: Path, allow: bool, what: str) -> None:
    if path.exists() and not allow:
        raise ReevaluationRefused(
            f"{what} was already run (reports/survival/{path.name}); "
            "use --allow-reevaluation only with a recorded reason"
        )


def _subgroups(cif: np.ndarray, data: SurvivalData, config: SurvivalConfig) -> list[dict[str, Any]]:
    k = config.step_of(config.max_years) - 1
    t = float(config.steps)
    groups = {
        "sex": np.where(data.baseline.male == 1, "men", "women"),
        "age_band": pd.cut(data.baseline.age, [0, 49, 64, 200], labels=["30-49", "50-64", "65-79"])
        .astype(str)
        .to_numpy(),
    }
    out = []
    for by, values in groups.items():
        for level in sorted(set(values)):
            m = values == level
            point = _point(cif[m, k], data.subset(m), t)
            out.append(
                {
                    "by": by,
                    "group": level,
                    "people": int(m.sum()),
                    "events": int((data.cause[m] == CVD).sum()),
                    **{key: round(v, 4) for key, v in point.items()},
                }
            )
    return out


def _report(
    cif: np.ndarray, data: SurvivalData, config: SurvivalConfig, record: dict[str, Any], seed: int
) -> dict[str, Any]:
    g = metrics.censoring_survival(data.time, data.cause, float(config.steps))
    return {
        "label": LABEL,
        "caveat": CAVEAT,
        "outcome": record["outcome"],
        "feature_set": record["feature_set"],
        "model_version": record["version"],
        "selected": record["selected"],
        "people": len(data),
        "events": int((data.cause == CVD).sum()),
        "other_deaths": int((data.cause == DEATH).sum()),
        "integrated_brier": round(metrics.integrated_brier(cif, data.time, data.cause, g), 6),
        "horizons": bootstrap(cif, data, config, config.evaluation.bootstrap, seed),
        "calibration": [
            {"years": h["years"], **h["calibration"]}
            for h in horizon_scores(cif, data, config, config.evaluation.deciles)
        ],
        "subgroups": _subgroups(cif, data, config),
        "mean_predicted": {
            str(h): round(float(v), 5)
            for h, v in zip(
                config.horizons_years, at_horizons(cif, config).mean(axis=0), strict=True
            )
        },
        "evaluated_at": datetime.now(UTC).isoformat(),
    }


def evaluate(
    settings: Settings,
    outcome: str = "heart",
    feature_set: str = "laboratory",
    *,
    version: str | None = None,
    allow_reevaluation: bool = False,
) -> dict[str, Any]:
    """Score the selected model once on the test split, at every horizon."""
    config = load_survival_config(settings)
    target = report_dir(settings) / f"evaluation_{tag(outcome, feature_set)}.json"
    _once(target, allow_reevaluation, "the test evaluation")
    version = version or latest_version(settings, outcome, feature_set)
    bundle, record = load_model(settings, version)
    if (record["outcome"], record["feature_set"]) != (outcome, feature_set):
        raise ArtifactError(f"model {version} was trained for another outcome or feature set")
    data, _ = survival_data(read_table(settings, "nhanes"), config, outcome, feature_set)
    split = assign_splits(config, data)
    test = data.subset(split == "test")
    report = _report(predict(bundle, test.x), test, config, record, config.evaluation.seed)
    report["split"] = "test (read once)"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1) + "\n", "utf-8")
    return report


def external(
    settings: Settings,
    outcome: str = "heart",
    feature_set: str = "laboratory",
    *,
    version: str | None = None,
    allow_reevaluation: bool = False,
) -> dict[str, Any]:
    """External temporal check on NHANES III (1988-1994), people never used in training (D-63)."""
    config = load_survival_config(settings)
    target = report_dir(settings) / f"external_{tag(outcome, feature_set)}.json"
    _once(target, allow_reevaluation, "the NHANES III check")
    version = version or latest_version(settings, outcome, feature_set)
    bundle, record = load_model(settings, version)
    data, dropped = survival_data(read_table(settings, "nhanes3"), config, outcome, feature_set)
    report = _report(predict(bundle, data.x), data, config, record, config.evaluation.seed + 1)
    report["label"] = "NHANES III 1988-1994 with NCHS public-use linked mortality (external)"
    report["split"] = "external (NHANES III, read once)"
    report["dropped_incomplete"] = dropped
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1) + "\n", "utf-8")
    return report


# --- Indian recalibration (T-19.4) ----------------------------------------------------------


def age_band(age: np.ndarray) -> np.ndarray:
    edges = [int(b.split("-")[0]) for b in AGE_BANDS] + [int(AGE_BANDS[-1].split("-")[1]) + 1]
    idx = np.clip(np.searchsorted(edges, age, side="right") - 1, 0, len(AGE_BANDS) - 1)
    return np.array(AGE_BANDS)[idx]


def us_rates(data: SurvivalData, config: SurvivalConfig) -> dict[str, dict[str, dict[str, float]]]:
    """Observed outcome deaths per 100,000 person-years in the first 10 years, by sex and age
    band at the exam (training split only, unweighted)."""
    out: dict[str, dict[str, dict[str, float]]] = {"male": {}, "female": {}}
    years = data.time / config.steps_per_year
    bands = age_band(data.baseline.age.to_numpy())
    for sex, flag in (("male", 1.0), ("female", 0.0)):
        for band in AGE_BANDS:
            m = (data.baseline.male.to_numpy() == flag) & (bands == band)
            py = float(years[m].sum())
            deaths = int((data.cause[m] == CVD).sum())
            out[sex][band] = {
                "deaths": deaths,
                "person_years": round(py, 1),
                "rate_per_100k": round(1e5 * deaths / py, 2) if py else float("nan"),
            }
    return out


MIN_BAND_DEATHS = 10


def india_ratios(
    india: Mapping[Any, dict[str, float]], us: dict[str, dict[str, dict[str, float]]]
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, str]]]:
    """Indian / US rate ratio per sex and age band. A band with fewer than ``MIN_BAND_DEATHS``
    US deaths has no stable rate: it uses the ratio of the nearest band of the same sex that
    has enough (recorded in ``borrowed``)."""
    ratios: dict[str, dict[str, float]] = {}
    borrowed: dict[str, dict[str, str]] = {}
    for sex in ("male", "female"):
        ok = [b for b in AGE_BANDS if us[sex][b]["deaths"] >= MIN_BAND_DEATHS]
        if not ok:
            raise TrainingError(f"too few US deaths among {sex} to recalibrate")
        ratios[sex], borrowed[sex] = {}, {}
        for i, band in enumerate(AGE_BANDS):
            source = min(ok, key=lambda b: (abs(AGE_BANDS.index(b) - i), -AGE_BANDS.index(b)))
            if source != band:
                borrowed[sex][band] = source
            ratios[sex][band] = round(india[sex][source] / us[sex][source]["rate_per_100k"], 4)
    return ratios, borrowed


def recalibrate_india(
    settings: Settings, outcome: str = "heart", feature_set: str = "office"
) -> dict[str, Any]:
    """Scale each person's cumulative hazard by the Indian / US rate ratio for their sex and age
    band: p_india(t) = 1 - (1 - p_us(t)) ** ratio. Relative effects of the risk factors are kept;
    the baseline level moves to the Indian rate. Refuses without a published Indian rate table."""
    config = load_survival_config(settings)
    if not config.india.ready:
        raise ConfigError(
            "configs/survival.yaml india.rates_per_100k is empty: add published Indian "
            "heart-disease death rates by sex and age band (with source and year) first"
        )
    data, _ = survival_data(read_table(settings, "nhanes"), config, outcome, feature_set)
    train_data = data.subset(assign_splits(config, data) == "train")
    us = us_rates(train_data, config)
    reference = config.india.us_reference_per_100k
    if reference:
        india = config.india.rates_per_100k
        ratios = {
            sex: {b: round(india[sex][b] / reference[sex][b], 4) for b in AGE_BANDS}
            for sex in ("male", "female")
        }
        borrowed: dict[str, dict[str, str]] = {"male": {}, "female": {}}
        basis = (
            "the Indian to the US heart-disease death rate from the same published source "
            "and cause definition"
        )
    else:
        ratios, borrowed = india_ratios(dict(config.india.rates_per_100k.items()), us)
        basis = "the published Indian to the observed US (NHANES training split) rate"
    report = {
        "method": (
            f"Cumulative hazard scaled by the ratio of {basis}, for the same sex and age band. "
            "Risk-factor effects are kept from the US model. NFHS-5 has no cholesterol, so "
            "risk-factor means are not re-centred; this is stated as a limitation."
        ),
        "us_reference_per_100k": reference or None,
        "outcome": outcome,
        "feature_set": feature_set,
        "india_source": config.india.source,
        "india_year": config.india.year,
        "india_rates_per_100k": config.india.rates_per_100k,
        "us_rates": us,
        "ratios": ratios,
        "min_us_deaths_per_band": MIN_BAND_DEATHS,
        "borrowed": borrowed,
        "written_at": datetime.now(UTC).isoformat(),
    }
    folder = report_dir(settings)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"india_{tag(outcome, feature_set)}.json").write_text(
        json.dumps(report, indent=1) + "\n", "utf-8"
    )
    return report


def apply_ratio(cif: np.ndarray, ratio: np.ndarray) -> np.ndarray:
    result: np.ndarray = 1.0 - (1.0 - cif) ** ratio[:, None]
    return result


# --- export for the phone and the API (T-19.5) ----------------------------------------------


def export(
    settings: Settings, outcome: str = "heart", feature_set: str = "office"
) -> dict[str, Any]:
    """Cox model as plain numbers (phone and API run the same arithmetic as ``CoxModel``).

    The Cox model is exported even when XGBoost was selected; the export records which model was
    selected so the page can say so. Recalibration and Indian ratios are included when present.
    """
    config = load_survival_config(settings)
    version = latest_version(settings, outcome, feature_set)
    bundle, record = load_model(settings, version)
    cox: CoxModel | None = bundle["cox"]
    if cox is None:
        raise ArtifactError(f"model {version} has no Cox fit to export")
    evaluation = report_dir(settings) / f"evaluation_{tag(outcome, feature_set)}.json"
    if not evaluation.is_file():
        raise ArtifactError("evaluate the model on the test split before exporting it")
    india_path = report_dir(settings) / f"india_{tag(outcome, feature_set)}.json"
    india = json.loads(india_path.read_text("utf-8")) if india_path.is_file() else None
    recal = bundle["recalibration"] if record["selected"] == "cox" else None
    payload: dict[str, Any] = {
        "format": 1,
        "label": LABEL,
        "caveat": CAVEAT,
        "version": version,
        "outcome": outcome,
        "selected": record["selected"],
        "exported_model": "cox",
        "features": list(record["features"]),
        "mean": [float(v) for v in cox.scale.mean],
        "sd": [float(v) for v in cox.scale.sd],
        "beta_event": [float(v) for v in cox.beta[CVD]],
        "beta_other": [float(v) for v in cox.beta[DEATH]],
        "base_event": [float(v) for v in cox.base[CVD]],
        "base_other": [float(v) for v in cox.base[DEATH]],
        "grid_per_step": GRID_STEPS_PER_YEAR,
        "steps_per_year": config.steps_per_year,
        "horizons_years": list(config.horizons_years),
        "recalibration": list(recal) if recal is not None else None,
        "india": None
        if india is None
        else {
            "source": india["india_source"],
            "year": india["india_year"],
            "ratios": india["ratios"],
        },
    }
    return payload


def export_path(settings: Settings, outcome: str = "heart", feature_set: str = "office") -> Path:
    return settings.artifact_dir / ARTIFACT_DIR / f"export_{tag(outcome, feature_set)}.json"


def export_risk(model: dict[str, Any], values: dict[str, float]) -> dict[str, Any]:
    """Risk at every horizon from an export (the arithmetic the phone repeats in Kotlin)."""
    x = np.array([[float(values[f]) for f in model["features"]]])
    z = (x - np.array(model["mean"])) / np.array(model["sd"])
    h_event = -np.expm1(-np.outer(np.exp(z @ np.array(model["beta_event"])), model["base_event"]))
    h_other = -np.expm1(-np.outer(np.exp(z @ np.array(model["beta_other"])), model["base_other"]))
    alive = np.cumprod(1.0 - h_event - h_other, axis=1)
    before = np.hstack([np.ones((1, 1)), alive[:, :-1]])
    fine = np.cumsum(before * h_event, axis=1)
    per = model["grid_per_step"]
    cif = fine[:, per - 1 :: per]
    if model["recalibration"] is not None:
        cif = metrics.recalibrate(cif, *model["recalibration"])
    steps = model["steps_per_year"]
    us = {h: float(cif[0, round(h * steps) - 1]) for h in model["horizons_years"]}
    india = None
    if model["india"] is not None:
        sex = "male" if values["male"] == 1 else "female"
        ratio = model["india"]["ratios"][sex][str(age_band(np.array([values["age"]]))[0])]
        india = {h: float(1.0 - (1.0 - p) ** ratio) for h, p in us.items()}
    return {"us": us, "india": india}
