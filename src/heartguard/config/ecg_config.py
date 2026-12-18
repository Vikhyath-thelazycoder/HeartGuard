"""Contract for ``configs/ecg.yaml`` (P20 ECG irregular-rhythm model, PhysioNet data)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

ECG_CONFIG_FILE = Path("configs") / "ecg.yaml"
CLASSES = ("N", "A", "O", "~")
SPLITS = ("train", "validation", "test")
CandidateName = Literal["xgboost", "cnn"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Project(_Strict):
    project: str
    files: list[str] = Field(default_factory=list)
    records: list[str] = Field(default_factory=list)


class Download(_Strict):
    physionet: str
    cinc2017: Project
    mitdb: Project
    afdb: Project


class Signal(_Strict):
    fs: int = Field(ge=100, le=1000)
    seconds: int = Field(ge=10, le=120)
    min_seconds: int = Field(ge=5)
    bandpass_hz: tuple[float, float]
    bandpass_order: int = Field(ge=1, le=4)
    integrate_seconds: float = Field(gt=0, lt=0.5)
    refractory_seconds: float = Field(gt=0.15, lt=0.6)
    threshold: float = Field(gt=0, lt=1)
    min_beats: int = Field(ge=3)

    @model_validator(mode="after")
    def _valid(self) -> Signal:
        lo, hi = self.bandpass_hz
        if not 0 < lo < hi < self.fs / 2:
            raise ValueError("bandpass must satisfy 0 < low < high < fs/2")
        if self.min_seconds > self.seconds:
            raise ValueError("min_seconds must not exceed seconds")
        return self

    @property
    def samples(self) -> int:
        return self.fs * self.seconds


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
    metric: Literal["challenge_f1"]


class Evaluation(_Strict):
    bootstrap: int = Field(ge=10)
    seed: int


class EcgConfig(_Strict):
    download: Download
    signal: Signal
    classes: tuple[str, ...]
    class_names: dict[str, str]
    split: Split
    candidates: dict[CandidateName, dict[str, Any]]
    selection: Selection
    published_baseline_f1: float = Field(gt=0, lt=1)
    evaluation: Evaluation

    @model_validator(mode="after")
    def _consistent(self) -> EcgConfig:
        if self.classes != CLASSES:
            raise ValueError(f"classes must be {CLASSES} (the PhysioNet 2017 labels)")
        if set(self.class_names) != set(CLASSES):
            raise ValueError("class_names must name every class")
        return self


def load_ecg_config(settings: Settings) -> EcgConfig:
    """Load and validate ``configs/ecg.yaml``."""
    return load_yaml_config(settings.project_root / ECG_CONFIG_FILE, EcgConfig)
