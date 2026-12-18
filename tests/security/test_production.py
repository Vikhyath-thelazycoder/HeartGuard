import pytest
from fastapi.testclient import TestClient

from heartguard.api.production import production


def test_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_ORIGINS", "*")
    with pytest.raises(ValueError):
        production()
    origin = "https://heartguard.example"
    monkeypatch.setenv("WEB_ORIGINS", origin)
    client = TestClient(production())
    assert client.get("/api/schema").status_code == 400
    client = TestClient(production(), base_url=origin)
    assert client.get("/api/health").json()["status"] == "ok"
    for site in [origin, "https://unrelated.example"]:
        result = client.options(
            "/api/iot/ecg", headers={"Origin": site, "Access-Control-Request-Method": "POST"}
        )
        assert (result.headers.get("access-control-allow-origin") == origin) == (site == origin)
    for _ in range(60):
        assert client.post("/api/iot/ecg", json={}).status_code == 422
    assert client.post("/api/iot/ecg", json={}).status_code == 429


def test_relay_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HEARTGUARD_SUPABASE_URL", "https://example.supabase.co")
    assert TestClient(production()).get("/api/health").status_code == 200
