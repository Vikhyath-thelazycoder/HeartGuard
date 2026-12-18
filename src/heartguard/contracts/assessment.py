"""API payloads for the NFHS-5 model assessment and its What-If (P7, docs/03 §5, docs/06, docs/07).

Responses carry probabilities, reasons and explanations — never a copy of the submitted values
beyond the changed What-If answers the user chose.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from heartguard.services.risk_service import RiskRequest

SupportStatus = Literal["supported", "sparse_support", "outside_support"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Reliability(_Strict):
    """Reliability checks B and C (docs/06): warnings, never a 'confidence %'."""

    support: SupportStatus
    reasons: tuple[str, ...]
    plausibility: tuple[str, ...]
    uncertainty_note: str = "Per-prediction uncertainty is not available in this version."


class CalibrationContext(_Strict):
    evaluated: bool
    observed_rate: float | None = None
    bin_rows: int | None = None
    text: str


class Contribution(_Strict):
    feature: str
    label: str
    value: float
    direction: Literal["raised", "lowered"]
    text: str


class Explanation(_Strict):
    available: bool
    scale_note: str
    contributions: tuple[Contribution, ...] = ()
    rest: float | None = None
    note: str = (
        "These are associations the model learned from survey data. They do not show "
        "that any answer causes or prevents heart disease."
    )


class AssessmentResponse(_Strict):
    state: Literal["ok", "withheld"]
    model_version: str
    probability: float | None
    """Calibrated probability of *reporting existing* heart disease; null when withheld."""
    probability_pct: float | None
    reliability: Reliability
    calibration: CalibrationContext
    explanation: Explanation | None
    scope: str
    disclaimers: tuple[str, ...]


class MlScenarioRequest(_Strict):
    base: RiskRequest
    mode: Literal["intervention", "sensitivity"]
    changes: dict[str, Any] = Field(min_length=1)


class ChangedAnswer(_Strict):
    feature: str
    old: Any
    new: Any


class MlScenarioResponse(_Strict):
    state: Literal["ok", "not_compared"]
    model_version: str
    mode: str
    label: str
    changed: tuple[ChangedAnswer, ...]
    base_probability: float | None
    modified_probability: float | None
    delta_pp: float | None
    relative_change: float | None
    """Shown under technical details only, and only when the base is at least 1 %."""
    summary: str
    reasons: tuple[str, ...] = ()
    disclaimers: tuple[str, ...]
