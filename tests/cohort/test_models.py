"""P15: splits, leakage, person-years, competing-risk metrics, models, train/evaluate. SYNTHETIC."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from heartguard.cli import main
from heartguard.cohort import dataset as ds
from heartguard.cohort import metrics as m
from heartguard.cohort.models import MODELS, make
from heartguard.cohort.store import read_cohort
from heartguard.config import load_settings
from heartguard.config.cohort_model_config import SPLITS, load_cohort_model_config
from heartguard.errors import ReevaluationRefused

pytestmark = pytest.mark.model
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A 20,000-person cohort with fast evaluation settings (not a sample, for the pipeline)."""
    root = tmp_path_factory.mktemp("p15")
    shutil.copytree(REPO / "configs", root / "configs")
    shutil.copytree(REPO / "docs" / "evidence", root / "docs" / "evidence")
    path = root / "configs" / "cohort_model.yaml"
    cfg = yaml.safe_load(path.read_text("utf-8"))
    cfg["evaluation"].update(bootstrap=10, true_risk_paths=3, shap_sample=300)
    cfg["candidates"]["discrete_xgboost"]["n_estimators"] = 30
    path.write_text(yaml.safe_dump(cfg, sort_keys=False), "utf-8")
    cwd = Path.cwd()
    try:
        import os

        os.chdir(root)
        assert main(["cohort", "generate", "--people", "20000"]) == 0
    finally:
        os.chdir(cwd)
    manifest = root / "data/simulated/main/manifest.json"
    record = json.loads(manifest.read_text("utf-8"))
    record["sample"] = False  # test-only: lets the pipeline run on a small synthetic cohort
    manifest.write_text(json.dumps(record), "utf-8")
    return root


def _data(root: Path) -> tuple[ds.SurvivalData, np.ndarray]:
    settings = load_settings(root, environ={})
    config = load_cohort_model_config(settings)
    data = ds.survival_data(config, read_cohort(settings))
    return data, ds.assign_splits(config, data)


def test_splits_are_disjoint_complete_and_stratified(project: Path) -> None:
    data, split = _data(project)
    assert set(split) == set(SPLITS) and len(split) == len(data)
    assert len(np.unique(data.person_id)) == len(data)  # one row, so one split, per person
    shares = pd.Series(split).value_counts(normalize=True)
    assert shares["train"] == pytest.approx(0.70, abs=0.01)
    events = pd.Series(split[data.cause == ds.CVD]).value_counts(normalize=True)
    assert events["test"] == pytest.approx(0.10, abs=0.02)


def test_features_use_the_baseline_visit_only(project: Path) -> None:
    settings = load_settings(project, environ={})
    config = load_cohort_model_config(settings)
    stored = read_cohort(settings)
    later = stored.visits.visit_year > 0
    poisoned = stored.visits.copy()
    poisoned.loc[later, "sbp"] = 999.0
    altered = type(stored)(stored.manifest, poisoned, stored.outcomes)
    a = ds.survival_data(config, stored).x
    b = ds.survival_data(config, altered).x
    pd.testing.assert_frame_equal(a, b)


def test_person_period_rows_and_labels() -> None:
    x = pd.DataFrame({"age": [50.0, 60.0, 40.0, 45.0]})
    data = ds.SurvivalData(
        np.arange(4),
        x,
        np.array([2.4, 10.0, 3.0, 0.2]),
        np.array([ds.CVD, ds.CENSORED, ds.CENSORED, ds.DEATH], dtype=np.int8),
        x,
    )
    rows, label = ds.person_period(data, 10)
    assert (
        len(rows) == 3 + 10 + 3 + 1
    )  # event in year 2; full follow-up; dropout at 3; death in year 0
    assert list(label[:3]) == [0, 0, ds.CVD] and label[3:13].sum() == 0
    assert list(label[13:16]) == [0, 0, 0] and label[16] == ds.DEATH
    assert list(rows.year[:3]) == [0.0, 1.0, 2.0]


def test_aalen_johansen_and_weights() -> None:
    time = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
    cause = np.array([1, 0, 1, 2, 0])
    cif = m.aalen_johansen(time, cause, np.array([0.5, 1.0, 3.0, 10.0]))
    assert cif[0] == 0 and cif[1] == pytest.approx(0.2)
    assert cif[2] == pytest.approx(0.2 + 0.8 / 3)  # at t=3: 3 at risk, survival 0.8 before
    assert np.all(np.diff(cif) >= 0)
    g = m.censoring_survival(time, cause, 10.0)
    w = m.ipcw_weights(time, cause, 10.0, g)
    assert w[1] == 0  # dropped out before 10 years: status unknown
    assert w[4] > 0  # followed to the horizon event-free: a known control


