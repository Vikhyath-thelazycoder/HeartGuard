"""WHO 2019 cardiovascular risk engine, recalibrated for South Asia (docs/25, T-7.0b).

Estimates the 10-year risk of a heart attack or stroke, heart age, per-factor
contributions and What-If comparisons. Coefficients, recalibration factors and the
heart-age reference come from ``configs/who_cvd_coefficients.yaml``.

Per outcome (MI, stroke): ``theta = 1 - S0 ** exp(LP)`` with centred inputs and age
interactions, recalibrated as ``1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - theta))))``.
The combined risk is ``1 - (1 - p_mi) * (1 - p_stroke)``. The engine never outputs
certainties, life expectancy or medication advice.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from heartguard.config.settings import Settings, load_yaml_config
from heartguard.errors import ConfigError, ScenarioValidationError

WHO_CVD_FILE = Path("configs") / "who_cvd_coefficients.yaml"
MG_DL_PER_MMOL_CHOLESTEROL = 38.67
DEFAULT_REGION = "south_asia"

Sex = Literal["male", "female"]
ModelKind = Literal["laboratory", "non_laboratory"]
Outcome = Literal["mi", "stroke"]
OUTCOMES: tuple[Outcome, ...] = ("mi", "stroke")
SEXES: tuple[Sex, ...] = ("male", "female")
MODEL_KINDS: tuple[ModelKind, ...] = ("laboratory", "non_laboratory")

# Risk factors (besides age) in each model; each has a main and an age-interaction term.
MODEL_FACTORS: dict[ModelKind, tuple[str, ...]] = {
    "laboratory": ("cholesterol", "sbp", "diabetes", "smoking"),
    "non_laboratory": ("bmi", "sbp", "smoking"),
}
RISK_BANDS: tuple[tuple[int, str], ...] = (
    (5, "<5%"),
    (10, "5% to <10%"),
    (20, "10% to <20%"),
    (30, "20% to <30%"),
)
TOP_RISK_BAND = "≥30%"
SBP_PLAUSIBLE = (90.0, 200.0)
_BISECTION_TOLERANCE_YEARS = 1e-4


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- configuration contract --------------------------------------------------


class Centring(_Strict):
    age: float
    sbp: float
    total_cholesterol_mmol: float
    bmi: float


class Scale(_Strict):
    scale1: float
    scale2: float = Field(gt=0)


class ChartValues(_Strict):
    age_offset_from_band_start: float
    sbp: dict[str, float]
    total_cholesterol_mmol: dict[str, float]
    bmi: dict[str, float]


class Applicability(_Strict):
    age_min: float
    age_max: float


class HeartAgeReference(_Strict):
    status: Literal["provisional", "confirmed"]
    smoker: bool
    diabetes: bool
    sbp: float
    total_cholesterol_mmol: float
    bmi: float
    search_age_min: float
    search_age_max: float


class WhoCvdConfig(_Strict):
    """Contents of ``configs/who_cvd_coefficients.yaml``."""

    schema_version: Literal[1]
    centring: Centring
    baseline_survival_10y: dict[Outcome, dict[Sex, float]]
    models: dict[ModelKind, dict[Outcome, dict[Sex, dict[str, float]]]]
    recalibration: dict[str, dict[ModelKind, dict[Outcome, dict[Sex, Scale]]]]
    chart_representative_values: ChartValues
    applicability: Applicability
    heart_age_reference: HeartAgeReference

    @model_validator(mode="after")
    def _complete(self) -> WhoCvdConfig:
        for kind in MODEL_KINDS:
            expected = {"age", *MODEL_FACTORS[kind], *(f"{f}_age" for f in MODEL_FACTORS[kind])}
            for outcome in OUTCOMES:
                for sex in SEXES:
                    terms = self.models[kind][outcome][sex]
                    if set(terms) != expected:
                        raise ValueError(f"{kind}.{outcome}.{sex} terms must be {sorted(expected)}")
                    for region, scales in self.recalibration.items():
                        if sex not in scales[kind][outcome]:
                            raise ValueError(f"recalibration.{region} lacks {kind}.{outcome}.{sex}")
                    if not 0 < self.baseline_survival_10y[outcome][sex] < 1:
                        raise ValueError("baseline survival must be between 0 and 1")
        return self


def load_who_cvd_config(settings: Settings) -> WhoCvdConfig:
    """Load and validate ``configs/who_cvd_coefficients.yaml``."""
    return load_yaml_config(settings.project_root / WHO_CVD_FILE, WhoCvdConfig)


# --- inputs and results ------------------------------------------------------


def cholesterol_mg_dl_to_mmol(mg_dl: float) -> float:
    """Convert total cholesterol from mg/dL (Indian lab reports) to mmol/L."""
    return mg_dl / MG_DL_PER_MMOL_CHOLESTEROL


class RiskInput(_Strict):
    """One person's values. Ranges reject impossible entries, not unusual ones."""

    age: float = Field(ge=18, le=110)
    sex: Sex
    smoker: bool
    sbp: float = Field(ge=70, le=270, description="Systolic blood pressure, mmHg")
    diabetes: bool | None = None
    total_cholesterol_mmol: float | None = Field(default=None, ge=1.8, le=13.0)
    bmi: float | None = Field(default=None, ge=10, le=80)


