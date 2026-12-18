"""Local ECG screening. Never persist samples or return diagnostic labels."""

import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from heartguard.ecg.model import EXPORT_FORMAT, classify_recording


class Trace(BaseModel):
    model_config = ConfigDict(extra="forbid")
    samples: list[Annotated[int, Field(strict=True, ge=0, le=4095)]] = Field(
        min_length=1, max_length=7500
    )


def install(app: FastAPI, path: Path) -> None:
    try:
        model = json.loads(path.read_text())
        if model["format"] != EXPORT_FORMAT or model["signal"]["fs"] != 250 or not model["trees"]:
            model = None
    except (OSError, ValueError, TypeError, KeyError):
        model = None

    @app.post("/api/iot/ecg")
    def screen(trace: Trace) -> JSONResponse:
        if model is None:
            return JSONResponse({"error": "ecg_unavailable"}, 503)
        result = classify_recording(model, list(map(float, trace.samples)))
        return JSONResponse(
            {key: result[key] for key in ("state", "class", "reason", "message") if key in result},
            headers={"Cache-Control": "no-store"},
        )
