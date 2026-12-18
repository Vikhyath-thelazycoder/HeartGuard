"""Build the registered model from the frozen configuration (T-6.1-T-6.3, docs/20 §5 steps 2-3).

1. Refit the selected configuration on the development rows (train + validation, D-046).
2. Choose and fit the calibrator on the calibration split (``calibration.choose_calibrator``).
3. Thresholds and before/after curves from the training run's out-of-fold predictions.
4. Reference profile of the training rows (aggregates only; input checks in P7).
5. Register under ``artifacts/models/<version>/`` and write the calibration report.

The test split is not read here; it is used once by ``heartguard evaluate final``.
"""

from __future__ import annotations

import io
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import ModelConfig
from heartguard.config.settings import Settings
from heartguard.contracts.ml import CalibrationReport, ExperimentRecord, ModelManifest
from heartguard.data import ingestion, splitting
from heartguard.data.leakage_audit import DERIVED_INPUTS
from heartguard.errors import CalibrationError, TrainingError
from heartguard.explainability import shap_explainer
from heartguard.features.preprocessing import _as_levels, model_inputs
from heartguard.models import calibration, candidates, metrics, registry, train
from heartguard.reporting.data_quality_report import DATASET_VERSION

FINAL_DIR = Path("final_evaluation")
BACKGROUND_FILE = "shap_background.npy"
SHAP_FILE = "shap_global.json"
BACKGROUND_ROWS = 1000
GLOBAL_SHAP_ROWS = 5000
CALIBRATION_FILE = "calibration.json"
VERSIONS_FILE = "versions.json"
CALIBRATION_FOLDS = 5
PROFILE_QUANTILES = (0.005, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 0.995)
THRESHOLD_NOTE = (
    "Experimental cut-offs from development predictions (D-13). They illustrate "
    "trade-offs only and are never used to label anyone in the app."
)


def final_dir(settings: Settings, version: str | None = None) -> Path:
    base = settings.reports_dir / FINAL_DIR
    return base / version if version else base


def reference_profile(frame: pd.DataFrame, schema: FeatureSchema) -> dict[str, Any]:
    """Distribution summary of the rows the model was fitted on (no individual values)."""
    profile: dict[str, Any] = {"rows": len(frame), "features": {}}
    for feature in schema.model_features:
        values = frame[feature.name]
        entry: dict[str, Any] = {
            "kind": feature.kind,
            "missing_rate": round(float(values.isna().mean()), 6),
        }
        known = values.dropna()
        if feature.kind == "numeric":
            entry["quantiles"] = {
                str(q): round(float(known.quantile(q)), 4) for q in PROFILE_QUANTILES
            }
            entry["support_range"] = support_range(schema, feature.name)
        else:  # shares of the model's own levels (yes / no / not_reported, female / male)
            shares = _as_levels(frame[[feature.name]])[feature.name].value_counts(normalize=True)
            entry["shares"] = {str(k): round(float(v), 6) for k, v in shares.items()}
        profile["features"][feature.name] = entry
    coded = [f.name for f in schema.model_features if f.kind != "numeric"]
    levels = _as_levels(frame[coded])
    combos = levels.astype(str).agg("|".join, axis=1).value_counts()
    profile["joint"] = {"features": coded, "counts": {k: int(v) for k, v in combos.items()}}
    return profile


def support_range(schema: FeatureSchema, name: str) -> list[float]:
    """The cleaning range training values were limited to (derived features use their inputs')."""
    source = DERIVED_INPUTS.get(name, (name,))[0]
    cleaning = schema.field(source).cleaning
    if cleaning is None or cleaning.valid_range is None:
        raise CalibrationError(f"no valid range for {name}")
    return [float(cleaning.valid_range[0]), float(cleaning.valid_range[1])]


def _oof(settings: Settings, run_id: str, name: str, schema: FeatureSchema) -> pd.DataFrame:
    path = train.predictions_dir(settings, run_id) / f"{name}.parquet"
    if not path.is_file():
        raise CalibrationError(
            f"out-of-fold predictions for {name} (run {run_id}) not found; "
            "re-run `heartguard train run`"
        )
    return pd.read_parquet(path)