class RiskResult(_Strict):
    """10-year risk for one input. ``applicable`` is False when no number may be shown."""

    applicable: bool
    region: str
    model: ModelKind | None
    ten_year_risk: float | None
    """Probability 0-1 of a heart attack or stroke within 10 years."""
    risk_percent: int | None
    """Whole percent, rounded as on the WHO charts."""
    risk_band: str | None
    outcome_risks: dict[Outcome, float] | None
    contributions: dict[Outcome, dict[str, float]] | None
    """Per outcome: each factor's log-hazard contribution relative to the heart-age
    reference profile at the same age; they sum to the linear-predictor difference."""
    notes: tuple[str, ...] = ()


class HeartAge(_Strict):
    """Age at which a reference person of the same sex has the same 10-year risk."""

    years: float | None
    bound: Literal["exact", "below", "above", "not_applicable"]
    """``below``/``above``: heart age lies outside the search range (``years`` is that limit)."""
    reference_status: Literal["provisional", "confirmed"]


class RiskComparison(_Strict):
    """Before/after values for a What-If change."""

    changed: tuple[str, ...]
    before: RiskResult
    after: RiskResult
    delta_percentage_points: float
    heart_age_before: HeartAge
    heart_age_after: HeartAge


def risk_band(risk_percent: int) -> str:
    """Chart colour band for a whole-percent risk."""
    for upper, label in RISK_BANDS:
        if risk_percent < upper:
            return label
    return TOP_RISK_BAND


# --- engine --------------------------------------------------------------------


