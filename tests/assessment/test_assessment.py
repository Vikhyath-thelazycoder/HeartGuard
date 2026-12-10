"""Gates F (contract, reliability), G (explanations), H (ML What-If), A1 (API). SYNTHETIC."""

from __future__ import annotations

import logging
import re
from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from heartguard.config import Settings
from heartguard.config.datasets import FeatureSchema
from heartguard.contracts.assessment import MlScenarioRequest
from heartguard.errors import DataValidationError, ScenarioValidationError
from heartguard.explainability import shap_explainer
from heartguard.features.preprocessing import model_inputs
from heartguard.models import calibration, candidates, registry
from heartguard.reliability import checks
from heartguard.services.assessment_service import AssessmentService
from heartguard.services.risk_service import RiskRequest
from heartguard.simulation import ml_whatif
from tests.data.conftest import synthetic_model_frame

from .conftest import BASE

pytestmark = pytest.mark.unit
CONFIDENCE = re.compile(r"confidence\s*%|%\s*reliable|confidence score", re.I)


def req(**changes: Any) -> RiskRequest:
    return RiskRequest.model_validate({**BASE, **changes})


# --- Gate F: contract and reliability --------------------------------------------------------


def test_contract_maps_the_form_to_the_eleven_features(schema: FeatureSchema) -> None:
    row = checks.model_row(req())
    assert list(row.columns) == [f.name for f in schema.model_features]
    assert row.loc[0, "smokes_tobacco"] == 1.0
    assert row.loc[0, "bmi"] == pytest.approx(72 / 1.68**2)
    unanswered = checks.model_row(
        req(
            dbp=None,
            glucose_mg_dl=None,
            alcohol=None,
            hypertension="unknown",
            smoking="former",
            diabetes="unknown",
        )
    )
    assert (
        unanswered.loc[
            0,
            [
                "diastolic_bp_mean",
                "random_glucose",
                "drinks_alcohol",
                "has_hypertension",
                "has_diabetes",
            ],
        ]
        .isna()
        .all()
    )
    assert unanswered.loc[0, "smokes_tobacco"] == 0.0  # former smokers are not current smokers


def test_contract_rejects_invalid_input_before_the_model() -> None:
    with pytest.raises(ValueError, match="diastolic"):
        req(dbp=150, sbp=140)
    with pytest.raises(DataValidationError, match="BMI"):
        checks.model_row(req(height_cm=100, weight_kg=250))


def test_reliability_withholds_outside_support_and_warns_on_sparse(
    service: AssessmentService,
) -> None:
    older = service.assess(req(age=60))  # the survey stops at 54
    assert older.state == "withheld" and older.probability is None
    assert "outside the range in the survey data" in older.reliability.reasons[0]
    older_woman = service.assess(req(sex="female", age=52))  # women were interviewed to 49
    assert older_woman.state == "withheld" and older_woman.probability is None
    assert "ages of women in the survey data" in older_woman.reliability.reasons[0]
    assert service.assess(req(sex="male", age=52)).state == "ok"
    ok = service.assess(req())
    assert ok.state == "ok" and 0 <= (ok.probability or 0) <= 1
    profile = service._profile
    q995 = profile["features"]["random_glucose"]["quantiles"]["0.995"]
    rare = service.assess(req(glucose_mg_dl=min(499, q995 + 5)))
    assert rare.state == "ok" and rare.reliability.support == "sparse_support"


def test_plausibility_warns_but_never_blocks(service: AssessmentService) -> None:
    result = service.assess(req(height_cm=226, weight_kg=245))  # extreme but valid (BMI 48)
    assert result.reliability.plausibility
    assert result.state in ("ok", "withheld")
    assert not any("abnormal" in w.lower() for w in result.reliability.plausibility)


def test_missing_model_disables_assessment(
    settings: Settings, schema: FeatureSchema, tmp_path: Any
) -> None:
    other = settings.model_copy(update={"project_root": tmp_path})
    assert AssessmentService(other, schema).version() is None


def test_no_confidence_wording_anywhere_in_a_response(service: AssessmentService) -> None:
    text = service.assess(req()).model_dump_json()
    assert not CONFIDENCE.search(text)
    assert "not a diagnosis" in text and "not your future risk" in text


