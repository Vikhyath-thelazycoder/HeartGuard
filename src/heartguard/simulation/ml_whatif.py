"""What-If on the NFHS-5 model (T-7.5, docs/07 Part 2, D-17, D-047).

Two modes with separate labels. Intervention mode allows only achievable changes; sensitivity mode
lets any other answer vary to show how the model responds. The base request is never modified; the
changed request passes the full input contract and the reliability checks before it is scored.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from heartguard.contracts.assessment import ChangedAnswer
from heartguard.errors import ScenarioValidationError
from heartguard.services.risk_service import RiskRequest

INTERVENTION = ("smoking", "smokeless_tobacco", "alcohol", "weight_kg")
SENSITIVITY = ("age", "sex", "sbp", "dbp", "glucose_mg_dl", "diabetes", "hypertension")
MAX_WEIGHT_CHANGE = 0.25
LITTLE_CHANGE_PP = 0.5
LABELS = {
    "intervention": "Hypothetical change to a modifiable answer",
    "sensitivity": "How the model responds — these are not changes a person can make",
}
DISCLAIMERS = (
    "This is a hypothetical model output.",
    "The model is not a causal simulator.",
    "The result does not show what would happen if you actually made this change.",
    "The survey data contain confounding and reverse causation: for example, people often change "
    "habits after a heart diagnosis.",
    "This is not a treatment or lifestyle recommendation. Talk to a health professional about your "
    "own health.",
)


def _check_intervention(base: RiskRequest, feature: str, new: Any) -> None:
    old = getattr(base, feature)
    if feature == "smoking":
        if not (old == "current" and new == "former"):
            raise ScenarioValidationError("smoking can only change from 'current' to 'former'")
    elif feature in ("smokeless_tobacco", "alcohol"):
        if not (old is True and new is False):
            raise ScenarioValidationError(f"{feature} can only change from yes to no")
    elif feature == "weight_kg":
        if old is None or base.height_cm is None:
            raise ScenarioValidationError("a weight change needs both height and weight")
        if not isinstance(new, int | float) or abs(float(new) - old) > MAX_WEIGHT_CHANGE * old:
            raise ScenarioValidationError("weight can change by at most 25 % of the current weight")


def apply_changes(
    base: RiskRequest, mode: str, changes: dict[str, Any]
) -> tuple[RiskRequest, tuple[ChangedAnswer, ...]]:
    """A new, validated request with the changes; the base is left untouched."""
    allowed = INTERVENTION if mode == "intervention" else SENSITIVITY
    unknown = sorted(set(changes) - set(allowed))
    if unknown:
        raise ScenarioValidationError(f"not allowed in {mode} mode: {', '.join(unknown)}")
    if mode == "intervention":
        for feature, new in changes.items():
            _check_intervention(base, feature, new)
    try:
        modified = RiskRequest.model_validate({**base.model_dump(), **changes})
    except ValidationError as exc:
        fields = ", ".join(".".join(str(p) for p in e["loc"]) or "input" for e in exc.errors())
        raise ScenarioValidationError(f"the changed answers are not valid ({fields})") from None
    changed = tuple(
        ChangedAnswer(feature=f, old=getattr(base, f), new=getattr(modified, f))
        for f in changes
        if getattr(base, f) != getattr(modified, f)
    )
    if not changed:
        raise ScenarioValidationError("the scenario does not change any answer")
    return modified, changed


def summarise(base: float, modified: float) -> tuple[float, float | None, str]:
    """(delta in percentage points, relative change or None, sentence)."""
    delta = 100 * (modified - base)
    relative = round((modified - base) / base, 4) if base >= 0.01 else None
    span = f"{100 * base:.1f} % → {100 * modified:.1f} %"
    if abs(delta) < LITTLE_CHANGE_PP:
        return round(delta, 2), relative, f"Little or no change in the model's output ({span})."
    return round(delta, 2), relative, f"{delta:+.1f} percentage points ({span})."