class WhoCvdEngine:
    """Stateless calculator over one validated configuration and region."""

    def __init__(self, config: WhoCvdConfig, region: str = DEFAULT_REGION) -> None:
        if region not in config.recalibration:
            raise ConfigError(f"No WHO recalibration configured for region '{region}'")
        self.config = config
        self.region = region

    # core arithmetic

    def linear_predictor(
        self,
        model: ModelKind,
        outcome: Outcome,
        sex: Sex,
        values: Mapping[str, float],
    ) -> float:
        """Sum of centred main effects and age interactions.

        ``values`` holds ``age`` plus the model's factors (``cholesterol`` in mmol/L,
        ``sbp``, ``bmi``, and 0/1 for ``diabetes`` and ``smoking``).
        """
        beta = self.config.models[model][outcome][sex]
        age_c = values["age"] - self.config.centring.age
        total = beta["age"] * age_c
        for factor in MODEL_FACTORS[model]:
            x = self._centred(factor, values[factor])
            total += beta[factor] * x + beta[f"{factor}_age"] * x * age_c
        return total

    def _centred(self, factor: str, value: float) -> float:
        centring = self.config.centring
        offsets = {
            "cholesterol": centring.total_cholesterol_mmol,
            "sbp": centring.sbp,
            "bmi": centring.bmi,
        }
        return value - offsets.get(factor, 0.0)

    def outcome_risk(
        self, model: ModelKind, outcome: Outcome, sex: Sex, values: Mapping[str, float]
    ) -> float:
        """Recalibrated 10-year risk of one outcome."""
        s0 = self.config.baseline_survival_10y[outcome][sex]
        scale = self.config.recalibration[self.region][model][outcome][sex]
        cloglog = math.log(-math.log(s0)) + self.linear_predictor(model, outcome, sex, values)
        return 1.0 - math.exp(-math.exp(scale.scale1 + scale.scale2 * cloglog))

    def combined_risk(
        self, model: ModelKind, sex: Sex, values: Mapping[str, float]
    ) -> tuple[float, dict[Outcome, float]]:
        """Combined MI-or-stroke risk and the two component risks."""
        parts: dict[Outcome, float] = {
            outcome: self.outcome_risk(model, outcome, sex, values) for outcome in OUTCOMES
        }
        return 1.0 - (1.0 - parts["mi"]) * (1.0 - parts["stroke"]), parts

    # input handling

    @staticmethod
    def select_model(inputs: RiskInput) -> ModelKind | None:
        """Laboratory model when cholesterol and diabetes are known, else BMI-based."""
        if inputs.total_cholesterol_mmol is not None and inputs.diabetes is not None:
            return "laboratory"
        if inputs.bmi is not None:
            return "non_laboratory"
        return None

    @staticmethod
    def _values(model: ModelKind, inputs: RiskInput) -> dict[str, float]:
        values = {"age": inputs.age, "sbp": inputs.sbp, "smoking": float(inputs.smoker)}
        if model == "laboratory":
            if inputs.total_cholesterol_mmol is None or inputs.diabetes is None:
                raise ValueError("laboratory model needs cholesterol and diabetes")
            values["cholesterol"] = inputs.total_cholesterol_mmol
            values["diabetes"] = float(inputs.diabetes)
        else:
            if inputs.bmi is None:
                raise ValueError("non-laboratory model needs BMI")
            values["bmi"] = inputs.bmi
        return values

    def _reference_values(self, model: ModelKind, age: float) -> dict[str, float]:
        ref = self.config.heart_age_reference
        values = {"age": age, "sbp": ref.sbp, "smoking": float(ref.smoker)}
        if model == "laboratory":
            values["cholesterol"] = ref.total_cholesterol_mmol
            values["diabetes"] = float(ref.diabetes)
        else:
            values["bmi"] = ref.bmi
        return values

    def _not_applicable(self, model: ModelKind | None, notes: list[str]) -> RiskResult:
        return RiskResult(
            applicable=False,
            region=self.region,
            model=model,
            ten_year_risk=None,
            risk_percent=None,
            risk_band=None,
            outcome_risks=None,
            contributions=None,
            notes=tuple(notes),
        )

    # public API

    def compute_risk(self, inputs: RiskInput, model: ModelKind | None = None) -> RiskResult:
        """10-year risk of heart attack or stroke for ``inputs``.

        Args:
            inputs: Validated person values.
            model: Force a model; by default the laboratory model is used when
                cholesterol and diabetes are known, otherwise the BMI-based model.
        """
        chosen = model or self.select_model(inputs)
        notes: list[str] = []
        if chosen is None:
            notes.append("needs_cholesterol_and_diabetes_or_bmi")
            return self._not_applicable(None, notes)
        missing = [
            name
            for name, needed in (
                ("total_cholesterol_mmol", chosen == "laboratory"),
                ("diabetes", chosen == "laboratory"),
                ("bmi", chosen == "non_laboratory"),
            )
            if needed and getattr(inputs, name) is None
        ]
        if missing:
            notes.extend(f"missing_{name}" for name in missing)
            return self._not_applicable(chosen, notes)
        limits = self.config.applicability
        if not limits.age_min <= inputs.age <= limits.age_max:
            notes.append("age_outside_model_range")
            return self._not_applicable(chosen, notes)
        if not SBP_PLAUSIBLE[0] <= inputs.sbp <= SBP_PLAUSIBLE[1]:
            notes.append("sbp_unusual_please_recheck")
        if chosen == "non_laboratory":
            notes.append("bmi_model_used_cholesterol_unknown")

        values = self._values(chosen, inputs)
        risk, parts = self.combined_risk(chosen, inputs.sex, values)
        reference = self._reference_values(chosen, inputs.age)
        contributions: dict[Outcome, dict[str, float]] = {}
        for outcome in OUTCOMES:
            beta = self.config.models[chosen][outcome][inputs.sex]
            age_c = inputs.age - self.config.centring.age
            contributions[outcome] = {
                factor: (beta[factor] + beta[f"{factor}_age"] * age_c)
                * (values[factor] - reference[factor])
                for factor in MODEL_FACTORS[chosen]
            }
        percent = round(risk * 100)
        return RiskResult(
            applicable=True,
            region=self.region,
            model=chosen,
            ten_year_risk=risk,
            risk_percent=percent,
            risk_band=risk_band(percent),
            outcome_risks=parts,
            contributions=contributions,
            notes=tuple(notes),
        )

    def heart_age(self, inputs: RiskInput, model: ModelKind | None = None) -> HeartAge:
        """Age at which the reference person of the same sex has the same 10-year risk."""
        ref = self.config.heart_age_reference
        result = self.compute_risk(inputs, model)
        if not result.applicable or result.model is None or result.ten_year_risk is None:
            return HeartAge(years=None, bound="not_applicable", reference_status=ref.status)
        chosen, target = result.model, result.ten_year_risk

        def reference_risk(age: float) -> float:
            return self.combined_risk(chosen, inputs.sex, self._reference_values(chosen, age))[0]

        low, high = ref.search_age_min, ref.search_age_max
        if target <= reference_risk(low):
            return HeartAge(years=low, bound="below", reference_status=ref.status)
        if target >= reference_risk(high):
            return HeartAge(years=high, bound="above", reference_status=ref.status)
        while high - low > _BISECTION_TOLERANCE_YEARS:
            mid = (low + high) / 2
            if reference_risk(mid) < target:
                low = mid
            else:
                high = mid
        return HeartAge(years=(low + high) / 2, bound="exact", reference_status=ref.status)

    def what_if(self, base: RiskInput, changes: Mapping[str, object]) -> RiskComparison:
        """Risk and heart age before and after changing modifiable factors.

        Raises:
            ScenarioValidationError: a change targets age/sex, an unknown field, a
                factor the base model does not use, or an invalid value.
        """
        model = self.select_model(base)
        if model is None:
            raise ScenarioValidationError("What-If needs a risk estimate for the base values")
        usable = {"sbp", "smoker"} | (
            {"total_cholesterol_mmol", "diabetes"} if model == "laboratory" else {"bmi"}
        )
        for name in changes:
            if name in {"age", "sex"}:
                raise ScenarioValidationError(f"'{name}' cannot be changed in a What-If")
            if name not in usable:
                raise ScenarioValidationError(
                    f"'{name}' is not a changeable input of the {model} model"
                )
        try:
            after_input = RiskInput.model_validate({**base.model_dump(), **changes})
        except ValidationError as exc:
            fields = ", ".join(str(e["loc"][0]) for e in exc.errors() if e["loc"])
            raise ScenarioValidationError(f"Invalid What-If value for: {fields}") from None
        before = self.compute_risk(base, model)
        after = self.compute_risk(after_input, model)
        if before.ten_year_risk is None or after.ten_year_risk is None:
            raise ScenarioValidationError("What-If needs a risk estimate for the base values")
        return RiskComparison(
            changed=tuple(sorted(changes)),
            before=before,
            after=after,
            delta_percentage_points=(after.ten_year_risk - before.ten_year_risk) * 100,
            heart_age_before=self.heart_age(base, model),
            heart_age_after=self.heart_age(after_input, model),
        )
