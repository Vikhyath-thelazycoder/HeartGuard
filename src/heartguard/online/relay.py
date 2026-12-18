"""Caregiver alert relay (T-18.7, docs/28 §7, §9.2).

Supabase calls ``POST /api/iot/alerts/relay`` with a signed alert id after the patient's phone
stores an alert. The relay claims the alert, drops duplicates and floods, and pushes it by FCM to
every linked, accepted caregiver. The push and the delivery log never carry vital values: only
the patient's name, which sign fired, when, where, and how the countdown ended.

Storage and push are protocols so the logic is tested without the network.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

SIGNS = {
    "fall": "Fall and no movement",
    "low_spo2": "Very low oxygen",
    "high_hr_rest": "Very high heart rate at rest",
    "low_hr": "Very low heart rate",
    "no_pulse": "No pulse detected",
    "bp_crisis": "Very high blood pressure",
    "bp_low": "Very low blood pressure",
}
SIGNATURE_WINDOW_S = 300
SAME_SIGN_WINDOW = timedelta(minutes=10)
PATIENT_WINDOW = timedelta(minutes=10)
PATIENT_MAX_IN_WINDOW = 3
# The only keys a push may carry (tests check nothing else slips in).
PUSH_KEYS = frozenset(
    {
        "kind",
        "alert_id",
        "patient_id",
        "patient_name",
        "sign",
        "sign_label",
        "sent_at",
        "countdown_result",
        "test",
        "lat",
        "lon",
        "accuracy_m",
        "maps_url",
    }
)


@dataclass(frozen=True)
class Alert:
    id: str
    patient_id: str
    sign: str
    sent_at: datetime
    countdown_result: str
    lat: float | None = None
    lon: float | None = None
    accuracy_m: float | None = None
    is_test: bool = False  # demo mode: pushed marked TEST, and never holds back a real alert


@dataclass(frozen=True)
class Caregiver:
    id: str
    tokens: tuple[str, ...]


@dataclass(frozen=True)
class SendResult:
    ok: bool
    error: str | None = None  # short FCM error code, never message text
    token_gone: bool = False  # FCM says the token is no longer valid


@dataclass
class RelayResult:
    status: str  # sent | suppressed | no_contacts | failed | retry | duplicate
    delivered: int = 0
    failed: int = 0
    reasons: list[str] = field(default_factory=list)


class AlertStore(Protocol):
    def claim(self, alert_id: str) -> Alert | None:
        """Move a pending alert to 'sending' and return it; None if it is not pending."""

    def recent_sent(self, alert: Alert, since: datetime) -> list[tuple[str, datetime]]:
        """(sign, sent_at) of the patient's other alerts since [since] with the same is_test flag
        that were relayed, or are being relayed and came first (earlier sent_at, then id)."""

    def patient_name(self, patient_id: str) -> str: ...

    def caregivers(self, patient_id: str) -> list[Caregiver]: ...

    def finish(self, alert_id: str, status: str) -> None: ...

    def log_delivery(
        self, alert_id: str, caregiver_id: str, status: str, error: str | None
    ) -> None: ...

    def drop_token(self, caregiver_id: str, token: str) -> None: ...


class PushSender(Protocol):
    def send(self, token: str, data: dict[str, str]) -> SendResult: ...


def sign(secret: str, timestamp: str, alert_id: str) -> str:
    """The value Supabase puts in X-HeartGuard-Signature (see the relay migration)."""
    mac = hmac.new(secret.encode(), f"{timestamp}.{alert_id}".encode(), hashlib.sha256)
    return "sha256=" + mac.hexdigest()


def verify(
    secret: str, timestamp: str | None, alert_id: str, signature: str | None, now: float
) -> bool:
    """Signed by the shared secret, and recent enough that a captured call cannot be replayed."""
    if not secret or not timestamp or not signature or not timestamp.isdigit():
        return False
    if abs(now - int(timestamp)) > SIGNATURE_WINDOW_S:
        return False
    return hmac.compare_digest(sign(secret, timestamp, alert_id), signature)


def push_data(alert: Alert, patient_name: str) -> dict[str, str]:
    """FCM data payload: strings only (FCM requires it), no vital values."""
    data = {
        "kind": "alert",
        "alert_id": alert.id,
        "patient_id": alert.patient_id,
        "patient_name": patient_name or "Your contact",
        "sign": alert.sign,
        "sign_label": SIGNS.get(alert.sign, "Danger sign"),
        "sent_at": alert.sent_at.isoformat(),
        "countdown_result": alert.countdown_result,
        "test": "1" if alert.is_test else "0",
    }
    if alert.lat is not None and alert.lon is not None:
        data["lat"] = f"{alert.lat:.5f}"
        data["lon"] = f"{alert.lon:.5f}"
        data["maps_url"] = f"https://maps.google.com/?q={alert.lat:.5f},{alert.lon:.5f}"
        if alert.accuracy_m is not None:
            data["accuracy_m"] = str(round(alert.accuracy_m))
    return data


def suppression_reason(alert: Alert, recent: Sequence[tuple[str, datetime]]) -> str | None:
    """Duplicates (same sign within 10 min) and floods (3 relayed in 10 min) are not pushed."""
    same = [t for s, t in recent if s == alert.sign and alert.sent_at - t < SAME_SIGN_WINDOW]
    if same:
        return "same sign sent in the last 10 min"
    window = [t for _s, t in recent if alert.sent_at - t < PATIENT_WINDOW]
    if len(window) >= PATIENT_MAX_IN_WINDOW:
        return "patient rate limit"
    return None


def relay(alert_id: str, store: AlertStore, sender: PushSender) -> RelayResult:
    alert = store.claim(alert_id)
    if alert is None:
        return RelayResult("duplicate")
    recent = store.recent_sent(alert, alert.sent_at - PATIENT_WINDOW)
    reason = suppression_reason(alert, recent)
    if reason is not None:
        store.finish(alert.id, "suppressed")
        return RelayResult("suppressed", reasons=[reason])

    caregivers = store.caregivers(alert.patient_id)
    if not caregivers:
        store.finish(alert.id, "no_contacts")
        return RelayResult("no_contacts")

    data = push_data(alert, store.patient_name(alert.patient_id))
    result = RelayResult("sent")
    transient = False
    for cg in caregivers:
        if not cg.tokens:
            store.log_delivery(alert.id, cg.id, "no_token", None)
            result.failed += 1
            continue
        reached = False
        last_error: str | None = None
        for token in cg.tokens:
            r = sender.send(token, data)
            if r.ok:
                reached = True
            else:
                last_error = r.error
                if r.token_gone:
                    store.drop_token(cg.id, token)
                else:
                    transient = True
        if reached:
            store.log_delivery(alert.id, cg.id, "sent", None)
            result.delivered += 1
        else:
            store.log_delivery(alert.id, cg.id, "failed", (last_error or "unknown")[:64])
            result.failed += 1
    if result.delivered:
        result.status = "sent"
    elif transient:
        result.status = "retry"  # FCM or the network failed: the minute job calls again
    else:
        result.status = "failed"  # nobody has a working token
    store.finish(alert.id, "pending" if result.status == "retry" else result.status)
    return result