def test_discrimination_metrics_reward_correct_ranking() -> None:
    rng = np.random.default_rng(0)
    risk = rng.random(2000)
    time = np.where(rng.random(2000) < risk * 0.5, rng.uniform(0, 10, 2000), 10.0)
    cause = np.where(time < 10, 1, 0)
    g = m.censoring_survival(time, cause, 10.0)
    assert m.c_index(risk, time, cause, 10.0) > 0.6
    assert m.auc_at(risk, time, cause, 10.0, g) > 0.6
    assert m.c_index(-risk, time, cause, 10.0) < 0.4
    assert m.auc_at(np.full(2000, 0.3), time, cause, 10.0, g) == pytest.approx(0.5)


def test_fast_c_index_equals_the_pairwise_definition() -> None:
    rng = np.random.default_rng(1)
    n = 3000
    time = np.round(rng.uniform(0, 10, n), 1)  # coarse times, so ties in time occur
    cause = rng.choice([0, 1, 2], n, p=[0.6, 0.25, 0.15])
    risk = np.round(rng.random(n), 2)  # coarse risks, so ties in risk occur
    for block in (7, 64, 512):
        assert m.c_index(risk, time, cause, 10.0, block=block) == pytest.approx(
            m.c_index_bruteforce(risk, time, cause, 10.0), abs=1e-12
        )


@pytest.mark.parametrize("name", sorted(MODELS))
def test_every_candidate_predicts_a_valid_curve(project: Path, name: str) -> None:
    data, split = _data(project)
    candidates = load_cohort_model_config(load_settings(project, environ={})).candidates
    params = dict(candidates.items())[name]
    model = make(name, 10, params).fit(data.subset(split == "train"))
    cif = model.predict_cif(data.subset(split == "test").x)
    assert cif.shape == ((split == "test").sum(), 10)
    assert np.all((cif >= 0) & (cif <= 1)) and np.all(np.diff(cif, axis=1) >= -1e-12)


def test_train_then_evaluate_once(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(project)
    assert main(["cohort", "train"]) == 0
    record = json.loads((project / "reports/cohort/model_comparison.json").read_text("utf-8"))
    assert record["selected"] in MODELS and "test" not in record["validation"]
    assert main(["cohort", "evaluate"]) == 0
    report = json.loads((project / "reports/cohort/evaluation.json").read_text("utf-8"))
    assert report["who_comparison"]["rows"] > 0
    assert 0 <= report["selected_model"]["mae_vs_true_risk"]["estimate"] < 0.2
    assert {"sex", "residence", "age_band", "source"} <= {s["by"] for s in report["subgroups"]}
    for name in ("evaluation.md", "model_card.md"):
        text = (project / "reports/cohort" / name).read_text("utf-8")
        assert "Simulated cohort" in text
    with pytest.raises(ReevaluationRefused):
        from heartguard.cohort.evaluate import evaluate

        evaluate(load_settings(project, environ={}))


def test_landmark_data_starts_at_the_visit_and_keeps_each_persons_split(project: Path) -> None:
    from heartguard.cohort.evaluate import _prepare

    settings = load_settings(project, environ={})
    _, stored, base, split0, h0 = _prepare(settings, 0)
    _, _, later, split5, h5 = _prepare(settings, 5)
    assert (h0, h5) == (10, 5)
    visit5 = stored.visits[stored.visits.visit_year == 5].set_index("person_id")
    assert set(later.person_id) == set(visit5.index)  # everyone still followed at year 5
    assert np.allclose(later.x["sbp"], visit5.loc[later.person_id, "sbp"])  # year-5 values
    assert later.time.max() <= 5 and later.time.min() >= 0
    by_person = dict(zip(base.person_id, split0, strict=True))
    assert all(by_person[p] == s for p, s in zip(later.person_id, split5, strict=True))


def test_landmark_pipeline_and_model_card(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(project)
    assert main(["cohort", "train", "--landmark", "1"]) == 0
    assert main(["cohort", "evaluate", "--landmark", "1"]) == 0
    report = json.loads((project / "reports/cohort/evaluation_L1.json").read_text("utf-8"))
    assert report["landmark"] == 1 and report["window_years"] == 9
    assert report["who_comparison"] is None  # WHO predicts exactly 10 years
    md = (project / "reports/cohort/evaluation_L1.md").read_text("utf-8")
    assert "year-1 visit — 9-year risk" in md and "AUC at 9 years" in md
    card = (project / "reports/cohort/model_card.md").read_text("utf-8")
    if (project / "reports/cohort/evaluation.json").exists():
        assert "Year 1 visit | next 9 years" in card
    assert main(["cohort", "train", "--landmark", "10"]) == 1  # end of follow-up: refused
