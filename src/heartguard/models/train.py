"""Candidate training, comparison and selection (T-5.1-T-5.5, docs/05 §5-9, D-046).

``run_training``
  1. Development rows = train + validation when the split manifest says so (D-046), else train
     (validation then scores the candidates).
  2. Tuning: each candidate's grid / random draws are scored by stratified k-fold log loss
     (``tuning_folds``) on a stratified subsample of the development rows.
  3. Comparison: the best configuration is scored again by out-of-fold predictions over all
     development rows (``cv_folds``); the same folds for every candidate and the dummy.
  4. Records: one ``ExperimentRecord`` per candidate, out-of-fold predictions, and
     ``model_comparison.json``. A failed candidate is recorded and the others continue.

``select_model`` picks the lowest log loss (simpler model within the tie-break) and writes it to
``configs/model_config.yaml``. Calibration and test rows are never read here (L6).
"""

from __future__ import annotations

import logging
import platform
import resource
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.model_selection import StratifiedKFold, train_test_split

from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import (
    MODEL_CONFIG_FILE,
    CandidateName,
    ModelConfig,
    SelectedModel,
)
from heartguard.config.settings import Settings
from heartguard.contracts.ml import (
    ComparisonRow,
    ExperimentRecord,
    FoldScore,
    Metrics,
    ModelComparison,
    SplitManifest,
)
from heartguard.data import ingestion, splitting
from heartguard.errors import TrainingError
from heartguard.features.preprocessing import model_inputs
from heartguard.models import candidates, metrics

logger = logging.getLogger(__name__)

EXPERIMENTS_DIR = Path("experiments")
COMPARISON_FILE = "model_comparison.json"
EARLY_STOP_SHARE = 0.10
DEV_SPLITS = {"cv_train_validation": ("train", "validation"), "validation_split": ("train",)}


def experiments_dir(settings: Settings) -> Path:
    return settings.reports_dir / EXPERIMENTS_DIR


def predictions_dir(settings: Settings, run_id: str) -> Path:
    """Out-of-fold predictions (row level) stay under data/, which is never committed."""
    return settings.data_dir / "processed" / "experiments" / run_id


def environment() -> dict[str, str]:
    try:
        commit = (
            subprocess.run(  # noqa: S603 — fixed arguments, no user input
                [shutil.which("git") or "git", "rev-parse", "--short", "HEAD"],  # noqa: S607
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            ).stdout.strip()
            or "none"
        )
    except (OSError, subprocess.SubprocessError):
        commit = "unknown"
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
        "xgboost": xgboost.__version__,
        "git_commit": commit,
    }


def _peak_rss() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def _fit(
    name: str,
    config: ModelConfig,
    params: dict[str, Any],
    schema: FeatureSchema,
    x: pd.DataFrame,
    y: pd.Series,
    seed: int,
) -> tuple[Any, int | None]:
    """Fit one candidate; XGBoost early-stops on a slice of the *training* rows only."""
    spec = config.candidates[name]  # type: ignore[index]
    if name != "xgboost":
        return candidates.fit_candidate(name, spec, params, schema, x, y, seed)
    x_fit, x_es, y_fit, y_es = train_test_split(
        x, y, test_size=EARLY_STOP_SHARE, stratify=y, random_state=seed
    )
    return candidates.fit_candidate(name, spec, params, schema, x_fit, y_fit, seed, (x_es, y_es))


def cv_score(
    name: str,
    config: ModelConfig,
    params: dict[str, Any],
    schema: FeatureSchema,
    x: pd.DataFrame,
    y: pd.Series,
    folds: int,
    seed: int,
) -> tuple[np.ndarray, list[FoldScore]]:
    """Out-of-fold probabilities and per-fold log loss for one configuration."""
    oof = np.full(len(y), np.nan)
    scores: list[FoldScore] = []
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    for fold, (tr, va) in enumerate(splitter.split(x, y)):
        model, best = _fit(name, config, params, schema, x.iloc[tr], y.iloc[tr], seed)
        oof[va] = candidates.predict_proba(model, x.iloc[va])
        loss = metrics.compute_metrics(y.iloc[va], oof[va]).log_loss
        scores.append(FoldScore(fold=fold, log_loss=loss, best_iteration=best))
    return oof, scores


