"""Contract for ``configs/cohort_model.yaml`` (10-year models on the simulated cohort, P15)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

COHORT_MODEL_CONFIG_FILE = Path("configs") / "cohort_model.yaml"
SPLITS = ("train", "validation", "calibration", "test")
CandidateName = Literal["dummy", "cox", "discrete_logistic", "discrete_xgboost"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FeatureSpec(_StrictModel):
    from_: str = Field(alias="from", min_length=1)
    equals: str | None = None  # binary feature: column == value


class SplitSpec(_StrictModel):
    seed: int
    fractions: dict[str, float]
    stratify_on: tuple[str, ...]

    @model_validator(mode="after")
    def _valid(self) -> SplitSpec:
        if tuple(self.fractions) != SPLITS:
            raise ValueError(f"fractions must list {SPLITS} in that order")
        if abs(sum(self.fractions.values()) - 1) > 1e-9 or min(self.fractions.values()) <= 0:
            raise ValueError("fractions must be positive and sum to 1")
        return self


class SelectionSpec(_StrictModel):
    split: Literal["validation"]
    metric: Literal["integrated_brier"]
    tie_break_relative: float = Field(ge=0)
    simplicity_order: tuple[CandidateName, ...]


class CalibrationSpec(_StrictModel):
    split: Literal["calibration"]
    method: Literal["logistic_recalibration"]
    apply_if_slope_outside: tuple[float, float]
    apply_if_oe_outside: tuple[float, float]


class EvaluationSpec(_StrictModel):
    bootstrap: int = Field(ge=10)
    seed: int
    true_risk_paths: int = Field(ge=2)
    deciles: int = Field(ge=5)
    illustrative_thresholds: tuple[float, ...]
    shap_sample: int = Field(gt=0)


class CohortModelConfig(_StrictModel):
    schema_version: Literal[1]
    cohort: str = Field(pattern=r"^[a-z0-9_]+$")
    horizon_years: int = Field(ge=1)
    landmarks: tuple[int, ...] = (0,)
    features: dict[str, FeatureSpec] = Field(min_length=1)
    split: SplitSpec
    candidates: dict[CandidateName, dict[str, Any]]
    selection: SelectionSpec
    calibration: CalibrationSpec
    evaluation: EvaluationSpec

    @model_validator(mode="after")
    def _known(self) -> CohortModelConfig:
        if 0 not in self.landmarks or any(
            not 0 <= lm < self.horizon_years for lm in self.landmarks
        ):
            raise ValueError("landmarks must include 0 and lie before the horizon")
        missing = set(self.selection.simplicity_order) - set(self.candidates)
        if missing:
            raise ValueError(f"simplicity_order names unknown candidates {sorted(missing)}")
        return self


def load_cohort_model_config(settings: Settings) -> CohortModelConfig:
    """Load and validate ``configs/cohort_model.yaml``."""
    return load_yaml_config(settings.project_root / COHORT_MODEL_CONFIG_FILE, CohortModelConfig)