def build_model(
    settings: Settings, schema: FeatureSchema, config: ModelConfig, version: str | None = None
) -> tuple[ModelManifest, CalibrationReport]:
    selected = config.selected_model
    if selected is None:
        raise TrainingError("no selected model; run `heartguard train select` first")
    started = time.monotonic()
    frame, split = splitting.load_split_frame(settings, schema)
    dev = frame[frame["split"].isin(train.DEV_SPLITS[split.selection_method])]
    cal = frame[frame["split"] == "calibration"]
    target = schema.target.name
    seed = config.selection.seed

    spec = config.candidates[selected.name]
    pipeline, _ = candidates.fit_candidate(
        selected.name,
        spec,
        dict(selected.params),
        schema,
        model_inputs(dev, schema),
        dev[target].astype(int),
        seed,
    )
    y_cal = cal[target].to_numpy(dtype=float)
    raw_cal = candidates.predict_proba(pipeline, model_inputs(cal, schema))
    method, scores = calibration.choose_calibrator(raw_cal, y_cal, CALIBRATION_FOLDS, seed)
    calibrator = calibration.Calibrator(method).fit(raw_cal, y_cal)

    oof = _oof(settings, selected.run_id, selected.name, schema)
    y_dev, p_before = oof["y"].to_numpy(dtype=float), oof["p"].to_numpy(dtype=float)
    p_after = metrics.clip(calibrator.transform(p_before))
    before, after = (
        metrics.compute_metrics(y_dev, p_before),
        metrics.compute_metrics(y_dev, p_after),
    )
    cuts = calibration.thresholds(y_dev, p_after)

    version = version or f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{selected.name.replace('_', '-')}"
    features = tuple(f.name for f in schema.model_features)
    model = calibration.CalibratedModel(
        pipeline, calibrator, features, {"version": version, "algorithm": selected.name}
    )
    # SHAP: 1,000-row training background; global importance on rows the model was not fitted on
    background_rows, _ = train_test_split(
        dev, train_size=min(BACKGROUND_ROWS, len(dev) - 2), stratify=dev[target], random_state=seed
    )
    background = shap_explainer.preprocess(model, background_rows)
    explainer = shap_explainer.make_explainer(model, background)
    sample = (
        cal
        if len(cal) <= GLOBAL_SHAP_ROWS
        else train_test_split(
            cal, train_size=GLOBAL_SHAP_ROWS, stratify=cal[target], random_state=seed
        )[0]
    )
    importance = shap_explainer.global_importance(model, schema, explainer, sample)
    shap_report = {
        "model_version": version,
        "scale": shap_explainer.SCALE.get(selected.name, "model score"),
        "sample": f"{len(sample)} calibration-split rows (not used to fit the model)",
        "background_rows": len(background),
        "features": importance,
        "note": "Mean |SHAP| per question: what the model relies on, not causes.",
    }
    buffer = io.BytesIO()
    np.save(buffer, background, allow_pickle=False)
    record = ExperimentRecord.model_validate_json(
        (train.experiments_dir(settings) / selected.run_id / f"{selected.name}.json").read_text(
            "utf-8"
        )
    )
    env = train.environment()
    manifest = registry.write_model(
        settings,
        version,
        model,
        reference_profile(dev, schema),
        {
            "created_at": datetime.now(UTC),
            "git_commit": env["git_commit"],
            "dataset_version": DATASET_VERSION,
            "split_id": split.split_id,
            "model_frame_sha256": split.model_frame_sha256,
            "feature_schema_version": schema.schema_version,
            "feature_names_in": features,
            "feature_names_out": tuple(pipeline.named_steps["preprocess"].get_feature_names_out()),
            "algorithm": selected.name,
            "hyperparameters": dict(selected.params),
            "tuning_summary": {
                "run_id": selected.run_id,
                "selection_method": split.selection_method,
                "cv_log_loss": selected.cv_log_loss,
                "tried": len(record.search["tried"]),
                "tuning_folds": record.search["tuning_folds"],
                "comparison_folds": record.search["comparison_folds"],
            },
            "calibration": {
                "method": method,
                "fitted_on": "calibration split",
                "rows": len(cal),
                "ece_before": before.ece,
                "ece_after": after.ece,
                "candidates": [s.model_dump() for s in scores],
            },
            "thresholds": cuts,
            "training_rows": len(dev),
            "training_duration_s": round(time.monotonic() - started, 2),
            "random_seed": seed,
            "library_versions": {k: v for k, v in env.items() if k != "git_commit"},
        },
        extra_files={
            BACKGROUND_FILE: buffer.getvalue(),
            SHAP_FILE: (json.dumps(shap_report, indent=2) + "\n").encode("utf-8"),
        },
    )
    report = CalibrationReport(
        model_version=version,
        method=method,
        candidates=scores,
        selection_rule=(
            f"lowest {CALIBRATION_FOLDS}-fold log loss within the calibration split; "
            f"the simpler method wins within {calibration.TIE_BREAK:.1%}"
        ),
        curves=(
            calibration.reliability_curve(y_dev, p_before, "before calibration"),
            calibration.reliability_curve(y_dev, p_after, f"after calibration ({method})"),
        ),
        before=before,
        after=after,
        thresholds=cuts,
        threshold_note=THRESHOLD_NOTE,
        created_at=datetime.now(UTC),
    )
    for folder in (final_dir(settings, version), final_dir(settings)):
        folder.mkdir(parents=True, exist_ok=True)
        ingestion._write_json_atomic(folder / CALIBRATION_FILE, report)
        (folder / SHAP_FILE).write_text(json.dumps(shap_report, indent=2) + "\n", encoding="utf-8")
    write_versions(settings)
    return manifest, report


def write_versions(settings: Settings) -> None:
    folder = final_dir(settings)
    folder.mkdir(parents=True, exist_ok=True)
    payload = {"models": registry.versions(settings)}
    (folder / VERSIONS_FILE).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
