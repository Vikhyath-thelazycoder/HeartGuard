"""Training, comparison and selection (T-5.1-T-5.5; AC-ML-02/03). SYNTHETIC."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
import yaml

from heartguard.config.model_config import load_model_config
from heartguard.contracts.ml import ExperimentRecord, ModelComparison
from heartguard.errors import TrainingError
from heartguard.models import candidates, metrics, train

pytestmark = pytest.mark.model


def test_metrics_reward_good_probabilities() -> None:
    rng = np.random.default_rng(0)
    p = rng.uniform(0.01, 0.3, 5000)
    y = (rng.random(5000) < p).astype(float)
    good = metrics.compute_metrics(y, p)
    flat = metrics.compute_metrics(y, np.full(5000, y.mean()))
    assert good.log_loss < flat.log_loss and good.brier_skill > 0 > flat.brier_skill - 1e-9
    assert good.roc_auc is not None and good.roc_auc > 0.6 and flat.roc_auc == 0.5
    assert good.ece < 0.02
    assert good.calibration_slope == pytest.approx(1, abs=0.25)


def test_random_search_is_seeded_and_grids_are_complete(ml: Any) -> None:
    _, _, config = ml
    xgb = config.candidates["xgboost"]
    assert candidates.sample_params(xgb, 1) == candidates.sample_params(xgb, 1)
    assert candidates.sample_params(xgb, 1) != candidates.sample_params(xgb, 2)
    draws = candidates.sample_params(xgb, 1)
    assert all(0.01 <= d["learning_rate"] <= 0.3 for d in draws)
    assert candidates.sample_params(config.candidates["logistic_regression"], 1) == [
        {"C": 0.1},
        {"C": 1.0},
    ]


def test_training_writes_complete_records_for_every_candidate(ml: Any) -> None:
    settings, schema, config = ml
    result = train.run_training(settings, schema, config, run_id="t1")
    names = [r.candidate for r in result.rows]
    assert names == ["logistic_regression", "random_forest", "xgboost", "dummy_prevalence"]
    assert all(r.status == "ok" for r in result.rows)
    for name in names[:3]:
        record = ExperimentRecord.model_validate_json(
            (train.experiments_dir(settings) / "t1" / f"{name}.json").read_text()
        )
        # FR-ML-03: config, features, data version, split, seed, hyperparameters, metrics, duration
        assert record.split_id == result.split_id and record.model_frame_sha256
        assert record.features == tuple(f.name for f in schema.model_features)
        assert record.best_params and record.search["tried"] and record.cv_metrics
        assert len(record.fold_scores) == config.selection.cv_folds
        assert record.preprocessing["feature_names_out"]
        assert record.environment["scikit-learn"] and record.duration_seconds >= 0
    xgb = next(r for r in result.rows if r.candidate == "xgboost")
    assert xgb.metrics is not None
    assert (train.experiments_dir(settings) / "model_comparison.json").is_file()


def test_models_beat_the_prevalence_dummy_on_a_real_signal(ml: Any) -> None:
    settings, schema, config = ml
    result = train.run_training(
        settings, schema, config, names=["logistic_regression"], run_id="t2"
    )
    by_name = {r.candidate: r for r in result.rows}
    lr, dummy = by_name["logistic_regression"], by_name["dummy_prevalence"]
    assert lr.cv_log_loss is not None and dummy.cv_log_loss is not None
    assert lr.cv_log_loss < dummy.cv_log_loss
    assert lr.metrics is not None and lr.metrics.roc_auc is not None and lr.metrics.roc_auc > 0.65


def test_training_uses_train_and_validation_rows_only(
    ml: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, schema, config = ml
    x, y, rows, manifest = train.development_rows(settings, schema)
    assert manifest.selection_method == "cv_train_validation"
    assert set(rows["split"]) == {"train", "validation"}  # calibration and test never read (L6)


def test_a_failing_candidate_is_recorded_and_others_continue(
    ml: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, schema, config = ml
    real = candidates.fit_candidate

    def broken(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "random_forest":
            raise MemoryError("synthetic failure")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(candidates, "fit_candidate", broken)
    result = train.run_training(
        settings, schema, config, names=["logistic_regression", "random_forest"], run_id="t3"
    )
    status = {r.candidate: r.status for r in result.rows}
    assert status == {
        "logistic_regression": "ok",
        "random_forest": "failed",
        "dummy_prevalence": "ok",
    }
    record = ExperimentRecord.model_validate_json(
        (train.experiments_dir(settings) / "t3" / "random_forest.json").read_text()
    )
    assert "synthetic failure" in (record.error or "")


def test_select_freezes_the_best_and_prefers_simpler_within_the_tie_break(ml: Any) -> None:
    settings, schema, config = ml
    train.run_training(
        settings, schema, config, names=["logistic_regression", "random_forest"], run_id="t4"
    )
    selected = train.select_model(settings, config, "t4")
    reloaded = load_model_config(settings)
    assert reloaded.selected_model == selected
    data = yaml.safe_load((settings.project_root / "configs" / "model_config.yaml").read_text())
    assert data["selected_model"]["name"] == selected.name
    comparison = ModelComparison.model_validate_json(
        (train.experiments_dir(settings) / "model_comparison.json").read_text()
    )
    assert comparison.selected == selected.name

    rows = [
        r.model_copy(update={"cv_log_loss": loss})
        for r, loss in zip(comparison.rows, (0.1005, 0.1000, 0.2), strict=False)
    ]
    tie = comparison.model_copy(update={"rows": tuple(rows)})
    assert train.choose(tie, config)[0] == "logistic_regression"  # within 1 %: simpler wins


def test_trial_runs_cannot_be_selected(ml: Any) -> None:
    settings, schema, config = ml
    train.run_training(
        settings, schema, config, names=["logistic_regression"], max_rows=2000, run_id="t5"
    )
    with pytest.raises(TrainingError, match="trial run"):
        train.select_model(settings, config, "t5")


def test_selected_model_reproduces(ml: Any) -> None:
    settings, schema, config = ml
    train.run_training(settings, schema, config, names=["logistic_regression"], run_id="t6")
    train.select_model(settings, config, "t6")
    recorded, rerun = train.verify_reproducible(settings, schema, load_model_config(settings))
    assert rerun == pytest.approx(recorded, abs=1e-6)
