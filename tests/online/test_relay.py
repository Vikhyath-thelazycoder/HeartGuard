"""Caregiver alert relay (T-18.7): signature, duplicates, rate limit, delivery log, no vitals."""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from heartguard.api.app import create_app
from heartguard.config import Settings, load_settings
from heartguard.online.relay import (
    PUSH_KEYS,
    Alert,
    Caregiver,
    SendResult,
    push_data,
    relay,
    sign,
    verify,
)
from heartguard.online.services import RelayConfig, _fcm_error

REPO = Path(__file__).resolve().parents[2]
T0 = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
AID = "aaaaaaaa-0000-0000-0000-000000000001"
VITAL_WORDS = ("hr", "bpm", "spo2", "heart_rate", "oxygen", "systolic", "diastolic", "motion")


def alert(
    aid: str = AID, sign_: str = "no_pulse", at: datetime = T0, located: bool = True
) -> Alert:
    return Alert(
        id=aid,
        patient_id="p1",
        sign=sign_,
        sent_at=at,
        countdown_result="no_answer",
        lat=12.971599 if located else None,
        lon=77.594566 if located else None,
        accuracy_m=14.6 if located else None,
    )


@dataclass
class FakeStore:
    alerts: dict[str, Alert] = field(default_factory=dict)
    status: dict[str, str] = field(default_factory=dict)
    sent_before: list[tuple[str, datetime]] = field(default_factory=list)
    carers: list[Caregiver] = field(default_factory=list)
    deliveries: list[tuple[str, str, str, str | None]] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)

    def add(self, a: Alert) -> None:
        self.alerts[a.id] = a
        self.status[a.id] = "pending"

    def claim(self, alert_id: str) -> Alert | None:
        if self.status.get(alert_id) != "pending":
            return None
        self.status[alert_id] = "sending"
        return self.alerts[alert_id]

    def recent_sent(self, alert: Alert, since: datetime) -> list[tuple[str, datetime]]:
        return [(s, t) for s, t in self.sent_before if t >= since]

    def patient_name(self, patient_id: str) -> str:
        return "Asha"

    def caregivers(self, patient_id: str) -> list[Caregiver]:
        return self.carers

    def finish(self, alert_id: str, status: str) -> None:
        self.status[alert_id] = status

    def log_delivery(
        self, alert_id: str, caregiver_id: str, status: str, error: str | None
    ) -> None:
        self.deliveries.append((alert_id, caregiver_id, status, error))

    def drop_token(self, caregiver_id: str, token: str) -> None:
        self.dropped.append(token)


@dataclass
class FakeSender:
    results: dict[str, SendResult] = field(default_factory=dict)
    sent: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def send(self, token: str, data: dict[str, str]) -> SendResult:
        self.sent.append((token, data))
        return self.results.get(token, SendResult(True))


def store_with(*carers: Caregiver) -> FakeStore:
    s = FakeStore(carers=list(carers))
    s.add(alert())
    return s


# Signature ---------------------------------------------------------------------------------------


def test_signature_round_trip_and_replay_window() -> None:
    ts = "1797328800"
    sig = sign("s3cret", ts, AID)
    assert verify("s3cret", ts, AID, sig, now=1797328800 + 10)
    assert not verify("other", ts, AID, sig, now=1797328800)
    assert not verify("s3cret", ts, "bbbbbbbb-0000-0000-0000-000000000002", sig, now=1797328800)
    assert not verify("s3cret", ts, AID, sig, now=1797328800 + 301), "old calls cannot be replayed"
    assert not verify("s3cret", None, AID, sig, now=1797328800)
    assert not verify("", ts, AID, sign("", ts, AID), now=1797328800), (
        "an empty secret never passes"
    )


def test_signature_matches_the_postgres_formula() -> None:
    # encode(hmac('<ts>.<id>', secret, 'sha256'), 'hex') in the relay migration.
    sql = (REPO / "supabase/migrations/20261215000002_t18_7_alert_relay.sql").read_text()
    assert "hmac(ts || '.' || alert::text, secret, 'sha256')" in sql
    assert "'sha256=' ||" in sql


