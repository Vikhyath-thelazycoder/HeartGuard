"""T-19.3-T-19.5: train, evaluate once, NHANES III check, Indian recalibration, export.
SYNTHETIC people only (tests/survival/synthetic.py)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from heartguard.cli import main
from heartguard.cohort import metrics
from heartguard.cohort.dataset import CENSORED, CVD, DEATH
from heartguard.config import Settings
from heartguard.config.survival_config import load_survival_config
from heartguard.errors import ConfigError, ReevaluationRefused
from heartguard.survival import model
from tests.survival.synthetic import REPO, people, project

pytestmark = pytest.mark.unit
FIXTURE = REPO / "tests" / "fixtures" / "survival" / "export_vectors.json"


@pytest.fixture(scope="module")
def trained(tmp_path_factory: pytest.TempPathFactory) -> tuple[Settings, dict[str, object]]:
    settings = project(tmp_path_factory.mktemp("p19"), india=True)
    record = model.train(settings, "heart", "office")
    return settings, record


def test_outcomes_map_to_causes() -> None:
    settings_config = load_survival_config(project_settings())
    table = people(300, 5)
    heart, _ = model.survival_data(table, settings_config, "heart", "office")
    dead = (table.mortstat == 1) & (table.months <= 120)  # later deaths: censored at 10 years
    assert (heart.cause == CVD).sum() == (dead & (table.ucod_leading == "001")).sum()
    assert set(np.unique(heart.cause)) <= {CENSORED, CVD, DEATH}
    every, _ = model.survival_data(table, settings_config, "all_cause", "office")
    assert (every.cause == CVD).sum() == dead.sum() and not (every.cause == DEATH).any()
    stroke, _ = model.survival_data(table, settings_config, "heart_stroke", "office")
    assert set(stroke.baseline.cycle) <= set(range(1999, 2015))
    assert heart.time.max() <= 20 and (heart.time[heart.time == 20] >= 0).all()
    with pytest.raises(ConfigError):
        model.survival_data(table, settings_config, "heart_attack", "office")


def project_settings() -> Settings:
    from heartguard.config import load_settings

    return load_settings(REPO, environ={})


def test_incomplete_rows_dropped_and_counted() -> None:
    config = load_survival_config(project_settings())
    table = people(100, 6)
    table.loc[:9, "hdl_mmol"] = np.nan
    lab, dropped = model.survival_data(table, config, "heart", "laboratory")
    office, none = model.survival_data(table, config, "heart", "office")
    assert (len(lab), dropped, len(office), none) == (90, 10, 100, 0)


def test_splits_are_disjoint_seeded_and_sized() -> None:
    config = load_survival_config(project_settings())
    data, _ = model.survival_data(people(5000, 7), config, "heart", "office")
    a, b = model.assign_splits(config, data), model.assign_splits(config, data)
    assert (a == b).all()
    shares = {s: float((a == s).mean()) for s in ("train", "validation", "calibration", "test")}
    assert shares["test"] == pytest.approx(0.2, abs=0.01)
    assert shares["train"] == pytest.approx(0.6, abs=0.01)


def test_train_scores_every_horizon(trained: tuple[Settings, dict[str, object]]) -> None:
    _, record = trained
    assert record["selected"] in ("cox", "discrete_xgboost")
    for scores in record["validation"].values():  # type: ignore[attr-defined]
        assert [h["years"] for h in scores["horizons"]] == [1, 1.5, 2, 3, 5, 7, 10]
    cox = record["validation"]["cox"]  # type: ignore[index]
    assert cox["horizons"][-1]["c_index"] > 0.7  # synthetic risk is strongly age/SBP driven


def test_curves_rise_with_time_and_risk(trained: tuple[Settings, dict[str, object]]) -> None:
    settings, record = trained
    bundle, _ = model.load_model(settings, str(record["version"]))
    config = load_survival_config(settings)
    data, _ = model.survival_data(people(200, 8), config, "heart", "office")
    cif = model.at_horizons(model.predict(bundle, data.x), config)
    assert (np.diff(cif, axis=1) >= -1e-12).all()
    young = data.x.assign(age=35.0, sbp=110.0, smoker=0.0)
    old = data.x.assign(age=75.0, sbp=170.0, smoker=1.0)
    assert (model.predict(bundle, old)[:, -1] > model.predict(bundle, young)[:, -1]).all()


def test_test_split_and_nhanes3_read_once(trained: tuple[Settings, dict[str, object]]) -> None:
    settings, _ = trained
    report = model.evaluate(settings, "heart", "office")
    assert report["split"] == "test (read once)"
    assert [h["years"] for h in report["horizons"]] == [1, 1.5, 2, 3, 5, 7, 10]
    assert len(report["calibration"]) == 7 and report["caveat"] == model.CAVEAT
    with pytest.raises(ReevaluationRefused):
        model.evaluate(settings, "heart", "office")
    ext = model.external(settings, "heart", "office")
    assert ext["split"].startswith("external") and ext["people"] == 2000
    with pytest.raises(ReevaluationRefused):
        model.external(settings, "heart", "office")


def test_recalibration_needs_real_rates(tmp_path: Path) -> None:
    settings = project(tmp_path, n=1500)
    with pytest.raises(ConfigError, match="india"):
        model.recalibrate_india(settings)


def test_india_ratios_and_export_agree_with_the_model(
    trained: tuple[Settings, dict[str, object]],
) -> None:
    settings, record = trained
    if not (settings.reports_dir / "survival" / "evaluation_heart_office.json").exists():
        model.evaluate(settings, "heart", "office")
    india = model.recalibrate_india(settings, "heart", "office")
    assert set(india["ratios"]) == {"male", "female"}
    assert all(r > 0 for bands in india["ratios"].values() for r in bands.values())

    payload = model.export(settings, "heart", "office")
    assert payload["exported_model"] == "cox" and payload["features"] == [
        "age",
        "male",
        "sbp",
        "bmi",
        "diabetes",
        "smoker",
        "pulse",
    ]
    bundle, _ = model.load_model(settings, str(record["version"]))
    config = load_survival_config(settings)
    data, _ = model.survival_data(people(20, 9), config, "heart", "office")
    cox_cif = bundle["cox"].predict_cif(data.x)
    if payload["recalibration"] is not None:
        cox_cif = metrics.recalibrate(cox_cif, *payload["recalibration"])
    expected = model.at_horizons(cox_cif, config)
    for i in range(len(data)):
        values = data.x.iloc[i].to_dict()
        got = model.export_risk(payload, values)
        assert list(got["us"].values()) == pytest.approx(expected[i].tolist(), rel=1e-9, abs=1e-12)
        sex = "male" if values["male"] == 1 else "female"
        ratio = payload["india"]["ratios"][sex][str(model.age_band(np.array([values["age"]]))[0])]
        assert got["india"][10] == pytest.approx(1 - (1 - got["us"][10]) ** ratio)


def test_sparse_bands_borrow_the_nearest_ratio() -> None:
    def band(deaths: int, rate: float) -> dict[str, float]:
        return {"deaths": deaths, "person_years": 1e5, "rate_per_100k": rate}

    us = {
        "male": {b: band(50, 100.0) for b in ("30-39", "40-49", "50-59", "60-69", "70-79")},
        "female": {
            "30-39": band(0, 0.0),
            "40-49": band(3, 3.0),
            "50-59": band(12, 50.0),
            "60-69": band(40, 200.0),
            "70-79": band(90, 500.0),
        },
    }
    india = {s: dict.fromkeys(us["male"], 100.0) for s in ("male", "female")}
    ratios, borrowed = model.india_ratios(india, us)
    assert borrowed == {"male": {}, "female": {"30-39": "50-59", "40-49": "50-59"}}
    assert ratios["female"]["30-39"] == ratios["female"]["50-59"] == 2.0
    assert ratios["male"]["70-79"] == 1.0


def test_export_needs_the_test_evaluation(tmp_path: Path) -> None:
    from heartguard.errors import ArtifactError

    settings = project(tmp_path, n=1500)
    model.train(settings, "heart", "office")
    with pytest.raises(ArtifactError, match="evaluate"):
        model.export(settings, "heart", "office")


def test_cli_runs_the_whole_chain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = project(tmp_path, n=1500, india=True)
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "survival_model.json"
    for argv in (
        ["survival", "train", "--features", "office"],
        ["survival", "evaluate", "--features", "office"],
        ["survival", "external", "--features", "office"],
        ["survival", "recalibrate"],
        ["survival", "export", "--out", str(out)],
    ):
        assert main(argv) == 0, argv
    payload = json.loads(out.read_text())
    assert payload["india"] is not None and payload["horizons_years"][1] == 1.5
    assert (settings.artifact_dir / "survival_models" / "export_heart_office.json").is_file()


def test_shared_fixture_matches_python() -> None:
    """The Kotlin test replays the same vectors (SurvivalModelTest)."""
    data = json.loads(FIXTURE.read_text())
    for case in data["cases"]:
        got = model.export_risk(data["model"], case["input"])
        assert [got["us"][h] for h in data["model"]["horizons_years"]] == pytest.approx(
            case["us"], rel=1e-12
        )
        assert [got["india"][h] for h in data["model"]["horizons_years"]] == pytest.approx(
            case["india"], rel=1e-12
        )


def test_same_source_reference_gives_like_for_like_ratios(tmp_path: Path) -> None:
    settings = project(tmp_path, n=1500, india=True)
    path = tmp_path / "configs" / "survival.yaml"
    config = yaml.safe_load(path.read_text("utf-8"))
    config["india"]["us_reference_per_100k"] = {
        sex: {b: v / 2 for b, v in bands.items()}
        for sex, bands in config["india"]["rates_per_100k"].items()
    }
    path.write_text(yaml.safe_dump(config, sort_keys=False), "utf-8")
    report = model.recalibrate_india(settings)
    assert all(r == 2.0 for bands in report["ratios"].values() for r in bands.values())
    assert report["borrowed"] == {"male": {}, "female": {}}
    assert "same published source" in report["method"]
