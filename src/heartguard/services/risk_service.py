"""Use cases behind the website's check, result and What-If (docs/09 §C-§F).

Converts form answers (mg/dL cholesterol, height/weight, smoking status) into risk-engine
inputs, ranks what raises the estimate, and attaches the safety copy. No HTTP here.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.guidance.safety import SafetyConfig, checkup_message, emergency_message
from heartguard.risk.who_cvd import (
    MODEL_FACTORS,
    HeartAge,
    RiskComparison,
    RiskInput,
    RiskResult,
    WhoCvdEngine,
    cholesterol_mg_dl_to_mmol,
)

# Plain-language versions of engine note codes (user-visible; safety-scanned in tests).
NOTE_TEXT: dict[str, str] = {
    "age_outside_model_range": (
        "The WHO risk model applies to adults aged 40 to 74, so no 10-year estimate is shown "
        "for this age."
    ),
    "needs_cholesterol_and_diabetes_or_bmi": (
        "Enter your cholesterol and diabetes status, or your height and weight, to get an estimate."
    ),
    "missing_total_cholesterol_mmol": "Cholesterol is needed for the laboratory model.",
    "missing_diabetes": "Diabetes status is needed for the laboratory model.",
    "missing_bmi": "Height and weight are needed for the BMI-based model.",
    "sbp_unusual_please_recheck": (
        "This blood pressure value is unusual. Please check the reading; if it is correct, "
        "see a doctor soon."
    ),
    "bmi_model_used_cholesterol_unknown": (
        "Cholesterol was not given, so the BMI-based version of the WHO model was used. It "
        "can underestimate risk for people with diabetes."
    ),
    "smokeless_tobacco_not_in_model": (
        "Smokeless tobacco (gutka, khaini and others) also harms the heart, but the WHO model "
        "only counts smoking, so it is not included in this number."
    ),
}
FACTOR_LABELS = {
    "sbp": "Blood pressure",
    "cholesterol": "Cholesterol",
    "smoking": "Smoking",
    "diabetes": "Diabetes",
    "bmi": "Body mass index (BMI)",
}
_MIN_IMPACT_PP = 0.05


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RiskRequest(_Strict):
    """Answers from the check form."""

    age: int = Field(ge=18, le=110, description="Age in years")
    sex: Literal["male", "female"]
    smoking: Literal["current", "former", "never"]
    sbp: float = Field(ge=70, le=270, description="Systolic blood pressure (top number), mmHg")
    cholesterol_mg_dl: float | None = Field(
        default=None, ge=70, le=500, description="Total cholesterol, mg/dL"
    )
    diabetes: Literal["yes", "no", "unknown"] = "unknown"
    height_cm: float | None = Field(default=None, ge=100, le=230)
    weight_kg: float | None = Field(default=None, ge=25, le=250)
    smokeless_tobacco: bool | None = None
    # Optional answers used only by the NFHS-5 model (D-047); unanswered = "not reported".
    dbp: float | None = Field(
        default=None, ge=40, le=150, description="Diastolic blood pressure (bottom number), mmHg"
    )
    glucose_mg_dl: float | None = Field(
        default=None, ge=40, le=499, description="Random (non-fasting) blood glucose, mg/dL"
    )
    alcohol: bool | None = None
    hypertension: Literal["yes", "no", "unknown"] = "unknown"

    @model_validator(mode="after")
    def _bp_pair(self) -> RiskRequest:
        if self.dbp is not None and self.dbp >= self.sbp:
            raise ValueError("diastolic (bottom) blood pressure must be lower than systolic (top)")
        return self

    @property
    def bmi(self) -> float | None:
        if self.height_cm is None or self.weight_kg is None:
            return None
        return self.weight_kg / (self.height_cm / 100) ** 2


class FactorImpact(_Strict):
    factor: str
    label: str
    changeable: bool
    impact_percentage_points: float | None
    """Estimated risk minus the risk with this factor at the reference value."""


class Checkup(_Strict):
    level: Literal["higher", "lower"]
    text: str


class RiskResponse(_Strict):
    result: RiskResult
    heart_age: HeartAge
    age: int
    factors: tuple[FactorImpact, ...]
    messages: tuple[str, ...]
    checkup: Checkup
    estimate_disclaimer: str
    medicine_disclaimer: str
    emergency: str


class ScenarioChanges(_Strict):
    """Achievable What-If changes (age and sex cannot change)."""

    smoking: Literal["former", "never"] | None = None
    sbp: float | None = Field(default=None, ge=70, le=270)
    cholesterol_mg_dl: float | None = Field(default=None, ge=70, le=500)
    weight_kg: float | None = Field(default=None, ge=25, le=250)


class ScenarioRequest(_Strict):
    base: RiskRequest
    changes: ScenarioChanges


class ScenarioResponse(_Strict):
    comparison: RiskComparison
    disclaimers: tuple[str, ...]


def to_risk_input(request: RiskRequest) -> RiskInput:
    """Map form answers to engine inputs."""
    cholesterol = (
        None
        if request.cholesterol_mg_dl is None
        else cholesterol_mg_dl_to_mmol(request.cholesterol_mg_dl)
    )
    return RiskInput(
        age=request.age,
        sex=request.sex,
        smoker=request.smoking == "current",
        sbp=request.sbp,
        diabetes=None if request.diabetes == "unknown" else request.diabetes == "yes",
        total_cholesterol_mmol=cholesterol,
        bmi=request.bmi,
    )


class RiskService:
    """Risk, heart age, ranked factors and What-If for the website."""

    def __init__(self, engine: WhoCvdEngine, safety: SafetyConfig, emergency_number: str):
        self.engine = engine
        self.safety = safety
        self.emergency_number = emergency_number

    def _factor_impacts(self, inputs: RiskInput, result: RiskResult) -> list[FactorImpact]:
        if result.model is None or result.ten_year_risk is None:
            return []
        reference = self.engine.config.heart_age_reference
        at_reference: dict[str, dict[str, Any]] = {
            "sbp": {"sbp": reference.sbp},
            "cholesterol": {"total_cholesterol_mmol": reference.total_cholesterol_mmol},
            "smoking": {"smoker": reference.smoker},
            "diabetes": {"diabetes": reference.diabetes},
            "bmi": {"bmi": reference.bmi},
        }
        impacts = []
        for factor in MODEL_FACTORS[result.model]:
            changed = inputs.model_copy(update=at_reference[factor])
            other = self.engine.compute_risk(changed, result.model).ten_year_risk
            if other is None:
                continue
            delta = (result.ten_year_risk - other) * 100
            if delta > _MIN_IMPACT_PP:
                impacts.append(
                    FactorImpact(
                        factor=factor,
                        label=FACTOR_LABELS[factor],
                        changeable=True,
                        impact_percentage_points=delta,
                    )
                )
        impacts.sort(key=lambda item: item.impact_percentage_points or 0, reverse=True)
        impacts.append(
            FactorImpact(factor="age", label="Age", changeable=False, impact_percentage_points=None)
        )
        return impacts

    def assess(self, request: RiskRequest) -> RiskResponse:
        inputs = to_risk_input(request)
        result = self.engine.compute_risk(inputs)
        notes = list(result.notes)
        if request.smokeless_tobacco:
            notes.append("smokeless_tobacco_not_in_model")
        level, text = checkup_message(self.safety, result.risk_percent)
        return RiskResponse(
            result=result,
            heart_age=self.engine.heart_age(inputs),
            age=request.age,
            factors=tuple(self._factor_impacts(inputs, result)),
            messages=tuple(NOTE_TEXT[n] for n in notes if n in NOTE_TEXT),
            checkup=Checkup(level=level, text=text),
            estimate_disclaimer=self.safety.disclaimers.estimate.strip(),
            medicine_disclaimer=self.safety.disclaimers.medicine.strip(),
            emergency=emergency_message(self.safety, self.emergency_number),
        )

    def scenario(self, request: ScenarioRequest) -> ScenarioResponse:
        """Raises ScenarioValidationError for changes the base model cannot use."""
        base = request.base
        changes = request.changes
        engine_changes: dict[str, object] = {}
        if changes.smoking is not None:
            engine_changes["smoker"] = False
        if changes.sbp is not None:
            engine_changes["sbp"] = changes.sbp
        if changes.cholesterol_mg_dl is not None:
            engine_changes["total_cholesterol_mmol"] = cholesterol_mg_dl_to_mmol(
                changes.cholesterol_mg_dl
            )
        if changes.weight_kg is not None:
            engine_changes["bmi"] = base.model_copy(update={"weight_kg": changes.weight_kg}).bmi
        comparison = self.engine.what_if(to_risk_input(base), engine_changes)
        return ScenarioResponse(
            comparison=comparison,
            disclaimers=tuple(d.strip() for d in self.safety.disclaimers.what_if),
        )