# Relay -------------------------------------------------------------------------------------------


def test_alert_reaches_every_linked_caregiver_with_location() -> None:
    store = store_with(Caregiver("c1", ("t1",)), Caregiver("c2", ("t2", "t3")))
    sender = FakeSender()
    r = relay(AID, store, sender)
    assert (r.status, r.delivered, r.failed) == ("sent", 2, 0)
    assert store.status[AID] == "sent"
    data = sender.sent[0][1]
    assert data["patient_name"] == "Asha" and data["sign_label"] == "No pulse detected"
    assert data["maps_url"] == "https://maps.google.com/?q=12.97160,77.59457"
    assert data["accuracy_m"] == "15"
    assert [d[2] for d in store.deliveries] == ["sent", "sent"]


def test_second_call_for_the_same_alert_sends_nothing() -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    sender = FakeSender()
    relay(AID, store, sender)
    assert relay(AID, store, sender).status == "duplicate"
    assert len(sender.sent) == 1


def test_same_sign_within_ten_minutes_is_suppressed() -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    store.sent_before = [("no_pulse", T0 - timedelta(minutes=4))]
    sender = FakeSender()
    r = relay(AID, store, sender)
    assert r.status == "suppressed" and store.status[AID] == "suppressed"
    assert sender.sent == []


def test_different_sign_still_goes_but_three_in_ten_minutes_is_the_limit() -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    store.sent_before = [("fall", T0 - timedelta(minutes=3))]
    assert relay(AID, store, FakeSender()).status == "sent"

    store = store_with(Caregiver("c1", ("t1",)))
    store.sent_before = [
        ("fall", T0 - timedelta(minutes=8)),
        ("low_hr", T0 - timedelta(minutes=6)),
        ("low_spo2", T0 - timedelta(minutes=2)),
    ]
    r = relay(AID, store, FakeSender())
    assert r.status == "suppressed" and r.reasons == ["patient rate limit"]


def test_old_alerts_do_not_suppress() -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    store.sent_before = [("no_pulse", T0 - timedelta(minutes=11))]
    assert relay(AID, store, FakeSender()).status == "sent"


def test_test_alert_is_marked() -> None:
    a = Alert(AID, "p1", "fall", T0, "no_answer", is_test=True)
    assert push_data(a, "Asha")["test"] == "1"
    assert push_data(alert(), "Asha")["test"] == "0"


def test_no_linked_caregiver() -> None:
    store = store_with()
    assert relay(AID, store, FakeSender()).status == "no_contacts"
    assert store.status[AID] == "no_contacts"


def test_dead_token_is_dropped_and_a_working_one_still_counts() -> None:
    store = store_with(Caregiver("c1", ("old", "new")))
    sender = FakeSender({"old": SendResult(False, "UNREGISTERED", token_gone=True)})
    r = relay(AID, store, sender)
    assert r.delivered == 1 and store.dropped == ["old"]


def test_fcm_outage_puts_the_alert_back_for_retry() -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    r = relay(AID, store, FakeSender({"t1": SendResult(False, "UNAVAILABLE")}))
    assert r.status == "retry" and store.status[AID] == "pending"
    assert store.deliveries == [(AID, "c1", "failed", "UNAVAILABLE")]


def test_caregiver_without_a_token_is_logged() -> None:
    store = store_with(Caregiver("c1", ()))
    r = relay(AID, store, FakeSender())
    assert r.status == "failed" and store.deliveries == [(AID, "c1", "no_token", None)]


def test_push_and_delivery_log_carry_no_vital_values() -> None:
    data = push_data(alert(), "Asha")
    assert set(data) <= PUSH_KEYS
    assert all(isinstance(v, str) for v in data.values()), "FCM data values must be strings"
    for key in data:
        assert not any(w in key for w in VITAL_WORDS), key
    store = store_with(Caregiver("c1", ("t1",)))
    relay(AID, store, FakeSender())
    for row in store.deliveries:
        assert len(row) == 4  # alert id, caregiver id, status, error code: nothing else