def _tuning_rows(
    x: pd.DataFrame, y: pd.Series, limit: int, seed: int
) -> tuple[pd.DataFrame, pd.Series]:
    if len(y) <= limit:
        return x, y
    x_sub, _, y_sub, _ = train_test_split(x, y, train_size=limit, stratify=y, random_state=seed)
    return x_sub, y_sub


def development_rows(
    settings: Settings, schema: FeatureSchema, max_rows: int | None = None
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, SplitManifest]:
    """(features, target, full rows incl. key and split) for the rows selection may use."""
    frame, manifest = splitting.load_split_frame(settings, schema)
    dev = frame[frame["split"].isin(DEV_SPLITS[manifest.selection_method])].reset_index(drop=True)
    if max_rows is not None and len(dev) > max_rows:  # quick trial runs only
        dev, _ = train_test_split(
            dev, train_size=max_rows, stratify=dev[schema.target.name], random_state=manifest.seed
        )
        dev = dev.reset_index(drop=True)
    return model_inputs(dev, schema), dev[schema.target.name].astype(int), dev, manifest


def run_candidate(
    name: str,
    settings: Settings,
    schema: FeatureSchema,
    config: ModelConfig,
    x: pd.DataFrame,
    y: pd.Series,
    rows: pd.DataFrame,
    manifest: SplitManifest,
    run_id: str,
) -> tuple[ExperimentRecord, np.ndarray | None]:
    """Tune, score and record one candidate (never raises for a model failure)."""
    sel = config.selection
    spec = config.candidates[name]  # type: ignore[index]
    started = time.monotonic()
    tried: list[dict[str, Any]] = []
    try:
        x_tune, y_tune = _tuning_rows(x, y, sel.tuning_subsample_rows, sel.seed)
        best_params: dict[str, Any] = {}
        best_loss = float("inf")
        for params in candidates.sample_params(spec, sel.seed):
            _, scores = cv_score(
                name, config, params, schema, x_tune, y_tune, sel.tuning_folds, sel.seed
            )
            loss = float(np.mean([s.log_loss for s in scores]))
            tried.append(
                {
                    "params": params,
                    "mean_log_loss": round(loss, 6),
                    "best_iterations": [s.best_iteration for s in scores if s.best_iteration],
                }
            )
            if loss < best_loss:
                best_loss, best_params = loss, params
        if manifest.selection_method == "cv_train_validation":
            oof, folds = cv_score(name, config, best_params, schema, x, y, sel.cv_folds, sel.seed)
            scored_y = y
        else:
            frame, _ = splitting.load_split_frame(settings, schema)
            val = frame[frame["split"] == "validation"]
            model, best = _fit(name, config, best_params, schema, x, y, sel.seed)
            oof = candidates.predict_proba(model, model_inputs(val, schema))
            scored_y = val[schema.target.name].astype(int)
            folds = [
                FoldScore(
                    fold=0,
                    log_loss=metrics.compute_metrics(scored_y, oof).log_loss,
                    best_iteration=best,
                )
            ]
        if name == "xgboost":  # trees for the final refit without early stopping
            iterations = [s.best_iteration for s in folds if s.best_iteration]
            best_params = {**best_params, "n_estimators": int(round(float(np.mean(iterations))))}
        record_metrics: Metrics | None = metrics.compute_metrics(scored_y, oof)
        status: Literal["ok", "failed"] = "ok"
        error: str | None = None
    except Exception as exc:  # noqa: BLE001 — a failed candidate is recorded, others continue
        logger.exception("candidate %s failed", name)
        oof, folds, record_metrics, best_params = None, [], None, {}
        status, error = "failed", f"{type(exc).__name__}: {exc}"
    record = ExperimentRecord(
        run_id=run_id,
        candidate=name,
        status=status,
        error=error,
        feature_schema_version=schema.schema_version,
        model_frame_sha256=manifest.model_frame_sha256,
        split_id=manifest.split_id,
        selection_method=manifest.selection_method,
        seed=sel.seed,
        features=tuple(f.name for f in schema.model_features),
        preprocessing=_preprocessing_contract(name, config, schema, x, y),
        search={
            "grid": spec.grid,
            "space": spec.space,
            "n_iter": spec.n_iter,
            "fixed": spec.fixed,
            "tuning_rows": int(min(len(y), sel.tuning_subsample_rows)),
            "tuning_folds": sel.tuning_folds,
            "comparison_folds": sel.cv_folds,
            "tried": tried,
        },
        best_params=best_params,
        cv_metrics=record_metrics,
        fold_scores=tuple(folds),
        duration_seconds=round(time.monotonic() - started, 2),
        peak_rss_bytes=_peak_rss(),
        environment=environment(),
        created_at=datetime.now(UTC),
    )
    return record, oof


