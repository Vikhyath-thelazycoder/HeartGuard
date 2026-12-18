"""Real Supabase and FCM back ends for the relay (T-18.7). Configured only from environment
variables on Render; nothing here is read from the repository (docs/28 §10, keys)."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from heartguard.online.relay import Alert, Caregiver, SendResult

TIMEOUT_S = 15
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - an endpoint, not a secret


@dataclass(frozen=True)
class RelayConfig:
    supabase_url: str
    service_key: str
    relay_secret: str
    fcm_credentials: dict[str, Any]

    @staticmethod
    def from_env(env: dict[str, str] | None = None) -> RelayConfig | None:
        """None when any of the four variables is missing (the endpoint then answers 503)."""
        e = os.environ if env is None else env
        url = e.get("HEARTGUARD_SUPABASE_URL", "").rstrip("/")
        key = e.get("HEARTGUARD_SUPABASE_SERVICE_KEY", "")
        secret = e.get("HEARTGUARD_RELAY_SECRET", "")
        creds = e.get("HEARTGUARD_FCM_CREDENTIALS", "")
        if not (url and key and secret and creds):
            return None
        try:
            info = json.loads(creds)
        except json.JSONDecodeError:
            return None
        if not isinstance(info, dict) or "project_id" not in info:
            return None
        return RelayConfig(url, key, secret, info)


def _request(
    method: str, url: str, headers: dict[str, str], body: Any = None, form: bool = False
) -> tuple[int, Any]:
    if not url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise ValueError("HTTPS only")  # plain HTTP only for a local Supabase in tests
    data: bytes | None = None
    if body is not None:
        data = (urllib.parse.urlencode(body) if form else json.dumps(body)).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers)  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        raw = err.read()
        try:
            return err.code, json.loads(raw) if raw else None
        except json.JSONDecodeError:
            return err.code, None


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value)


class SupabaseStore:
    """AlertStore over PostgREST with the service key (bypasses RLS; server only)."""

    def __init__(self, url: str, service_key: str) -> None:
        self.rest = f"{url}/rest/v1"
        self.headers = {
            "apikey": service_key,
            "Content-Type": "application/json",
        }

        if not service_key.startswith("sb_secret_"):
            self.headers["Authorization"] = f"Bearer {service_key}"

    def _call(self, method: str, path: str, body: Any = None, prefer: str | None = None) -> Any:
        headers = dict(self.headers)
        if prefer:
            headers["Prefer"] = prefer
        status, data = _request(method, f"{self.rest}/{path}", headers, body)
        if status >= 300:
            raise RuntimeError(f"supabase {method} {path.split('?')[0]} -> {status}")
        return data

    def claim(self, alert_id: str) -> Alert | None:
        q = urllib.parse.quote(alert_id)
        rows = self._call(
            "PATCH",
            f"alerts?id=eq.{q}&relay_status=eq.pending"
            "&select=id,patient_id,sign,sent_at,countdown_result,lat,lon,accuracy_m,is_test",
            {"relay_status": "sending", "relay_claimed_at": datetime.now(UTC).isoformat()},
            prefer="return=representation",
        )
        if not rows:
            return None
        r = rows[0]
        return Alert(
            id=r["id"],
            patient_id=r["patient_id"],
            sign=r["sign"],
            sent_at=_ts(r["sent_at"]),
            countdown_result=r["countdown_result"],
            lat=r.get("lat"),
            lon=r.get("lon"),
            accuracy_m=r.get("accuracy_m"),
            is_test=bool(r.get("is_test", False)),
        )

    def recent_sent(self, alert: Alert, since: datetime) -> list[tuple[str, datetime]]:
        q = urllib.parse.urlencode(
            {
                "select": "id,sign,sent_at,relay_status",
                "patient_id": f"eq.{alert.patient_id}",
                "relay_status": "in.(sending,sent)",
                "is_test": f"is.{str(alert.is_test).lower()}",
                "sent_at": f"gte.{since.isoformat()}",
                "id": f"neq.{alert.id}",
            }
        )
        out = []
        for r in self._call("GET", f"alerts?{q}"):
            t = _ts(r["sent_at"])
            if r["relay_status"] == "sent" or (t, r["id"]) < (alert.sent_at, alert.id):
                out.append((str(r["sign"]), t))
        return out

    def patient_name(self, patient_id: str) -> str:
        q = urllib.parse.urlencode({"select": "display_name", "id": f"eq.{patient_id}"})
        rows = self._call("GET", f"profiles?{q}")
        return str(rows[0]["display_name"]) if rows else ""

    def caregivers(self, patient_id: str) -> list[Caregiver]:
        q = urllib.parse.urlencode(
            {
                "select": "caregiver_id",
                "patient_id": f"eq.{patient_id}",
                "accepted": "is.true",
                "caregiver_id": "not.is.null",
            }
        )
        ids = sorted({r["caregiver_id"] for r in self._call("GET", f"contacts?{q}")})
        if not ids:
            return []
        q = urllib.parse.urlencode({"select": "user_id,token", "user_id": f"in.({','.join(ids)})"})
        tokens: dict[str, list[str]] = {i: [] for i in ids}
        for r in self._call("GET", f"push_tokens?{q}"):
            tokens[r["user_id"]].append(r["token"])
        return [Caregiver(i, tuple(tokens[i])) for i in ids]

    def finish(self, alert_id: str, status: str) -> None:
        q = urllib.parse.quote(alert_id)
        self._call("PATCH", f"alerts?id=eq.{q}", {"relay_status": status}, prefer="return=minimal")

    def log_delivery(
        self, alert_id: str, caregiver_id: str, status: str, error: str | None
    ) -> None:
        self._call(
            "POST",
            "alert_deliveries",
            {"alert_id": alert_id, "caregiver_id": caregiver_id, "status": status, "error": error},
            prefer="return=minimal",
        )

    def drop_token(self, caregiver_id: str, token: str) -> None:
        q = urllib.parse.urlencode({"user_id": f"eq.{caregiver_id}", "token": f"eq.{token}"})
        self._call("DELETE", f"push_tokens?{q}", prefer="return=minimal")


class FcmSender:
    """PushSender over the FCM HTTP v1 API with a service-account key (google-auth signs it)."""

    def __init__(self, credentials: dict[str, Any]) -> None:
        self.info = credentials
        self.url = (
            f"https://fcm.googleapis.com/v1/projects/{credentials['project_id']}/messages:send"
        )
        self._token = ""
        self._expires = 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._expires - 60:
            return self._token
        from google.auth import crypt, jwt  # optional dependency: pip install .[online]

        now = int(time.time())
        assertion = jwt.encode(  # type: ignore[no-untyped-call]
            crypt.RSASigner.from_service_account_info(self.info),  # type: ignore[no-untyped-call]
            {
                "iss": self.info["client_email"],
                "scope": FCM_SCOPE,
                "aud": TOKEN_URL,
                "iat": now,
                "exp": now + 3600,
            },
        )
        status, data = _request(
            "POST",
            TOKEN_URL,
            {"Content-Type": "application/x-www-form-urlencoded"},
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion.decode(),
            },
            form=True,
        )
        if status != 200 or not data:
            raise RuntimeError(f"fcm auth -> {status}")
        self._token = str(data["access_token"])
        self._expires = now + float(data.get("expires_in", 3600))
        return self._token

    def send(self, token: str, data: dict[str, str]) -> SendResult:
        try:
            auth = self._access_token()
        except Exception as exc:  # noqa: BLE001 - reported as a transient failure
            return SendResult(False, f"auth:{type(exc).__name__}")
        message = {
            "message": {
                "token": token,
                "data": data,
                "android": {"priority": "HIGH", "ttl": "3600s"},
            }
        }
        try:
            status, body = _request(
                "POST",
                self.url,
                {"Authorization": f"Bearer {auth}", "Content-Type": "application/json"},
                message,
            )
        except OSError as exc:
            return SendResult(False, f"net:{type(exc).__name__}")
        if status == 200:
            return SendResult(True)
        code = _fcm_error(body) or str(status)
        return SendResult(False, code, token_gone=code in {"UNREGISTERED", "SENDER_ID_MISMATCH"})


def _fcm_error(body: Any) -> str | None:
    """The FCM error code (e.g. UNREGISTERED), never the message text."""
    if not isinstance(body, dict):
        return None
    err = body.get("error", {})
    for d in err.get("details", []) if isinstance(err, dict) else []:
        if isinstance(d, dict) and "errorCode" in d:
            return str(d["errorCode"])
    status = err.get("status") if isinstance(err, dict) else None
    return str(status) if status else None
