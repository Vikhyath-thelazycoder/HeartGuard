"""Local API tests (T-7.6 subset, AC-SEC-02, AC-SEC-06, AC-AS-05, AC-HG-03/04)."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from heartguard.api.app import create_app
from heartguard.config import Settings, load_settings
from heartguard.services.risk_service import RiskRequest

pytestmark = pytest.mark.api

REPO = Path(__file__).resolve().parents[2]
RAVI = {
    "age": 57,
    "sex": "male",
    "smoking": "current",
    "sbp": 152,
    "cholesterol_mg_dl": 248,
    "diabetes": "no",
}


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    """Real configs, but no data, model or reports: the state before any training (hermetic)."""
    root = tmp_path_factory.mktemp("api")
    shutil.copytree(REPO / "configs", root / "configs")
    return load_settings(root, environ={})


@pytest.fixture(scope="module")
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_health(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["ml_model"] == "unavailable"


def test_risk_estimate(client: TestClient) -> None:
    response = client.post("/api/risk", json=RAVI)
    assert response.status_code == 200
    body = response.json()
    assert body["result"]["applicable"] is True
    assert 0 < body["result"]["risk_percent"] < 100
    assert body["heart_age"]["bound"] == "exact"
    assert [f["factor"] for f in body["factors"]][-1] == "age"
    assert "Call 112 now" in body["emergency"]
    assert body["medicine_disclaimer"] == "Only a doctor can decide whether you need any medicine."


def test_no_number_outside_age_range(client: TestClient) -> None:
    body = client.post("/api/risk", json={**RAVI, "age": 30}).json()
    assert body["result"]["risk_percent"] is None and body["result"]["ten_year_risk"] is None
    assert any("40 to 74" in m for m in body["messages"])


def test_invalid_input_reports_fields_without_values(client: TestClient) -> None:
    response = client.post("/api/risk", json={**RAVI, "sbp": 987654, "sex": "secret-value"})
    assert response.status_code == 422
    text = response.text
    assert "987654" not in text and "secret-value" not in text
    assert {f["field"] for f in response.json()["fields"]} == {"sbp", "sex"}


def test_unknown_fields_are_rejected(client: TestClient) -> None:
    assert client.post("/api/risk", json={**RAVI, "extra": 1}).status_code == 422


def test_scenario(client: TestClient) -> None:
    response = client.post(
        "/api/scenario", json={"base": RAVI, "changes": {"smoking": "former", "sbp": 130}}
    )
    body = response.json()
    assert response.status_code == 200
    assert body["comparison"]["delta_percentage_points"] < 0
    assert len(body["disclaimers"]) == 5


def test_scenario_rejects_unusable_change(client: TestClient) -> None:
    response = client.post("/api/scenario", json={"base": RAVI, "changes": {"weight_kg": 70}})
    assert response.status_code == 422
    assert "not a changeable input" in response.json()["message"]


def test_scenario_cannot_change_age(client: TestClient) -> None:
    assert (
        client.post("/api/scenario", json={"base": RAVI, "changes": {"age": 40}}).status_code == 422
    )


def test_body_size_limit(client: TestClient, settings: Settings) -> None:
    big = b'{"pad": "' + b"x" * (settings.app.api.max_body_bytes + 10) + b'"}'
    response = client.post("/api/risk", content=big, headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_cors_allows_only_configured_origins(client: TestClient) -> None:
    allowed = client.options(
        "/api/risk",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    denied = client.options(
        "/api/risk",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in denied.headers


def test_security_headers(client: TestClient) -> None:
    headers = client.get("/api/health").headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"


def test_cohort_reports_are_served_by_name_only(settings: Settings, client: TestClient) -> None:
    for name in ("cohort-validation", "cohort-model-comparison", "cohort-evaluation"):
        assert client.get(f"/api/reports/{name}").status_code == 404  # not produced yet
    assert client.get("/api/reports/cohort-landmarks").status_code == 404
    folder = settings.reports_dir / "cohort"
    folder.mkdir(parents=True, exist_ok=True)
    for landmark in (5, 1):
        (folder / f"evaluation_L{landmark}.json").write_text(
            json.dumps({"landmark": landmark, "window_years": 10 - landmark}), "utf-8"
        )
    (folder / "evaluation.json").write_text(json.dumps({"label": "Simulated cohort"}), "utf-8")
    landmarks = client.get("/api/reports/cohort-landmarks").json()["landmarks"]
    assert [r["landmark"] for r in landmarks] == [1, 5]
    assert client.get("/api/reports/cohort-evaluation").json()["label"] == "Simulated cohort"
    assert client.get("/api/reports/cohort-evaluation-l1").status_code == 404  # not a listed name
    assert client.get("/api/cohort/assess").status_code in (404, 405)  # OQ-15: no cohort assess


def test_reports_allow_list_and_not_available(client: TestClient) -> None:
    assert client.get("/api/reports/model-comparison").json() == {
        "state": "not_available",
        "report": "model-comparison",
    }
    assert client.get("/api/reports/..%2F..%2Fconfigs%2Fapp_config").status_code == 404
    risk = client.get("/api/reports/risk-engine").json()
    assert risk["laboratory"] == {"cells": 1400, "reproduced": 1400}
    assert risk["non_laboratory"] == {"cells": 700, "reproduced": 700}
    sources = client.get("/api/reports/data-sources").json()["sources"]
    assert [s["published_records"] for s in sources] == [724115, 101839, 2843917]


def test_ml_assess_fails_closed(client: TestClient) -> None:
    response = client.post("/api/assess", json=RAVI)
    assert response.status_code == 503
    assert response.json()["state"] == "model_unavailable"


def test_guidance_is_identical_for_low_and_high_estimates(client: TestClient) -> None:
    low = client.post(
        "/api/risk",
        json={**RAVI, "smoking": "never", "sbp": 115, "cholesterol_mg_dl": 160, "age": 42},
    ).json()
    high = client.post("/api/risk", json=RAVI).json()
    assert low["checkup"]["level"] == "lower" and high["checkup"]["level"] == "higher"
    for key in ("emergency", "estimate_disclaimer", "medicine_disclaimer"):
        assert low[key] == high[key]
    guidance = client.get("/api/guidance").json()
    assert guidance["emergency"]["number"] == "112"
    assert len(guidance["topics"]) >= 5


def test_demo_profiles_validate_and_run(client: TestClient, settings: Settings) -> None:
    names = []
    for profile in settings.app.demo_profiles:
        RiskRequest.model_validate(profile.values)
        assert client.post("/api/risk", json=profile.values).status_code == 200
        names.append(profile.name)
    assert names == ["Ravi", "Meena", "Arjun"]


def test_request_values_never_reach_logs(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client.post("/api/risk", json={**RAVI, "sbp": 187.25})
    client.post("/api/risk", json={**RAVI, "sbp": 999999})
    assert "187.25" not in caplog.text and "999999" not in caplog.text


@pytest.mark.parametrize(
    ("fixture", "method", "path", "body_key"),
    [
        ("risk_ravi.json", "post", "/api/risk", "request"),
        ("risk_arjun.json", "post", "/api/risk", "request"),
        ("risk_meena.json", "post", "/api/risk", "request"),
        ("scenario_ravi.json", "post", "/api/scenario", "request"),
    ],
)
def test_frontend_fixtures_match_current_api(
    client: TestClient, fixture: str, method: str, path: str, body_key: str
) -> None:
    """The frontend tests use these files; regenerate them if this fails."""
    data = json.loads((REPO / "frontend" / "tests" / "fixtures" / fixture).read_text("utf-8"))
    live = getattr(client, method)(path, json=data[body_key]).json()
    assert live == data["response"]


def test_frontend_form_fields_equal_request_contract() -> None:
    import re

    html = (REPO / "frontend" / "index.html").read_text(encoding="utf-8")
    form = html[html.index("data-check-form") : html.index("</form>")]
    names = set(re.findall(r'\sname="([a-z_]+)"', form))
    # D-052: the Home form asks only what the WHO estimate uses; NFHS-5-only answers stay API-only.
    nfhs5_only = {"dbp", "glucose_mg_dl", "alcohol", "hypertension"}
    assert names == set(RiskRequest.model_fields) - nfhs5_only


# --- P19 multi-year risk (T-19.5) -----------------------------------------------------------

SURVIVAL = {
    "age": 52,
    "sex": "male",
    "sbp": 138,
    "bmi": 27.3,
    "diabetes": False,
    "smoker": True,
    "pulse": 79,
}


def test_survival_risk_fails_closed_without_a_model(client: TestClient) -> None:
    response = client.post("/api/survival/risk", json=SURVIVAL)
    assert response.status_code == 503 and response.json()["state"] == "model_unavailable"
    assert client.get("/api/health").json()["survival_model"] == "unavailable"


def test_survival_risk_from_an_export(tmp_path: Path) -> None:
    """SYNTHETIC export (tests/fixtures/survival): numbers match the shared vectors."""
    shutil.copytree(REPO / "configs", tmp_path / "configs")
    settings = load_settings(tmp_path, environ={})
    data = json.loads((REPO / "tests/fixtures/survival/export_vectors.json").read_text())
    target = settings.artifact_dir / "survival_models" / "export_heart_office.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(data["model"]))
    client = TestClient(create_app(settings))
    case = data["cases"][1]
    body = client.post(
        "/api/survival/risk",
        json={**SURVIVAL, **{k: case["input"][k] for k in ("age", "sbp", "bmi", "pulse")}},
    ).json()
    assert [h["years"] for h in body["horizons"]] == [1, 1.5, 2, 3, 5, 7, 10]
    assert [h["risk"] for h in body["horizons"]] == pytest.approx(case["us"], abs=6e-5)
    assert [h["risk_india"] for h in body["horizons"]] == pytest.approx(case["india"], abs=6e-5)
    assert "dying from heart disease" in body["caveat"]
    assert client.post("/api/survival/risk", json={**SURVIVAL, "age": 25}).status_code == 422
    target.write_text(json.dumps({**data["model"], "sd": [0] * 7}))  # damaged: no number
    assert client.post("/api/survival/risk", json=SURVIVAL).status_code == 503