def test_push_without_location_says_nothing_about_a_place() -> None:
    data = push_data(alert(located=False), "")
    assert "maps_url" not in data and data["patient_name"] == "Your contact"


# Config and FCM errors ---------------------------------------------------------------------------


def test_config_needs_all_four_variables() -> None:
    full = {
        "HEARTGUARD_SUPABASE_URL": "https://x.supabase.co/",
        "HEARTGUARD_SUPABASE_SERVICE_KEY": "k",
        "HEARTGUARD_RELAY_SECRET": "s",
        "HEARTGUARD_FCM_CREDENTIALS": json.dumps({"project_id": "p", "client_email": "e"}),
    }
    cfg = RelayConfig.from_env(full)
    assert cfg is not None and cfg.supabase_url == "https://x.supabase.co"
    for k in full:
        assert RelayConfig.from_env({**full, k: ""}) is None
    assert RelayConfig.from_env({**full, "HEARTGUARD_FCM_CREDENTIALS": "{not json"}) is None


def test_fcm_error_code_only() -> None:
    body = {
        "error": {
            "status": "NOT_FOUND",
            "message": "Requested entity was not found.",
            "details": [
                {
                    "@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError",
                    "errorCode": "UNREGISTERED",
                }
            ],
        }
    }
    assert _fcm_error(body) == "UNREGISTERED"
    assert _fcm_error({"error": {"status": "UNAVAILABLE"}}) == "UNAVAILABLE"
    assert _fcm_error(None) is None


# Endpoint ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    root = tmp_path_factory.mktemp("relay")
    shutil.copytree(REPO / "configs", root / "configs")
    return load_settings(root, environ={})


def signed(secret: str, aid: str = AID, ts: int | None = None) -> dict[str, str]:
    t = str(int(time.time()) if ts is None else ts)
    return {"X-HeartGuard-Timestamp": t, "X-HeartGuard-Signature": sign(secret, t, aid)}


def test_endpoint_relays_a_signed_call(settings: Settings) -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    client = TestClient(create_app(settings, relay_backend=("s3cret", store, FakeSender())))
    r = client.post("/api/iot/alerts/relay", json={"alert_id": AID}, headers=signed("s3cret"))
    assert r.status_code == 200 and r.json() == {"status": "sent", "delivered": 1, "failed": 0}


def test_endpoint_refuses_forged_and_stale_calls(settings: Settings) -> None:
    store = store_with(Caregiver("c1", ("t1",)))
    sender = FakeSender()
    client = TestClient(create_app(settings, relay_backend=("s3cret", store, sender)))
    url = "/api/iot/alerts/relay"
    assert client.post(url, json={"alert_id": AID}).status_code == 401
    assert client.post(url, json={"alert_id": AID}, headers=signed("guess")).status_code == 401
    stale = signed("s3cret", ts=int(time.time()) - 3600)
    assert client.post(url, json={"alert_id": AID}, headers=stale).status_code == 401
    assert client.post(url, json={"alert_id": "x"}, headers=signed("s3cret")).status_code == 422
    assert sender.sent == [] and store.status[AID] == "pending"


def test_endpoint_without_keys_answers_503(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    for k in (
        "HEARTGUARD_SUPABASE_URL",
        "HEARTGUARD_SUPABASE_SERVICE_KEY",
        "HEARTGUARD_RELAY_SECRET",
        "HEARTGUARD_FCM_CREDENTIALS",
    ):
        monkeypatch.delenv(k, raising=False)
    client = TestClient(create_app(settings))
    r = client.post("/api/iot/alerts/relay", json={"alert_id": AID}, headers=signed("s"))
    assert r.status_code == 503


def test_supabase_opaque_keys_are_not_bearer_tokens() -> None:
    from heartguard.online.services import SupabaseStore

    modern = SupabaseStore("https://example.supabase.co", "sb_secret_example")
    assert modern.headers["apikey"] == "sb_secret_example"
    assert "Authorization" not in modern.headers
    legacy = SupabaseStore("https://example.supabase.co", "legacy")
    assert legacy.headers["Authorization"] == "Bearer legacy"
