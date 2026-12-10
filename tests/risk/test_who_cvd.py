"""WHO 2019 risk engine tests (docs/14 §5a, Gate R: AC-RK-01…05)."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import pytest

from heartguard.config import load_settings
from heartguard.errors import ConfigError, ScenarioValidationError
from heartguard.risk.who_cvd import (
    OUTCOMES,
    HeartAge,
    RiskComparison,
    RiskInput,
    RiskResult,
    WhoCvdConfig,
    WhoCvdEngine,
    cholesterol_mg_dl_to_mmol,
    load_who_cvd_config,
    risk_band,
)

pytestmark = pytest.mark.risk

REPO_ROOT = Path(__file__).resolve().parents[2]
CHARTS = json.loads((REPO_ROOT / "configs" / "who_cvd_south_asia_charts.json").read_text("utf-8"))
# SHA-256 of the canonical JSON of centring, baseline survival, coefficients and
# recalibration factors. Changing any of them changes users' risk numbers: update
# this value only together with a reviewed coefficient change (AC-RK-01).
COEFFICIENTS_SHA256 = "c6d0f961e6457f2cea4a5d869614a8e6af1bc0a188993dc63fb2f628cd981575"


@pytest.fixture(scope="module")
def config() -> WhoCvdConfig:
    return load_who_cvd_config(load_settings(REPO_ROOT, environ={}))


@pytest.fixture(scope="module")
def engine(config: WhoCvdConfig) -> WhoCvdEngine:
    return WhoCvdEngine(config)


def _lab(**overrides: Any) -> RiskInput:
    values: dict[str, Any] = {
        "age": 55,
        "sex": "male",
        "smoker": False,
        "sbp": 140,
        "diabetes": False,
        "total_cholesterol_mmol": 5.5,
    }
    return RiskInput(**{**values, **overrides})


def _nonlab(**overrides: Any) -> RiskInput:
    values: dict[str, Any] = {"age": 55, "sex": "female", "smoker": False, "sbp": 140, "bmi": 26}
    return RiskInput(**{**values, **overrides})


# --- AC-RK-01: coefficients ----------------------------------------------------


def test_coefficient_checksum(config: WhoCvdConfig) -> None:
    payload = config.model_dump(
        include={"centring", "baseline_survival_10y", "models", "recalibration"}
    )
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    assert digest == COEFFICIENTS_SHA256


# Second, independent transcription: hazard ratios printed in the main paper, Table 2
# (main effects per 5 years of age, per 20 mmHg SBP, per 1 mmol/L or 1 kg/m²; age
# interactions per 5 years of age). Each log HR in the config must round to these.
TABLE_2: dict[tuple[str, str, str], dict[str, tuple[float, float | None]]] = {
    ("laboratory", "mi", "male"): {
        "age": (1.43, None), "smoking": (1.76, 0.91), "sbp": (1.30, 0.98),
        "diabetes": (1.90, 0.94), "cholesterol": (1.26, 0.98)},
    ("laboratory", "mi", "female"): {
        "age": (1.67, None), "smoking": (2.87, 0.85), "sbp": (1.37, 0.99),
        "diabetes": (2.92, 0.89), "cholesterol": (1.23, 0.97)},
    ("laboratory", "stroke", "male"): {
        "age": (1.64, None), "smoking": (1.65, 0.93), "sbp": (1.56, 0.96),
        "diabetes": (1.87, 0.88), "cholesterol": (1.03, 1.01)},
    ("laboratory", "stroke", "female"): {
        "age": (1.70, None), "smoking": (2.11, 0.90), "sbp": (1.51, 0.95),
        "diabetes": (2.36, 0.90), "cholesterol": (1.03, 0.99)},
    ("non_laboratory", "mi", "male"): {
        "age": (1.44, None), "smoking": (1.81, 0.90), "sbp": (1.31, 0.98), "bmi": (1.18, 0.97)},
    ("non_laboratory", "mi", "female"): {
        "age": (1.69, None), "smoking": (2.98, 0.84), "sbp": (1.40, 0.98), "bmi": (1.14, 0.98)},
    ("non_laboratory", "stroke", "male"): {
        "age": (1.63, None), "smoking": (1.65, 0.93), "sbp": (1.58, 0.96), "bmi": (1.08, 0.99)},
    ("non_laboratory", "stroke", "female"): {
        "age": (1.69, None), "smoking": (2.10, 0.90), "sbp": (1.54, 0.95), "bmi": (1.02, 1.00)},
}  # fmt: skip
# Table 2 labels BMI HRs "per 1 kg/m²", but its values equal exp(5 × log HR) from appendix
# Table 1.6 for all four BMI terms (e.g. exp(0.0337219 × 5) = 1.18): the HRs are per 5 kg/m².
PER_UNIT = {"age": 5, "sbp": 20, "cholesterol": 1, "bmi": 5, "smoking": 1, "diabetes": 1}


@pytest.mark.parametrize("key", list(TABLE_2), ids=lambda k: "-".join(k))
def test_coefficients_match_main_paper_table_2(
    config: WhoCvdConfig, key: tuple[str, str, str]
) -> None:
    model, outcome, sex = key
    beta = config.models[model][outcome][sex]  # type: ignore[index]
    for factor, (main_hr, age_hr) in TABLE_2[key].items():
        assert round(math.exp(beta[factor] * PER_UNIT[factor]), 2) == pytest.approx(main_hr)
        if age_hr is not None:
            per_5_years = beta[f"{factor}_age"] * PER_UNIT[factor] * 5
            assert round(math.exp(per_5_years), 2) == pytest.approx(age_hr)


def test_baseline_survival_matches_table_2(config: WhoCvdConfig) -> None:
    assert config.baseline_survival_10y == {
        "mi": {"male": 0.954, "female": 0.989},
        "stroke": {"male": 0.985, "female": 0.989},
    }


def test_config_rejects_missing_term() -> None:
    import yaml

    data = yaml.safe_load((REPO_ROOT / "configs" / "who_cvd_coefficients.yaml").read_text())
    del data["models"]["laboratory"]["mi"]["male"]["sbp_age"]
    with pytest.raises(ValueError, match="terms must be"):
        WhoCvdConfig.model_validate(data)


def test_unknown_region_is_rejected(config: WhoCvdConfig) -> None:
    with pytest.raises(ConfigError, match="western_europe"):
        WhoCvdEngine(config, "western_europe")


# --- AC-RK-02: published South Asia charts ---------------------------------------


def _cell_input(config: WhoCvdConfig, model: str, cell: dict[str, Any]) -> RiskInput:
    rep = config.chart_representative_values
    values: dict[str, Any] = {
        "age": int(cell["age_band"][:2]) + rep.age_offset_from_band_start,
        "sex": cell["sex"],
        "smoker": cell["smoker"],
        "sbp": rep.sbp[cell["sbp_band"]],
    }
    if model == "laboratory":
        values["total_cholesterol_mmol"] = rep.total_cholesterol_mmol[cell["chol_band"]]
        values["diabetes"] = cell["diabetes"]
    else:
        values["bmi"] = rep.bmi[cell["bmi_band"]]
    return RiskInput(**values)


@pytest.mark.parametrize(("model", "count"), [("laboratory", 1400), ("non_laboratory", 700)])
def test_every_published_south_asia_chart_cell_is_reproduced(
    config: WhoCvdConfig, engine: WhoCvdEngine, model: str, count: int
) -> None:
    cells = CHARTS[model]
    assert len(cells) == count
    mismatches = []
    for cell in cells:
        result = engine.compute_risk(_cell_input(config, model, cell), model)  # type: ignore[arg-type]
        if result.risk_percent != cell["risk_percent"]:
            mismatches.append((cell, result.risk_percent))
        assert result.risk_band == risk_band(cell["risk_percent"])
    assert mismatches == []


def test_chart_reference_is_south_asia_from_the_paper() -> None:
    assert CHARTS["region"] == "south_asia"
    assert "Lancet Glob Health 2019" in CHARTS["source"]


# --- behaviour -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "low", "high"),
    [
        ("sbp", 120, 170),
        ("total_cholesterol_mmol", 4.0, 7.0),
        ("age", 45, 70),
        ("smoker", False, True),
        ("diabetes", False, True),
    ],
)
@pytest.mark.parametrize("sex", ["male", "female"])
def test_laboratory_risk_increases_with_each_factor(
    engine: WhoCvdEngine, field: str, low: Any, high: Any, sex: str
) -> None:
    lower = engine.compute_risk(_lab(sex=sex, **{field: low})).ten_year_risk
    higher = engine.compute_risk(_lab(sex=sex, **{field: high})).ten_year_risk
    assert lower is not None and higher is not None and higher > lower


@pytest.mark.parametrize(("field", "low", "high"), [("bmi", 21, 33), ("sbp", 120, 170)])
def test_non_laboratory_risk_increases(
    engine: WhoCvdEngine, field: str, low: float, high: float
) -> None:
    lower = engine.compute_risk(_nonlab(**{field: low})).ten_year_risk
    higher = engine.compute_risk(_nonlab(**{field: high})).ten_year_risk
    assert lower is not None and higher is not None and higher > lower


def test_cholesterol_unit_conversion() -> None:
    assert cholesterol_mg_dl_to_mmol(193.35) == pytest.approx(5.0)
    assert cholesterol_mg_dl_to_mmol(174) == pytest.approx(4.4996, abs=1e-4)


def test_model_selection(engine: WhoCvdEngine) -> None:
    assert engine.compute_risk(_lab()).model == "laboratory"
    result = engine.compute_risk(_nonlab())
    assert result.model == "non_laboratory"
    assert "bmi_model_used_cholesterol_unknown" in result.notes
    both = _lab(bmi=24)
    assert engine.compute_risk(both).model == "laboratory"
    assert engine.compute_risk(both, "non_laboratory").model == "non_laboratory"


@pytest.mark.parametrize("age", [39, 75, 18])
def test_no_risk_number_outside_age_range(engine: WhoCvdEngine, age: int) -> None:
    result = engine.compute_risk(_lab(age=age))
    assert not result.applicable
    assert result.ten_year_risk is None and result.risk_percent is None
    assert "age_outside_model_range" in result.notes


def test_no_risk_number_without_cholesterol_or_bmi(engine: WhoCvdEngine) -> None:
    result = engine.compute_risk(RiskInput(age=50, sex="male", smoker=False, sbp=130))
    assert not result.applicable and result.ten_year_risk is None
    forced = engine.compute_risk(_lab(), "non_laboratory")
    assert not forced.applicable and "missing_bmi" in forced.notes


def test_unusual_sbp_is_flagged_but_still_estimated(engine: WhoCvdEngine) -> None:
    result = engine.compute_risk(_lab(sbp=215))
    assert result.applicable and "sbp_unusual_please_recheck" in result.notes


@pytest.mark.parametrize(
    "bad", [{"sbp": 60}, {"sbp": 300}, {"total_cholesterol_mmol": 20}, {"age": 10}]
)
def test_impossible_values_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        _lab(**bad)


def test_risk_band_edges() -> None:
    assert [risk_band(v) for v in (4, 5, 9, 10, 19, 20, 29, 30, 55)] == [
        "<5%", "5% to <10%", "5% to <10%", "10% to <20%", "10% to <20%",
        "20% to <30%", "20% to <30%", "≥30%", "≥30%",
    ]  # fmt: skip


# --- AC-RK-04: contributions ---------------------------------------------------------


@pytest.mark.parametrize("inputs", [_lab(smoker=True, sbp=165, diabetes=True), _nonlab(bmi=31)])
def test_contributions_sum_to_linear_predictor_difference(
    engine: WhoCvdEngine, inputs: RiskInput
) -> None:
    result = engine.compute_risk(inputs)
    assert result.model is not None and result.contributions is not None
    values = engine._values(result.model, inputs)
    reference = engine._reference_values(result.model, inputs.age)
    for outcome in OUTCOMES:
        diff = engine.linear_predictor(
            result.model, outcome, inputs.sex, values
        ) - engine.linear_predictor(result.model, outcome, inputs.sex, reference)
        assert sum(result.contributions[outcome].values()) == pytest.approx(diff, abs=1e-12)


def test_reference_values_contribute_nothing(engine: WhoCvdEngine) -> None:
    result = engine.compute_risk(_lab(sbp=125, total_cholesterol_mmol=4.66))
    assert result.contributions is not None
    for outcome in OUTCOMES:
        assert all(v == pytest.approx(0) for v in result.contributions[outcome].values())


# --- AC-RK-03: heart age -----------------------------------------------------------------


@pytest.mark.parametrize(
    "inputs", [_lab(smoker=True, sbp=160), _lab(sex="female", diabetes=True), _nonlab(bmi=30)]
)
def test_heart_age_inverse_consistency(engine: WhoCvdEngine, inputs: RiskInput) -> None:
    heart = engine.heart_age(inputs)
    assert heart.bound == "exact" and heart.years is not None
    result = engine.compute_risk(inputs)
    assert result.model is not None
    reference_risk, _ = engine.combined_risk(
        result.model, inputs.sex, engine._reference_values(result.model, heart.years)
    )
    assert reference_risk == pytest.approx(result.ten_year_risk, rel=1e-4)
    assert heart.years > inputs.age  # worse than reference -> older heart


def test_reference_person_heart_age_equals_age(engine: WhoCvdEngine) -> None:
    heart = engine.heart_age(_lab(age=58, sbp=125, total_cholesterol_mmol=4.66))
    assert heart.years == pytest.approx(58, abs=0.01)
    assert heart.reference_status == "confirmed"


def test_heart_age_bounds(engine: WhoCvdEngine) -> None:
    very_high = _lab(age=72, smoker=True, diabetes=True, sbp=200, total_cholesterol_mmol=8)
    assert engine.heart_age(very_high).bound == "above"
    very_low = _lab(age=41, sbp=100, total_cholesterol_mmol=3.0)
    assert engine.heart_age(very_low).bound == "below"
    assert engine.heart_age(_lab(age=30)).bound == "not_applicable"


# --- AC-RK-05: What-If ----------------------------------------------------------------------


def test_what_if_reports_risk_and_heart_age_before_and_after(engine: WhoCvdEngine) -> None:
    base = _lab(smoker=True, sbp=160)
    comparison = engine.what_if(base, {"sbp": 130, "smoker": False})
    assert comparison.changed == ("sbp", "smoker")
    before, after = comparison.before.ten_year_risk, comparison.after.ten_year_risk
    assert before is not None and after is not None and after < before
    assert comparison.delta_percentage_points == pytest.approx((after - before) * 100)
    assert comparison.heart_age_after.years is not None
    assert comparison.heart_age_before.years is not None
    assert comparison.heart_age_after.years < comparison.heart_age_before.years
    assert base.sbp == 160 and base.smoker  # base input is untouched


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"age": 40}, "'age' cannot be changed"),
        ({"sex": "female"}, "'sex' cannot be changed"),
        ({"bmi": 22}, "not a changeable input of the laboratory model"),
        ({"weight": 60}, "not a changeable input"),
        ({"sbp": 40}, "Invalid What-If value for: sbp"),
    ],
)
def test_what_if_rejects_invalid_changes(
    engine: WhoCvdEngine, changes: dict[str, object], message: str
) -> None:
    with pytest.raises(ScenarioValidationError, match=message):
        engine.what_if(_lab(), changes)


def test_what_if_non_laboratory_bmi(engine: WhoCvdEngine) -> None:
    comparison = engine.what_if(_nonlab(bmi=32), {"bmi": 25})
    assert comparison.delta_percentage_points < 0


def test_no_life_expectancy_or_certainty_outputs() -> None:
    fields = {
        name for model in (RiskResult, HeartAge, RiskComparison) for name in model.model_fields
    }
    for forbidden in ("life", "expectancy", "years_gained", "will_have", "diagnosis"):
        assert not any(forbidden in name for name in fields)
