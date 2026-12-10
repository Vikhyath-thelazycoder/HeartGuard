"""Records for splits, experiments and model comparison (P4-P5, docs/05, docs/20).

Counts, settings and metrics only — never respondent values.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SplitCount(_Record):
    split: str
    group: str
    """``all``, ``women`` or ``men``."""
    rows: int
    positives: int
    prevalence_pct: float


class SplitManifest(_Record):
    """``data/processed/split_manifest.json`` (FR-ML-01, AC-ML-01)."""

    manifest_version: Literal[1] = 1
    split_id: str
    seed: int
    fractions: dict[str, float]
    stratify_by: tuple[str, ...]
    model_frame_sha256: str
    rows: int
    overall_prevalence_pct: float
    counts: tuple[SplitCount, ...]
    smallest_split_positives: int
    selection_method: Literal["cv_train_validation", "validation_split"]
    """CV on train+validation when a split has fewer positives than configured (D-046)."""
    heldout_states: tuple[int, ...]
    heldout_state_rows: int
    output_file: str
    output_sha256: str
    created_at: datetime


class Metrics(_Record):
    """Probability and ranking metrics (docs/05 §7). ECE uses 10 quantile bins."""

    log_loss: float
    brier: float
    brier_skill: float
    """1 - Brier / Brier of the prevalence model."""
    roc_auc: float | None
    pr_auc: float | None
    ece: float
    calibration_intercept: float | None = None
    calibration_slope: float | None = None
    prevalence: float
    rows: int
    positives: int


class FoldScore(_Record):
    fold: int
    log_loss: float
    best_iteration: int | None = None


class ExperimentRecord(_Record):
    """``reports/experiments/<run_id>/<candidate>.json`` (FR-ML-03, AC-ML-03)."""

    record_version: Literal[1] = 1
    run_id: str
    candidate: str
    status: Literal["ok", "failed"]
    error: str | None = None
    feature_schema_version: int
    model_frame_sha256: str
    split_id: str
    selection_method: str
    seed: int
    features: tuple[str, ...]
    preprocessing: dict[str, Any]
    """Scaling choice and the fitted preprocessor's output feature names."""
    search: dict[str, Any]
    """Space / grid, budget (n_iter), tuning rows, folds and every tried configuration's score."""
    best_params: dict[str, Any]
    cv_metrics: Metrics | None
    """Out-of-fold metrics on train+validation with the best parameters."""
    fold_scores: tuple[FoldScore, ...]
    duration_seconds: float
    peak_rss_bytes: int
    environment: dict[str, str]
    calibration: str = "none (chosen in P6, T-6.1)"
    threshold_method: str = "none (chosen in P6, T-6.2)"
    artifact_version: str | None = None
    created_at: datetime


class ComparisonRow(_Record):
    candidate: str
    status: str
    cv_log_loss: float | None
    cv_log_loss_sd: float | None
    metrics: Metrics | None
    accuracy_at_05: float | None
    duration_seconds: float


class ModelComparison(_Record):
    """``reports/experiments/model_comparison.json`` (served to the Model & Data page)."""

    report_version: Literal[1] = 1
    run_id: str
    split_id: str
    selection_method: str
    rows_used: int
    positives: int
    rows: tuple[ComparisonRow, ...]
    majority_class_accuracy: float
    selected: str | None
    selection_reason: str
    created_at: datetime
    notes: tuple[str, ...] = Field(default_factory=tuple)


# --- P6: calibration, thresholds, registry, final evaluation --------------------------------


class CalibratorScore(_Record):
    method: Literal["none", "sigmoid", "isotonic"]
    cv_log_loss: float
    cv_ece: float


class CalibrationCurve(_Record):
    label: str
    points: tuple[tuple[float, float], ...]
    """(mean predicted, observed rate) per quantile bin."""
    counts: tuple[int, ...]


class ThresholdRow(_Record):
    """An experimental cut-off (D-13): never used to label users."""

    name: Literal["T_youden", "T_sens80", "0.5"]
    threshold: float
    sensitivity: float
    specificity: float
    precision: float | None
    f1: float | None
    tp: int
    fp: int
    tn: int
    fn: int


class CalibrationReport(_Record):
    """``reports/final_evaluation/calibration.json`` (Model & Data page: curves + method)."""

    report_version: Literal[1] = 1
    model_version: str
    method: str
    """Chosen calibrator; fitted on the calibration split only (AC-ML-04)."""
    candidates: tuple[CalibratorScore, ...]
    selection_rule: str
    curves: tuple[CalibrationCurve, ...]
    """Development (out-of-fold) predictions before and after calibration."""
    before: Metrics
    after: Metrics
    thresholds: tuple[ThresholdRow, ...]
    threshold_note: str
    created_at: datetime


class ModelManifest(_Record):
    """``artifacts/models/<version>/manifest.json`` (docs/20 §3)."""

    schema_version: Literal[1] = 1
    model_version: str
    created_at: datetime
    git_commit: str
    dataset_version: str
    split_id: str
    model_frame_sha256: str
    feature_schema_version: int
    feature_names_in: tuple[str, ...]
    feature_names_out: tuple[str, ...]
    algorithm: str
    hyperparameters: dict[str, Any]
    tuning_summary: dict[str, Any]
    calibration: dict[str, Any]
    thresholds: tuple[ThresholdRow, ...]
    training_rows: int
    training_duration_s: float
    random_seed: int
    artifact_hashes: dict[str, str]
    reference_profile_hash: str
    final_evaluation_ref: str | None = None
    library_versions: dict[str, str]


class MetricCI(_Record):
    name: str
    value: float | None
    ci_low: float | None
    ci_high: float | None


class SubgroupRow(_Record):
    name: str
    """e.g. ``sex: female``."""
    rows: int
    positives: int
    suppressed: bool
    """Fewer than 100 positives (OQ-10): metrics withheld."""
    roc_auc: float | None
    brier: float | None
    calibration_in_the_large: float | None
    """Mean predicted minus observed rate."""


class ConfusionRow(_Record):
    threshold_name: str
    threshold: float
    tp: int
    fp: int
    tn: int
    fn: int
    sensitivity: float
    specificity: float
    precision: float | None


class HeldoutStatesResult(_Record):
    states: tuple[int, ...]
    training_rows: int
    evaluation_rows: int
    evaluation_positives: int
    metrics: Metrics
    note: str


class FinalEvaluation(_Record):
    """``reports/final_evaluation/evaluation.json`` (once per model version, AC-ML-06/07)."""

    report_version: Literal[1] = 1
    model_version: str
    evaluated_at: datetime
    reevaluation: bool
    test_rows: int
    test_positives: int
    prevalence: float
    weighted_prevalence: float
    metrics: tuple[MetricCI, ...]
    bootstrap: dict[str, Any]
    majority_class_accuracy: float
    confusion: tuple[ConfusionRow, ...]
    calibration_curve: CalibrationCurve
    subgroups: tuple[SubgroupRow, ...]
    weighted_metrics: dict[str, float | None]
    heldout_states: HeldoutStatesResult | None
    shift: dict[str, Any]
    limitations: tuple[str, ...]
