"""Local HTTP API for the website (T-7.6, docs/03, docs/11).

Thin layer: validation, routing and safety headers only; logic lives in services.
Binds to 127.0.0.1 (configs/app_config.yaml), accepts only allow-listed origins,
rejects bodies over the configured size and never logs request bodies or values.
"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from heartguard import __version__
from heartguard.api.ecg import install
from heartguard.config import Settings
from heartguard.config.datasets import load_feature_schema
from heartguard.contracts.assessment import (
    AssessmentResponse,
    MlScenarioRequest,
    MlScenarioResponse,
)
from heartguard.ecg.model import export_path
from heartguard.errors import DataValidationError, HeartGuardError, ScenarioValidationError
from heartguard.guidance.references import load_guidance, stale_references
from heartguard.guidance.safety import emergency_message, load_safety_config
from heartguard.online.relay import AlertStore, PushSender, relay, verify
from heartguard.risk.who_cvd import WhoCvdEngine, load_who_cvd_config
from heartguard.services.assessment_service import AssessmentService
from heartguard.services.reports import ReportService
from heartguard.services.risk_service import (
    RiskRequest,
    RiskResponse,
    RiskService,
    ScenarioRequest,
    ScenarioResponse,
)
from heartguard.services.survival_service import (
    SurvivalRequest,
    SurvivalResponse,
    SurvivalService,
)

FRONTEND_DIST = Path("frontend") / "dist"
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; "
        "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
        "worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class _BodyLimit(BaseHTTPMiddleware):
    """Reject request bodies above ``max_bytes`` before they are parsed."""

    def __init__(self, app: Any, max_bytes: int) -> None:
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        limit = 65536 if request.url.path == "/api/iot/ecg" else self.max_bytes
        declared = request.headers.get("content-length")
        if declared is not None and (
            not declared.isdigit() or len(declared) > 10 or int(declared) > limit
        ):
            return JSONResponse({"error": "request_too_large"}, status_code=413)
        if request.method in {"POST", "PUT", "PATCH"} and declared is None:
            body = await request.body()
            if len(body) > limit:
                return JSONResponse({"error": "request_too_large"}, status_code=413)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response


RelayBackend = tuple[str, AlertStore, PushSender]


def _relay_from_env() -> RelayBackend | None:
    from heartguard.online.services import FcmSender, RelayConfig, SupabaseStore

    cfg = RelayConfig.from_env()
    if cfg is None:
        return None
    return (
        cfg.relay_secret,
        SupabaseStore(cfg.supabase_url, cfg.service_key),
        FcmSender(cfg.fcm_credentials),
    )


def create_app(settings: Settings, relay_backend: RelayBackend | None = None) -> FastAPI:
    """Build the API around one validated settings object.

    The caregiver relay reads its keys from the environment unless [relay_backend] is given
    (tests); without them it answers 503 and alerts wait in Supabase.
    """
    backend = relay_backend if relay_backend is not None else _relay_from_env()
    safety = load_safety_config(settings)
    guidance = load_guidance(settings)
    engine = WhoCvdEngine(load_who_cvd_config(settings))
    number = settings.app.locale.emergency_number
    risk_service = RiskService(engine, safety, number)
    reports = ReportService(settings, engine)
    assessment = AssessmentService(settings, load_feature_schema(settings))
    survival = SurvivalService(settings)
    unavailable = {
        "state": "model_unavailable",
        "message": (
            "The Indian-data model is not available yet, so no survey-based estimate is shown."
        ),
    }

    app = FastAPI(title="HeartGuard", version=__version__, docs_url=None, redoc_url=None)
    app.add_middleware(_BodyLimit, max_bytes=settings.app.api.max_body_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.app.api.cors_allow_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def _invalid(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # Field names and rules only — never echo the submitted values.
        errors = [
            {"field": ".".join(str(p) for p in e["loc"][1:]) or "body", "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse({"error": "invalid_input", "fields": errors}, status_code=422)

    @app.exception_handler(ScenarioValidationError)
    async def _scenario(_request: Request, exc: ScenarioValidationError) -> JSONResponse:
        return JSONResponse({"error": "invalid_scenario", "message": str(exc)}, status_code=422)

    @app.exception_handler(DataValidationError)
    async def _bad_values(_request: Request, exc: DataValidationError) -> JSONResponse:
        return JSONResponse({"error": "invalid_input", "message": str(exc)}, status_code=422)

    @app.exception_handler(HeartGuardError)
    async def _failure(_request: Request, exc: HeartGuardError) -> JSONResponse:
        return JSONResponse(
            {"error": "estimate_failed", "type": type(exc).__name__}, status_code=500
        )

    install(app, export_path(settings))

    @app.get("/api/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": __version__,
            "risk_engine": "who_2019_south_asia",
            "ml_model": assessment.version() or "unavailable",
            "survival_model": (survival.model() or {}).get("version", "unavailable"),
        }

    @app.get("/api/schema")
    def schema() -> dict[str, object]:
        return {
            "risk_request": RiskRequest.model_json_schema(),
            "demo_profiles": [p.model_dump() for p in settings.app.demo_profiles],
            "emergency_number": number,
            "units": {"cholesterol": "mg/dL", "blood_pressure": "mmHg"},
        }

    @app.post("/api/risk")
    def risk(request: RiskRequest) -> RiskResponse:
        return risk_service.assess(request)

    @app.post("/api/scenario")
    def scenario(request: ScenarioRequest) -> ScenarioResponse:
        return risk_service.scenario(request)

    @app.post("/api/assess", response_model=None)
    def assess(request: RiskRequest) -> AssessmentResponse | JSONResponse:
        # Fail closed: without an active, hash-verified model there is never a number.
        if assessment.version() is None:
            return JSONResponse(unavailable, status_code=503)
        return assessment.assess(request)

    @app.post("/api/assess/scenario", response_model=None)
    def assess_scenario(request: MlScenarioRequest) -> MlScenarioResponse | JSONResponse:
        if assessment.version() is None:
            return JSONResponse(unavailable, status_code=503)
        return assessment.scenario(request)

    @app.post("/api/survival/risk", response_model=None)
    def survival_risk(request: SurvivalRequest) -> SurvivalResponse | JSONResponse:
        # P19: risk of dying from heart disease at 1-10 years. Fail closed without a model.
        result = survival.assess(request)
        if result is None:
            return JSONResponse(
                {
                    "state": "model_unavailable",
                    "message": "The multi-year model has not been trained and exported yet.",
                },
                status_code=503,
            )
        return result

    @app.get("/api/guidance")
    def guidance_route() -> dict[str, object]:
        refs = {ref.ref_id: ref.model_dump() for ref in guidance.references}
        return {
            "emergency": {
                "title": safety.emergency.title,
                "message": emergency_message(safety, number),
                "number": number,
                "source": refs[safety.emergency.source_ref],
            },
            "topics": [
                {**topic.model_dump(), "sources": [refs[r] for r in topic.references]}
                for topic in guidance.topics
            ],
            "disclaimers": safety.disclaimers.model_dump(),
            "stale_references": [r.ref_id for r in stale_references(guidance, date.today())],
        }

    @app.post("/api/iot/alerts/relay", include_in_schema=False)
    async def alerts_relay(request: Request) -> JSONResponse:
        # Called by Supabase only (T-18.7). Logs and answers carry ids and counts, never vitals.
        if backend is None:
            return JSONResponse({"error": "relay_not_configured"}, status_code=503)
        secret, store, sender = backend
        try:
            body = await request.json()
            alert_id = str(UUID(str(body["alert_id"])))
        except (ValueError, KeyError, TypeError):
            return JSONResponse({"error": "invalid_input"}, status_code=422)
        if not verify(
            secret,
            request.headers.get("x-heartguard-timestamp"),
            alert_id,
            request.headers.get("x-heartguard-signature"),
            time.time(),
        ):
            return JSONResponse({"error": "bad_signature"}, status_code=401)
        try:
            result = await run_in_threadpool(relay, alert_id, store, sender)
        except Exception:  # noqa: BLE001 - Supabase retries; the alert stays stored
            return JSONResponse({"error": "relay_failed"}, status_code=502)
        return JSONResponse(
            {"status": result.status, "delivered": result.delivered, "failed": result.failed}
        )

    @app.get("/api/reports/{name}")
    def report(name: str) -> JSONResponse:
        payload = reports.get(name)
        if payload is None:
            return JSONResponse({"state": "not_available", "report": name}, status_code=404)
        return JSONResponse(payload)

    dist = settings.project_root / FRONTEND_DIST
    if (dist / "index.html").is_file():

        @app.get("/model", include_in_schema=False)
        def model_page() -> FileResponse:
            return FileResponse(dist / "model.html")

        app.mount("/", StaticFiles(directory=dist, html=True), name="site")

    return app


def dump_openapi(settings: Settings) -> str:
    """OpenAPI document as JSON (for docs and tests)."""
    return json.dumps(create_app(settings).openapi(), indent=2)