def test_calibration_context_comes_from_the_final_evaluation(service: AssessmentService) -> None:
    result = service.assess(req())
    assert result.calibration.evaluated and result.calibration.bin_rows


# --- Gate G: explanations ------------------------------------------------------------------


@pytest.mark.parametrize("algorithm", ["logistic_regression", "random_forest", "xgboost"])
def test_explain_adds_up_for_every_model_type(
    algorithm: str, schema: FeatureSchema, settings: Settings
) -> None:
    from heartguard.config.model_config import load_model_config

    config = load_model_config(settings)
    frame = synthetic_model_frame(schema, rows=3000, seed=4)
    x, y = model_inputs(frame, schema), frame["heart_disease_current"].astype(int)
    grid: dict[str, dict[str, Any]] = {
        "logistic_regression": {"C": 1.0},
        "random_forest": {"max_depth": 6, "min_samples_leaf": 50},
        "xgboost": {"max_depth": 3, "n_estimators": 60, "learning_rate": 0.1},
    }
    params = grid[algorithm]
    spec = config.candidates[algorithm]  # type: ignore[index]
    pipeline, _ = candidates.fit_candidate(algorithm, spec, params, schema, x, y, 0)
    model = calibration.CalibratedModel(
        pipeline,
        calibration.Calibrator("none"),
        tuple(f.name for f in schema.model_features),
        {"algorithm": algorithm},
    )
    explainer = shap_explainer.make_explainer(
        model, shap_explainer.preprocess(model, frame.head(300))
    )
    local = shap_explainer.local_explanation(model, schema, explainer, frame.iloc[[7]])
    total = local["base_value"] + sum(c["value"] for c in local["contributions"]) + local["rest"]
    assert total == pytest.approx(local["score"], abs=1e-4)  # additivity
    assert len(local["contributions"]) == 5
    assert {c["feature"] for c in local["contributions"]} <= {f.name for f in schema.model_features}


def test_explain_one_hot_columns_are_summed_per_question(schema: FeatureSchema) -> None:
    names = [
        "age_years",
        "missingindicator_bmi",
        "bmi",
        "sex_female",
        "sex_male",
        "has_diabetes_not_reported",
    ]
    assert shap_explainer.original_features(names, schema) == [
        "age_years",
        "bmi",
        "bmi",
        "sex",
        "sex",
        "has_diabetes",
    ]
    values = np.array([[0.1, 0.2, 0.3, 0.4, -0.1, 0.05]])
    order = ["age_years", "bmi", "sex", "has_diabetes"]
    agg = shap_explainer.aggregate(values, shap_explainer.original_features(names, schema), order)
    assert agg.tolist() == [[0.1, pytest.approx(0.5), pytest.approx(0.3), 0.05]]


def test_explain_response_has_notes_and_top_five(service: AssessmentService) -> None:
    result = service.assess(req())
    assert result.explanation is not None and result.explanation.available
    assert len(result.explanation.contributions) == 5
    assert "not as percentage points" in result.explanation.scale_note
    assert "do not show that any answer causes" in result.explanation.note
    for c in result.explanation.contributions:
        assert c.direction in ("raised", "lowered") and "the model's score" in c.text


def test_explain_failure_keeps_the_prediction(
    service: AssessmentService, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any, **__: Any) -> Any:
        raise RuntimeError("synthetic")

    monkeypatch.setattr(shap_explainer, "local_explanation", broken)
    result = service.assess(req())
    assert result.probability is not None
    assert result.explanation is not None and not result.explanation.available


def test_explain_global_report_exists(settings: Settings) -> None:
    import json

    from heartguard.models import build

    data = json.loads((build.final_dir(settings) / build.SHAP_FILE).read_text())
    assert len(data["features"]) == 11 and "not causes" in data["note"]
    assert data["features"] == sorted(data["features"], key=lambda f: -f["mean_abs_shap"])


# --- Gate H: ML What-If ----------------------------------------------------------------------