def _preprocessing_contract(
    name: str, config: ModelConfig, schema: FeatureSchema, x: pd.DataFrame, y: pd.Series
) -> dict[str, Any]:
    from heartguard.features.preprocessing import build_preprocessor

    spec = config.candidates[name]  # type: ignore[index]
    pre = build_preprocessor(schema, scale_numeric=spec.scale_numeric).fit(
        x.head(2000), y.head(2000)
    )
    return {
        "scale_numeric": spec.scale_numeric,
        "feature_names_out": list(pre.get_feature_names_out()),
    }


def run_training(
    settings: Settings,
    schema: FeatureSchema,
    config: ModelConfig,
    names: list[str] | None = None,
    max_rows: int | None = None,
    run_id: str | None = None,
) -> ModelComparison:
    """Train every (or the named) candidate, write records and the comparison report."""
    x, y, rows, manifest = development_rows(settings, schema, max_rows)
    run_id = run_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = experiments_dir(settings) / run_id
    out.mkdir(parents=True, exist_ok=True)
    preds = predictions_dir(settings, run_id)
    preds.mkdir(parents=True, exist_ok=True)
    scored_rows = rows if manifest.selection_method == "cv_train_validation" else None

    table: list[ComparisonRow] = []
    keys = rows[schema.key_field]
    for name in names or list(config.candidates):
        logger.info("training %s", name)
        record, oof = run_candidate(name, settings, schema, config, x, y, rows, manifest, run_id)
        ingestion._write_json_atomic(out / f"{name}.json", record)
        if oof is not None and scored_rows is not None:
            pd.DataFrame({schema.key_field: keys, "y": y, "p": oof}).to_parquet(
                preds / f"{name}.parquet"
            )
        losses = [f.log_loss for f in record.fold_scores]
        table.append(
            ComparisonRow(
                candidate=name,
                status=record.status,
                cv_log_loss=record.cv_metrics.log_loss if record.cv_metrics else None,
                cv_log_loss_sd=round(float(np.std(losses)), 6) if len(losses) > 1 else None,
                metrics=record.cv_metrics,
                accuracy_at_05=round(metrics.accuracy(y, oof), 6)
                if oof is not None and len(oof) == len(y)
                else None,
                duration_seconds=record.duration_seconds,
            )
        )

    # reference points on the same folds: predict the training-fold prevalence for everyone
    prior = np.full(len(y), np.nan)
    for tr, va in StratifiedKFold(
        config.selection.cv_folds, shuffle=True, random_state=config.selection.seed
    ).split(x, y):
        prior[va] = y.iloc[tr].mean()
    table.append(
        ComparisonRow(
            candidate="dummy_prevalence",
            status="ok",
            cv_log_loss=metrics.compute_metrics(y, prior).log_loss,
            cv_log_loss_sd=None,
            metrics=metrics.compute_metrics(y, prior),
            accuracy_at_05=round(metrics.accuracy(y, prior), 6),
            duration_seconds=0.0,
        )
    )
    majority = round(float(1 - y.mean()), 6)
    comparison = ModelComparison(
        run_id=run_id,
        split_id=manifest.split_id,
        selection_method=manifest.selection_method,
        rows_used=len(y),
        positives=int(y.sum()),
        rows=tuple(table),
        majority_class_accuracy=majority,
        selected=None,
        selection_reason="not selected yet (run `heartguard train select`)",
        created_at=datetime.now(UTC),
        notes=(
            "Metrics are out-of-fold on train+validation (D-046); the test split is untouched.",
            "Accuracy is shown only beside the majority-class baseline: always answering 'no' "
            f"is {majority:.1%} accurate here.",
        )
        + (("TRIAL RUN on a subsample (--max-rows); not for selection.",) if max_rows else ()),
    )
    ingestion._write_json_atomic(out / COMPARISON_FILE, comparison)
    if not max_rows:
        ingestion._write_json_atomic(experiments_dir(settings) / COMPARISON_FILE, comparison)
    return comparison


