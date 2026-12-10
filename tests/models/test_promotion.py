"""Calibration, thresholds, registry, final evaluation, model card (T-6.1-T-6.6; AC-ML-04..07,
AC-SEC-03, leakage L6). SYNTHETIC."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from heartguard.config import Settings
from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import ModelConfig, load_model_config
from heartguard.contracts.ml import CalibrationReport, FinalEvaluation
from heartguard.data import cleaning, splitting
from heartguard.errors import ArtifactError
from heartguard.models import build, calibration, evaluate, registry, train
from heartguard.reporting.model_card import write_model_card
from tests.data.conftest import synthetic_model_frame, write_model_frame

pytestmark = pytest.mark.model
ROWS = 8000


@pytest.fixture
def built(ml: Any) -> tuple[Settings, FeatureSchema, ModelConfig, str]:
    """Train (LR only), select and build — with test rows poisoned so any read of them fails."""
    settings, schema, config = ml
    write_model_frame(settings, synthetic_model_frame(schema, rows=ROWS))
    splitting.build_splits(settings, schema, config)
    frame, _ = splitting.load_split_frame(settings, schema)
    test_ids = set(frame.loc[frame["split"] == "test", "record_id"])
    poisoned = cleaning.read_model_frame(settings)
    poisoned.loc[poisoned["record_id"].isin(test_ids), "sex"] = "POISON"  # unknown level -> error
    write_model_frame(settings, poisoned)
    splitting.build_splits(settings, schema, config)  # same assignment, new frame hash
    train.run_training(settings, schema, config, names=["logistic_regression"], run_id="p1")
    train.select_model(settings, config, "p1")
    config = load_model_config(settings)
    manifest, _ = build.build_model(settings, schema, config, version="test-model-1")
    return settings, schema, config, manifest.model_version


def _unpoison(settings: Settings, schema: FeatureSchema, config: ModelConfig) -> None:
    frame = cleaning.read_model_frame(settings)
    frame.loc[frame["sex"] == "POISON", "sex"] = "female"
    write_model_frame(settings, frame)
    splitting.build_splits(settings, schema, config)


# --- calibration and thresholds ------------------------------------------------------------


def test_calibrators_fix_miscalibrated_probabilities() -> None:
    rng = np.random.default_rng(1)
    true = rng.uniform(0.005, 0.2, 20000)
    y = (rng.random(20000) < true).astype(float)
    raw = np.clip(true * 2.5, 0, 0.99)  # systematically too high
    method, scores = calibration.choose_calibrator(raw, y, folds=5, seed=0)
    assert method in ("sigmoid", "isotonic")
    by = {s.method: s for s in scores}
    assert by[method].cv_log_loss < by["none"].cv_log_loss


def test_well_calibrated_probabilities_keep_no_calibration() -> None:
    rng = np.random.default_rng(2)
    p = rng.uniform(0.005, 0.2, 20000)
    y = (rng.random(20000) < p).astype(float)
    method, _ = calibration.choose_calibrator(p, y, folds=5, seed=0)
    assert method == "none"  # simplest within the tie-break


def test_thresholds_follow_their_definitions() -> None:
    rng = np.random.default_rng(3)
    p = rng.uniform(0, 1, 5000)
    y = (rng.random(5000) < p * 0.3).astype(float)
    rows = {t.name: t for t in calibration.thresholds(y, p)}
    assert rows["T_sens80"].sensitivity >= 0.80
    assert rows["0.5"].threshold == 0.5
    youden = rows["T_youden"].sensitivity + rows["T_youden"].specificity
    for t in np.linspace(0.05, 0.95, 19):
        c = calibration.confusion(y, p, float(t))
        assert c["sensitivity"] + c["specificity"] <= youden + 1e-9


# --- build: never reads the test split (L6), calibrator only from the calibration split ----


def test_build_never_reads_the_test_split(built: Any) -> None:
    settings, schema, config, version = built  # the fixture would have failed on a test-row read
    report = CalibrationReport.model_validate_json(
        (build.final_dir(settings) / build.CALIBRATION_FILE).read_text()
    )
    assert report.model_version == version
    assert [c.label for c in report.curves][0] == "before calibration"
    assert {t.name for t in report.thresholds} == {"T_youden", "T_sens80", "0.5"}


def test_calibrator_is_fitted_on_calibration_rows_only(
    ml: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, schema, config = ml
    train.run_training(settings, schema, config, names=["logistic_regression"], run_id="c1")
    train.select_model(settings, config, "c1")
    seen: list[int] = []
    real_fit = calibration.Calibrator.fit

    def spy(self: calibration.Calibrator, p: np.ndarray, y: np.ndarray) -> calibration.Calibrator:
        seen.append(len(p))
        return real_fit(self, p, y)

    monkeypatch.setattr(calibration.Calibrator, "fit", spy)
    build.build_model(settings, schema, load_model_config(settings), version="spy-model")
    frame, _ = splitting.load_split_frame(settings, schema)
    n_cal = int((frame["split"] == "calibration").sum())
    assert seen and max(seen) == n_cal  # CV folds are smaller; the final fit uses exactly the split


# --- registry ---------------------------------------------------------------------------


def test_registry_refuses_tampered_files_and_bad_version_names(built: Any) -> None:
    settings, _, _, version = built
    registry.verify(settings, version)
    folder = registry.model_dir(settings, version)
    with (folder / registry.MODEL_FILE).open("ab") as fh:
        fh.write(b"tampered")
    with pytest.raises(ArtifactError, match="does not match its hash"):
        registry.load(settings, version)
    for bad in ("../../etc", "UPPER", "a/b", ""):
        with pytest.raises(ArtifactError):
            registry.model_dir(settings, bad)


def test_versions_cannot_be_overwritten(built: Any) -> None:
    settings, schema, config, version = built
    with pytest.raises(ArtifactError, match="already exists"):
        build.build_model(settings, schema, config, version=version)


# --- final evaluation ---------------------------------------------------------------------


def test_final_evaluation_runs_once_and_activates_the_model(built: Any) -> None:
    settings, schema, config, version = built
    with pytest.raises(ValueError):  # the poisoned test rows prove only this step reads them
        evaluate.final_evaluation(settings, schema, config, version, resamples=20)
    _unpoison(settings, schema, config)
    assert registry.active_version(settings) is None
    report = evaluate.final_evaluation(settings, schema, config, version, resamples=50)
    assert registry.active_version(settings) == version
    names = {m.name for m in report.metrics}
    assert {"Log loss", "ROC-AUC", "PR-AUC", "Brier score", "ECE"} <= names
    for m in report.metrics:
        if m.value is not None and m.ci_low is not None and m.ci_high is not None:
            assert m.ci_low <= m.value + 1e-9 and m.value <= m.ci_high + 1e-9
    assert {c.threshold_name for c in report.confusion} == {"T_youden", "T_sens80", "0.5"}
    assert report.heldout_states is not None and report.heldout_states.evaluation_rows > 0
    assert all(g.suppressed == (g.positives < 100) for g in report.subgroups)
    assert all(g.roc_auc is None for g in report.subgroups if g.suppressed)
    assert not report.reevaluation
    saved = FinalEvaluation.model_validate_json(
        (build.final_dir(settings) / evaluate.EVALUATION_FILE).read_text()
    )
    assert saved.model_version == version
    assert registry.read_manifest(settings, version).final_evaluation_ref

    with pytest.raises(evaluate.EvaluationRefusedError, match="used once"):
        evaluate.final_evaluation(settings, schema, config, version, resamples=20)
    again = evaluate.final_evaluation(
        settings, schema, config, version, allow_reevaluation=True, resamples=20
    )
    assert again.reevaluation  # recorded, never silent


def test_model_card_is_filled_from_reports(built: Any) -> None:
    settings, schema, config, version = built
    _unpoison(settings, schema, config)
    evaluate.final_evaluation(settings, schema, config, version, resamples=20)
    text = write_model_card(settings, schema)
    assert f"`{version}`" in text and "Prohibited interpretations" in text
    report = FinalEvaluation.model_validate_json(
        (build.final_dir(settings) / evaluate.EVALUATION_FILE).read_text()
    )
    auc = next(m for m in report.metrics if m.name == "ROC-AUC")
    assert f"{auc.value:.4f}" in text  # numbers come from the report file
    assert (Path(build.final_dir(settings)) / "model_card.md").is_file()
    assert "versions.json" in {p.name for p in build.final_dir(settings).iterdir()}


def test_reference_profile_holds_only_aggregates(built: Any) -> None:
    settings, schema, _, version = built
    _, _, profile = registry.load(settings, version)
    bmi = profile["features"]["bmi"]
    assert set(bmi) == {"kind", "missing_rate", "quantiles", "support_range"}
    assert bmi["support_range"] == [12.0, 60.0]  # the cleaning range, not a respondent's value
    assert sum(profile["joint"]["counts"].values()) == profile["rows"]
    assert profile["features"]["sex"]["shares"].keys() <= {"female", "male"}
    _ = pd  # pandas used by fixtures
