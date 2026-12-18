"""Multi-year risk of dying from heart disease (P19, T-19.5) for the API.

Uses the exported Cox model (``heartguard survival export``), the same numbers the phone uses.
Fails closed: no export, or an export that does not check out, means no number (503).
"""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from heartguard.config import Settings
from heartguard.survival.model import CAVEAT, export_path, export_risk


class SurvivalRequest(BaseModel):
    """Office inputs: no blood test needed (the phone has the same ones)."""

    model_config = ConfigDict(extra="forbid")

    age: int = Field(ge=30, le=79, description="Years; the model was built on ages 30-79.")
    sex: Literal["male", "female"]
    sbp: float = Field(ge=70, le=270, description="Average systolic BP, mmHg.")
    bmi: float = Field(ge=12, le=80)
    diabetes: bool
    smoker: bool
    pulse: float = Field(ge=30, le=200, description="Resting pulse, beats per minute.")


class HorizonRisk(BaseModel):
    years: float
    risk: float
    risk_india: float | None


class SurvivalResponse(BaseModel):
    state: Literal["ok"] = "ok"
    outcome: str
    model_version: str
    horizons: list[HorizonRisk]
    india_source: str | None
    label: str
    caveat: str


class SurvivalService:
    def __init__(self, settings: Settings) -> None:
        self.path = export_path(settings)
        self._cache: tuple[float, dict[str, Any]] | None = None

    def model(self) -> dict[str, Any] | None:
        if not self.path.is_file():
            return None
        mtime = self.path.stat().st_mtime
        if self._cache is None or self._cache[0] != mtime:
            data = json.loads(self.path.read_text("utf-8"))
            if not _valid(data):
                return None
            self._cache = (mtime, data)
        return self._cache[1]

    def assess(self, request: SurvivalRequest) -> SurvivalResponse | None:
        model = self.model()
        if model is None:
            return None
        values = {
            "age": float(request.age),
            "male": 1.0 if request.sex == "male" else 0.0,
            "sbp": request.sbp,
            "bmi": request.bmi,
            "diabetes": float(request.diabetes),
            "smoker": float(request.smoker),
            "pulse": request.pulse,
        }
        risk = export_risk(model, values)
        india = risk["india"]
        return SurvivalResponse(
            outcome=model["outcome"],
            model_version=model["version"],
            horizons=[
                HorizonRisk(
                    years=h,
                    risk=round(p, 4),
                    risk_india=None if india is None else round(india[h], 4),
                )
                for h, p in risk["us"].items()
            ],
            india_source=None if model["india"] is None else model["india"]["source"],
            label=model["label"],
            caveat=CAVEAT,
        )


def _valid(data: dict[str, Any]) -> bool:
    """Shape checks so a damaged export never produces a number."""
    try:
        n = len(data["features"])
        steps = round(data["horizons_years"][-1] * data["steps_per_year"])
        grid = steps * data["grid_per_step"]
        return bool(
            data["format"] == 1
            and data["features"] == ["age", "male", "sbp", "bmi", "diabetes", "smoker", "pulse"]
            and all(len(data[k]) == n for k in ("mean", "sd", "beta_event", "beta_other"))
            and len(data["base_event"]) == grid == len(data["base_other"])
            and min(data["sd"]) > 0
            and min(data["base_event"] + data["base_other"]) >= 0
        )
    except (KeyError, TypeError, IndexError):
        return False
