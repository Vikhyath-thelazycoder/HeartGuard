"""Final evaluation, once per model version (T-6.4, T-6.5; docs/05 §12; AC-ML-06/07; L6).

* Test split only, with the registered (hash-verified) model; 95 % CIs from stratified
  bootstrap resamples; confusion matrices at the frozen experimental thresholds; calibration bins.
* Subgroups (sex, age group, residence, education, wealth, region); metrics withheld below 100
  positives (OQ-10). Survey-weighted Brier and ROC-AUC as secondary results.
* Held-out-states check: the frozen configuration refitted without those states' rows and scored
  on all of their rows (none were used by the refit) — "geographic generalization", not external
  validation.
* A second run for the same version is refused unless ``allow_reevaluation`` is given, and that
  is recorded in the report and the run log. On success the model becomes ACTIVE.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import ModelConfig
from heartguard.config.settings import Settings
from heartguard.contracts.ml import (
    ConfusionRow,
    FinalEvaluation,
    HeldoutStatesResult,
    MetricCI,
    SubgroupRow,
)
from heartguard.data import ingestion, splitting
from heartguard.errors import ArtifactError
from heartguard.features.preprocessing import model_inputs
from heartguard.models import build, calibration, candidates, metrics, registry, train
from heartguard.models.calibration import CalibratedModel

EVALUATION_FILE = "evaluation.json"
LOG_FILE = "evaluation_log.json"
BOOTSTRAP_RESAMPLES = 1000
MIN_SUBGROUP_POSITIVES = 100
WEIGHT_SCALE = 1_000_000
AGE_GROUPS = ((15, 24), (25, 34), (35, 44), (45, 54))
CATEGORY_LABELS = {
    "residence": {1: "urban", 2: "rural"},
    "education_level": {0: "no education", 1: "primary", 2: "secondary", 3: "higher"},
    "wealth_index": {1: "poorest", 2: "poorer", 3: "middle", 4: "richer", 5: "richest"},
}
LIMITATIONS = (
    "Self-reported current heart disease: undiagnosed disease is counted as 'no' and the model "
    "describes how common the condition is now, not anyone's future risk.",
    "Cross-sectional survey: behaviours and measurements were recorded after any diagnosis "
    "(reverse causation); associations are not causes.",
    "Indian women aged 15-49 and men aged 15-54 only; not valid for older adults.",
    "No cholesterol in NFHS-5. Training is unweighted; weighted results are secondary.",
    "No external validation; the held-out-states check measures geographic generalization within "
    "NFHS-5 only.",
)


class EvaluationRefusedError(ArtifactError):
    """The final evaluation for this model version has already been run."""


def _metric_values(y: np.ndarray, p: np.ndarray, youden: float) -> dict[str, float | None]:
    m = metrics.compute_metrics(y, p)
    c = calibration.confusion(y, p, youden)
    return {
        "Log loss": m.log_loss,
        "Brier score": m.brier,
        "Brier skill": m.brier_skill,
        "ROC-AUC": m.roc_auc,
        "PR-AUC": m.pr_auc,
        "ECE": m.ece,
        "Accuracy (0.5)": metrics.accuracy(y, p),
        "Sensitivity (T_youden)": c["sensitivity"],
        "Specificity (T_youden)": c["specificity"],
        "Precision (T_youden)": c["precision"],
    }


def bootstrap(
    y: np.ndarray, p: np.ndarray, youden: float, resamples: int, seed: int
) -> tuple[MetricCI, ...]:
    """Point estimates with stratified percentile-bootstrap 95 % CIs."""
    point = _metric_values(y, p, youden)
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    draws: dict[str, list[float]] = {k: [] for k in point}
    for _ in range(resamples):
        idx = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
        for k, v in _metric_values(y[idx], p[idx], youden).items():
            if v is not None:
                draws[k].append(v)
    out = []
    for name, value in point.items():
        values = draws[name]
        low, high = np.percentile(values, [2.5, 97.5]) if values else (None, None)
        out.append(
            MetricCI(
                name=name,
                value=None if value is None else round(value, 6),
                ci_low=None if low is None else round(float(low), 6),
                ci_high=None if high is None else round(float(high), 6),
            )
        )
    return tuple(out)


def _subgroups(
    frame: pd.DataFrame, y: np.ndarray, p: np.ndarray, config: ModelConfig
) -> tuple[SubgroupRow, ...]:
    groups: list[tuple[str, np.ndarray]] = []
    for sex in ("female", "male"):
        groups.append((f"sex: {sex}", (frame["sex"] == sex).to_numpy()))
    for low, high in AGE_GROUPS:
        groups.append((f"age: {low}-{high}", frame["age_years"].between(low, high).to_numpy()))
    for column, labels in CATEGORY_LABELS.items():
        if column in frame:
            for code, label in labels.items():
                groups.append(
                    (f"{column.replace('_', ' ')}: {label}", (frame[column] == code).to_numpy())
                )
    regions = {
        code: name for name, codes in config.heldout_states.regions.items() for code in codes
    }
    region = frame["state"].astype(int).map(regions)
    for name in sorted(config.heldout_states.regions):
        groups.append((f"region: {name}", (region == name).to_numpy()))
    rows = []
    for name, mask in groups:
        yy, pp = y[mask], p[mask]
        positives = int(yy.sum())
        suppressed = positives < MIN_SUBGROUP_POSITIVES
        both = len(np.unique(yy)) == 2
        rows.append(
            SubgroupRow(
                name=name,
                rows=int(mask.sum()),
                positives=positives,
                suppressed=suppressed,
                roc_auc=None if suppressed or not both else round(float(roc_auc_score(yy, pp)), 4),
                brier=None if suppressed else round(float(brier_score_loss(yy, pp)), 6),
                calibration_in_the_large=None
                if suppressed
                else round(float(pp.mean() - yy.mean()), 6),
            )
        )
    return tuple(rows)


def heldout_states_check(
    frame: pd.DataFrame,
    split_states: tuple[int, ...],
    schema: FeatureSchema,
    config: ModelConfig,
    method: str,
    dev_splits: tuple[str, ...],
) -> HeldoutStatesResult:
    """Refit without the held-out states (same configuration and calibrator type), score on them."""
    selected = config.selected_model
    if selected is None:
        raise ArtifactError("no selected model in model_config.yaml")
    target = schema.target.name
    held = frame["heldout_state"].to_numpy(dtype=bool)
    dev = frame[~held & frame["split"].isin(dev_splits).to_numpy()]
    cal = frame[~held & (frame["split"] == "calibration").to_numpy()]
    pipeline, _ = candidates.fit_candidate(
        selected.name,
        config.candidates[selected.name],
        dict(selected.params),
        schema,
        model_inputs(dev, schema),
        dev[target].astype(int),
        config.selection.seed,
    )
    raw_cal = candidates.predict_proba(pipeline, model_inputs(cal, schema))
    calibrator = calibration.Calibrator(method).fit(raw_cal, cal[target].to_numpy(dtype=float))  # type: ignore[arg-type]
    rows = frame[held]
    p = metrics.clip(
        calibrator.transform(candidates.predict_proba(pipeline, model_inputs(rows, schema)))
    )
    y = rows[target].to_numpy(dtype=float)
    return HeldoutStatesResult(
        states=split_states,
        training_rows=len(dev),
        evaluation_rows=len(rows),
        evaluation_positives=int(y.sum()),
        metrics=metrics.compute_metrics(y, p),
        note="Refitted without these states' rows; scored on all of their rows. Geographic "
        "generalization within NFHS-5, not external validation.",
    )


def _shift(frame: pd.DataFrame, schema: FeatureSchema, config: ModelConfig) -> dict[str, Any]:
    """Descriptive differences between women/men and regions (no monitoring claim)."""
    regions = {
        code: name for name, codes in config.heldout_states.regions.items() for code in codes
    }
    target = schema.target.name
    cols = [c for c in ("age_years", "systolic_bp_mean", "bmi", "random_glucose") if c in frame]
    out: dict[str, Any] = {}
    for label, key in (
        ("by_sex", frame["sex"]),
        ("by_region", frame["state"].astype(int).map(regions)),
    ):
        table = {}
        for group, part in frame.groupby(key):
            table[str(group)] = {
                "rows": len(part),
                "prevalence_pct": round(100 * float(part[target].mean()), 3),
                **{f"mean_{c}": round(float(part[c].mean()), 2) for c in cols},
            }
        out[label] = table
    return out


def final_evaluation(
    settings: Settings,
    schema: FeatureSchema,
    config: ModelConfig,
    version: str,
    allow_reevaluation: bool = False,
    resamples: int = BOOTSTRAP_RESAMPLES,
    heldout_check: bool = True,
) -> FinalEvaluation:
    folder = build.final_dir(settings, version)
    log_path = folder / LOG_FILE
    log = json.loads(log_path.read_text("utf-8")) if log_path.is_file() else {"runs": []}
    if log["runs"] and not allow_reevaluation:
        raise EvaluationRefusedError(
            f"model {version} was already evaluated on the test split "
            f"({log['runs'][0]['evaluated_at']}); the test split is used once"
        )
    model, manifest, _ = registry.load(settings, version)
    if not isinstance(model, CalibratedModel):
        raise ArtifactError(f"model {version} is not a calibrated HeartGuard model")
    frame, split = splitting.load_split_frame(settings, schema)
    if split.split_id != manifest.split_id:
        raise ArtifactError("the current split differs from the one this model was built on")

    test = frame[frame["split"] == "test"].reset_index(drop=True)
    y = test[schema.target.name].to_numpy(dtype=float)
    p = model.predict_proba(test)
    cuts = {t.name: t.threshold for t in manifest.thresholds}
    seed = config.selection.seed
    weights = test["sample_weight"].to_numpy(dtype=float) / WEIGHT_SCALE
    confusion_rows = tuple(
        ConfusionRow(
            threshold_name=name,
            threshold=t,
            **{k: v for k, v in calibration.confusion(y, p, t).items() if k != "f1"},
        )
        for name, t in cuts.items()
    )
    held = (
        heldout_states_check(
            frame,
            split.heldout_states,
            schema,
            config,
            manifest.calibration["method"],
            train.DEV_SPLITS[split.selection_method],
        )
        if heldout_check and split.heldout_states
        else None
    )
    now = datetime.now(UTC)
    report = FinalEvaluation(
        model_version=version,
        evaluated_at=now,
        reevaluation=bool(log["runs"]),
        test_rows=len(y),
        test_positives=int(y.sum()),
        prevalence=round(float(y.mean()), 6),
        weighted_prevalence=round(float((weights * y).sum() / weights.sum()), 6),
        metrics=bootstrap(y, p, cuts["T_youden"], resamples, seed),
        bootstrap={
            "resamples": resamples,
            "stratified_by": "target",
            "seed": seed,
            "interval": "percentile 95%",
        },
        majority_class_accuracy=round(float(1 - y.mean()), 6),
        confusion=confusion_rows,
        calibration_curve=calibration.reliability_curve(y, p, "test"),
        subgroups=_subgroups(test, y, p, config),
        weighted_metrics={
            "brier": round(float(brier_score_loss(y, p, sample_weight=weights)), 6),
            "roc_auc": round(float(roc_auc_score(y, p, sample_weight=weights)), 6)
            if len(np.unique(y)) == 2
            else None,
        },
        heldout_states=held,
        shift=_shift(frame, schema, config),
        limitations=LIMITATIONS,
    )
    folder.mkdir(parents=True, exist_ok=True)
    ingestion._write_json_atomic(folder / EVALUATION_FILE, report)
    ingestion._write_json_atomic(build.final_dir(settings) / EVALUATION_FILE, report)
    log["runs"].append({"evaluated_at": now.isoformat(), "reevaluation": bool(log["runs"])})
    log_path.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    ref = str((folder / EVALUATION_FILE).relative_to(settings.project_root))
    registry.update_manifest(settings, manifest.model_copy(update={"final_evaluation_ref": ref}))
    registry.activate(settings, version)
    build.write_versions(settings)
    return report