def test_scenario_allowed_change_and_base_untouched(service: AssessmentService) -> None:
    base = req()
    before = base.model_dump()
    result = service.scenario(
        MlScenarioRequest(base=base, mode="intervention", changes={"smoking": "former"})
    )
    assert base.model_dump() == before
    assert result.state == "ok" and result.model_version == service.version()
    assert result.modified_probability is not None and result.base_probability is not None
    expected = 100 * (result.modified_probability - result.base_probability)
    assert result.delta_pp == pytest.approx(expected, abs=0.01)
    assert len(result.disclaimers) == 5 and "not a causal simulator" in result.disclaimers[1]
    assert result.changed[0].old == "current" and result.changed[0].new == "former"


@pytest.mark.parametrize(
    "mode,changes",
    [
        ("intervention", {"smoking": "never"}),  # not achievable for a current smoker
        ("intervention", {"age": 30}),  # not a modifiable answer
        ("intervention", {"weight_kg": 40}),  # more than 25 % of 72 kg
        ("intervention", {"alcohol": True}),  # wrong direction
        ("sensitivity", {"smoking": "former"}),  # belongs to intervention mode
    ],
)
def test_scenario_rejects_disallowed_features_and_directions(
    service: AssessmentService, mode: str, changes: dict[str, Any]
) -> None:
    with pytest.raises(ScenarioValidationError):
        service.scenario(MlScenarioRequest(base=req(), mode=mode, changes=changes))  # type: ignore[arg-type]


def test_scenario_outside_support_is_not_compared(service: AssessmentService) -> None:
    result = service.scenario(
        MlScenarioRequest(base=req(), mode="sensitivity", changes={"age": 70})
    )
    assert result.state == "not_compared" and result.modified_probability is None


def test_scenario_percentage_point_wording_and_relative_change() -> None:
    delta, relative, text = ml_whatif.summarise(0.08, 0.12)
    assert delta == pytest.approx(4.0) and relative == pytest.approx(0.5)
    assert text == "+4.0 percentage points (8.0 % → 12.0 %)."
    _, relative_small, _ = ml_whatif.summarise(0.005, 0.009)
    assert relative_small is None  # hidden when the base is below 1 %
    assert ml_whatif.summarise(0.10, 0.103)[2].startswith("Little or no change")


# --- A1: API ---------------------------------------------------------------------------------


def test_api_assess_and_scenario(client: TestClient) -> None:
    health = client.get("/api/health").json()
    assert health["ml_model"] == "p7-model"
    body = client.post("/api/assess", json=BASE).json()
    assert body["state"] == "ok" and body["model_version"] == "p7-model"
    scenario = client.post(
        "/api/assess/scenario",
        json={"base": BASE, "mode": "intervention", "changes": {"alcohol": False}},
    )
    assert scenario.status_code == 200
    bad = client.post(
        "/api/assess/scenario", json={"base": BASE, "mode": "intervention", "changes": {"age": 20}}
    )
    assert bad.status_code == 422 and bad.json()["error"] == "invalid_scenario"


def test_api_never_logs_or_echoes_values(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    odd = {**BASE, "sbp": 211, "glucose_mg_dl": 433}
    response = client.post("/api/assess", json=odd)
    assert response.status_code == 200
    assert "433" not in caplog.text and "211" not in caplog.text
    invalid = client.post("/api/assess", json={**BASE, "glucose_mg_dl": 777}).json()
    assert "777" not in str(invalid)


def test_api_fails_closed_when_the_model_file_is_tampered(
    settings: Settings, client: TestClient, tmp_path: Any
) -> None:
    import shutil

    from heartguard.api.app import create_app

    root = tmp_path / "copy"
    shutil.copytree(settings.project_root, root, ignore=shutil.ignore_patterns("data"))
    copy = settings.model_copy(update={"project_root": root})
    model_file = registry.model_dir(copy, "p7-model") / registry.MODEL_FILE
    model_file.write_bytes(model_file.read_bytes() + b"x")
    response = TestClient(create_app(copy)).post("/api/assess", json=BASE)
    assert response.status_code == 503 and "probability" not in response.json()
    _ = pd  # keeps the shared import list stable
