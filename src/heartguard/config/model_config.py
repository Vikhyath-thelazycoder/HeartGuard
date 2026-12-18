"""Contract for ``configs/model_config.yaml`` (splits, selection, candidates; docs/05)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

MODEL_CONFIG_FILE = Path("configs") / "model_config.yaml"
SPLITS = ("train", "validation", "calibration", "test")
CandidateName = Literal["logistic_regression", "random_forest", "xgboost"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SplitConfig(_StrictModel):
    seed: int
    fractions: dict[str, float]
    stratify_by: tuple[str, ...]
    min_positives_per_split: int = Field(gt=0)

    @model_validator(mode="after")
    def _valid(self) -> SplitConfig:
        if tuple(self.fractions) != SPLITS:
            raise ValueError(f"fractions must list {SPLITS} in that order")
        if abs(sum(self.fractions.values()) - 1.0) > 1e-9 or min(self.fractions.values()) <= 0:
            raise ValueError("fractions must be positive and sum to 1")
        return self


class HeldoutStatesConfig(_StrictModel):
    fraction: float = Field(gt=0, lt=1)
    seed: int
    regions: dict[str, tuple[int, ...]]

    @model_validator(mode="after")
    def _disjoint(self) -> HeldoutStatesConfig:
        codes = [code for states in self.regions.values() for code in states]
        if len(codes) != len(set(codes)):
            raise ValueError("a state code appears in more than one region")
        return self


class SelectionConfig(_StrictModel):
    cv_folds: int = Field(ge=2)
    tuning_folds: int = Field(ge=2)
    metric: Literal["log_loss"]
    tie_break_relative: float = Field(ge=0)
    simplicity_order: tuple[CandidateName, ...]
    tuning_subsample_rows: int = Field(gt=0)
    seed: int


class CandidateSpec(_StrictModel):
    scale_numeric: bool
    grid: dict[str, list[Any]] = Field(default_factory=dict)
    n_iter: int | None = Field(default=None, gt=0)
    space: dict[str, Any] = Field(default_factory=dict)
    fixed: dict[str, Any] = Field(default_factory=dict)


class SelectedModel(_StrictModel):
    name: CandidateName
    params: dict[str, Any]
    run_id: str
    cv_log_loss: float
    reason: str


class ModelConfig(_StrictModel):
    schema_version: Literal[1]
    split: SplitConfig
    heldout_states: HeldoutStatesConfig
    selection: SelectionConfig
    candidates: dict[CandidateName, CandidateSpec]
    selected_model: SelectedModel | None = None


def load_model_config(settings: Settings) -> ModelConfig:
    """Load and validate ``configs/model_config.yaml``."""
    return load_yaml_config(settings.project_root / MODEL_CONFIG_FILE, ModelConfig)
