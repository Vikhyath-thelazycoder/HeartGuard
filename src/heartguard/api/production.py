"""Single-worker deployment behind a TLS-terminating trusted proxy."""

import os
import re
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from heartguard.api.app import create_app
from heartguard.config import load_settings


def production() -> FastAPI:
    # RelayConfig reads these directly. They must never enter settings diagnostics.
    relay_keys = {
        "HEARTGUARD_SUPABASE_URL",
        "HEARTGUARD_SUPABASE_SERVICE_KEY",
        "HEARTGUARD_RELAY_SECRET",
        "HEARTGUARD_FCM_CREDENTIALS",
    }
    settings = load_settings(
        Path.cwd(), environ={k: v for k, v in os.environ.items() if k not in relay_keys}
    )
    origins = tuple(o.strip() for o in os.environ.get("WEB_ORIGINS", "").split(",") if o.strip())
    if any(not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", o) for o in origins):
        raise ValueError("WEB_ORIGINS requires explicit HTTPS origins")
    api = settings.app.api.model_copy(update={"cors_allow_origins": origins})
    app = create_app(
        settings.model_copy(update={"app": settings.app.model_copy(update={"api": api})})
    )
    buckets: OrderedDict[str, tuple[int, int]] = OrderedDict()

    @app.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path != "/api/health" and request.url.scheme != "https":
            return JSONResponse({"error": "https_required"}, 400)
        if request.method == "POST":
            if request.headers.get("content-length") is None:
                return JSONResponse({"error": "length_required"}, 411)
            key = request.client.host if request.client else "unknown"
            minute = int(time.monotonic() // 60)
            previous, count = buckets.pop(key, (-1, 0))
            count = count + 1 if previous == minute else 1
            buckets[key] = (minute, count)
            if len(buckets) > 4096:
                buckets.popitem(last=False)
            if count > 60:
                return JSONResponse({"error": "rate_limited"}, 429, headers={"Retry-After": "60"})
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    return app
