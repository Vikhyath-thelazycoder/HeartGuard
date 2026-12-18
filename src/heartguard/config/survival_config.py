"""Contract for ``configs/survival.yaml`` (P19 real multi-year risk, NHANES + linked mortality)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

SURVIVAL_CONFIG_FILE = Path("configs") / "survival.yaml"
SPLITS = ("train", "validation", "calibration", "test")
FEATURES = (
    "age",
    "male",
    "sbp",
    "total_chol_mmol",
    "hdl_mmol",
    "diabetes",
    "smoker",
    "bmi",
    "pulse",
)
AGE_BANDS = ("30-39", "40-49", "50-59", "60-69", "70-79")
CandidateName = Literal["cox", "discrete_xgboost"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Download(_Strict):
    nhanes_url: str
    lmf_url: str
    nhanes3_url: str


class Population(_Strict):
    age_min: int = Field(ge=18)
    age_max: int = Field(le=79)  # NHANES top-codes age at 80 (85 in early cycles)
    exclude_pregnant: bool
    exclude_prior_cvd: bool


class Outcome(_Strict):
    codes: list[str] | Literal["any"]
    cycles: list[int] | Literal["all"]


class Split(_Strict):
    seed: int
    fractions: dict[str, float]

    @model_validator(mode="after")
    def _valid(self) -> Split:
        if tuple(self.fractions) != SPLITS:
            raise ValueError(f"fractions must list {SPLITS} in that order")
        if abs(sum(self.fractions.values()) - 1) > 1e-9 or min(self.fractions.values()) <= 0:
            raise ValueError("fractions must be positive and sum to 1")
        return self


class Selection(_Strict):
    metric: Literal["integrated_brier"]
    tie_break_relative: float = Field(ge=0)
    simplicity_order: tuple[CandidateName, ...]


class Calibration(_Strict):
    apply_if_slope_outside: tuple[float, float]
    apply_if_oe_outside: tuple[float, float]


class Evaluation(_Strict):
    bootstrap: int = Field(ge=10)
    seed: int
    deciles: int = Field(ge=5)


class India(_Strict):
    source: str | None
    year: int | None
    rates_per_100k: dict[Literal["male", "female"], dict[str, float]]
    # US rates from the same source and cause definition. When given, the ratio is India / this
    # (like with like); without it the ratio uses the NHANES training split (D-65).
    us_reference_per_100k: dict[Literal["male", "female"], dict[str, float]] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def _complete(self) -> India:
        if not self.rates_per_100k:
            if self.us_reference_per_100k:
                raise ValueError("india us_reference_per_100k given without rates_per_100k")
            return self
        if self.source is None or self.year is None:
            raise ValueError("india rates need a source and a year")
        tables = {"rates_per_100k": self.rates_per_100k}
        if self.us_reference_per_100k:
            tables["us_reference_per_100k"] = self.us_reference_per_100k
        for name, table in tables.items():
            for sex in ("male", "female"):
                bands = table.get(sex, {})
                if tuple(bands) != AGE_BANDS or min(bands.values()) <= 0:
                    raise ValueError(f"india {name} for {sex} must give {AGE_BANDS}, all positive")
        return self

    @property
    def ready(self) -> bool:
        return bool(self.rates_per_100k)


class SurvivalConfig(_Strict):
    follow_up_end: str
    download: Download
    population: Population
    outcomes: dict[str, Outcome]
    steps_per_year: int = Field(ge=1)
    horizons_years: tuple[float, ...]
    feature_sets: dict[str, tuple[str, ...]]
    split: Split
    candidates: dict[CandidateName, dict[str, Any]]
    selection: Selection
    calibration: Calibration
    evaluation: Evaluation
    india: India

    @model_validator(mode="after")
    def _consistent(self) -> SurvivalConfig:
        for h in self.horizons_years:
            if abs(h * self.steps_per_year - round(h * self.steps_per_year)) > 1e-9:
                raise ValueError(f"horizon {h} is not a whole number of steps")
        if list(self.horizons_years) != sorted(set(self.horizons_years)):
            raise ValueError("horizons must be increasing")
        for name, cols in self.feature_sets.items():
            unknown = set(cols) - set(FEATURES)
            if unknown:
                raise ValueError(f"feature set {name} has unknown features {sorted(unknown)}")
        if "heart" not in self.outcomes:
            raise ValueError("the primary outcome 'heart' must be configured")
        if set(self.selection.simplicity_order) != set(self.candidates):
            raise ValueError("simplicity_order must list every candidate")
        return self

    @property
    def max_years(self) -> float:
        return self.horizons_years[-1]

    @property
    def steps(self) -> int:
        """Model horizon in steps (e.g. 10 years x 2 = 20 half-years)."""
        return round(self.max_years * self.steps_per_year)

    def step_of(self, years: float) -> int:
        return round(years * self.steps_per_year)


def load_survival_config(settings: Settings) -> SurvivalConfig:
    """Load and validate ``configs/survival.yaml``."""
    return load_yaml_config(settings.project_root / SURVIVAL_CONFIG_FILE, SurvivalConfig)