def latest_run(settings: Settings) -> str:
    runs = (
        sorted(
            p.name for p in experiments_dir(settings).iterdir() if (p / COMPARISON_FILE).is_file()
        )
        if experiments_dir(settings).is_dir()
        else []
    )
    if not runs:
        raise TrainingError("no training run found; run `heartguard train run` first")
    return runs[-1]


def choose(comparison: ModelComparison, config: ModelConfig) -> tuple[str, str]:
    """(candidate, reason): lowest log loss; within the tie-break, the simpler model."""
    ok = {
        r.candidate: r.cv_log_loss
        for r in comparison.rows
        if r.status == "ok" and r.cv_log_loss is not None and r.candidate in config.candidates
    }
    if not ok:
        raise TrainingError("no candidate finished successfully")
    best = min(ok.values())
    close = [
        name
        for name in config.selection.simplicity_order
        if name in ok and ok[name] <= best * (1 + config.selection.tie_break_relative)
    ]
    chosen = close[0]
    reason = (
        f"lowest out-of-fold log loss {best:.6f}"
        if ok[chosen] == best
        else f"within {config.selection.tie_break_relative:.0%} of the best ({best:.6f}), simpler"
    )
    return chosen, f"{chosen}: {ok[chosen]:.6f} — {reason}"


def select_model(
    settings: Settings, config: ModelConfig, run_id: str | None = None
) -> SelectedModel:
    """Freeze the chosen candidate in ``configs/model_config.yaml`` (T-5.5)."""
    run_id = run_id or latest_run(settings)
    folder = experiments_dir(settings) / run_id
    comparison = ModelComparison.model_validate_json((folder / COMPARISON_FILE).read_text("utf-8"))
    if any("TRIAL RUN" in note for note in comparison.notes):
        raise TrainingError(f"run {run_id} is a trial run on a subsample; train on all rows first")
    name, reason = choose(comparison, config)
    record = ExperimentRecord.model_validate_json((folder / f"{name}.json").read_text("utf-8"))
    if record.cv_metrics is None:
        raise TrainingError(f"{name} has no cross-validated metrics in run {run_id}")
    selected = SelectedModel(
        name=cast(CandidateName, name),
        params=record.best_params,
        run_id=run_id,
        cv_log_loss=record.cv_metrics.log_loss,
        reason=reason,
    )
    _write_selected(settings, selected)
    final = comparison.model_copy(update={"selected": name, "selection_reason": reason})
    ingestion._write_json_atomic(folder / COMPARISON_FILE, final)
    ingestion._write_json_atomic(experiments_dir(settings) / COMPARISON_FILE, final)
    return selected


def _write_selected(settings: Settings, selected: SelectedModel) -> None:
    import json

    path = settings.project_root / MODEL_CONFIG_FILE
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("selected_model:"))
    block = [
        "selected_model:                # frozen by `heartguard train select` (T-5.5)",
        f"  name: {selected.name}",
        f"  params: {json.dumps(selected.params)}",
        f"  run_id: '{selected.run_id}'",
        f"  cv_log_loss: {selected.cv_log_loss}",
        f"  reason: {json.dumps(selected.reason)}",
    ]
    end = start + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    path.write_text("\n".join(lines[:start] + block + lines[end:]) + "\n", encoding="utf-8")


def verify_reproducible(
    settings: Settings, schema: FeatureSchema, config: ModelConfig
) -> tuple[float, float]:
    """Re-score the frozen configuration on the same folds; returns (recorded, re-run) log loss."""
    if config.selected_model is None:
        raise TrainingError("no selected model; run `heartguard train select` first")
    sel = config.selected_model
    x, y, _, manifest = development_rows(settings, schema)
    params = dict(sel.params)
    if sel.name == "xgboost":
        params.pop("n_estimators", None)  # re-derived by early stopping, as in the original run
    oof, _ = cv_score(
        sel.name, config, params, schema, x, y, config.selection.cv_folds, config.selection.seed
    )
    return sel.cv_log_loss, metrics.compute_metrics(y, oof).log_loss
