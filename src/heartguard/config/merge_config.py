"""Contract for ``configs/merged_dataset.yaml`` (multi-dataset merge, T-14.6; D-051)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

MERGE_CONFIG_FILE = Path("configs") / "merged_dataset.yaml"
_ID = r"^[a-z][a-z0-9_]*$"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CanonicalColumn(_StrictModel):
    kind: Literal["text", "number", "yes_no", "category"]
    levels: tuple[str, ...] | None = None

    @model_validator(mode="after")
    def _levels(self) -> CanonicalColumn:
        if (self.kind == "category") != (self.levels is not None):
            raise ValueError("levels are required for, and only for, category columns")
        return self


class ColumnSource(_StrictModel):
    from_: str = Field(alias="from", min_length=1)
    map: dict[Any, Any] | None = None


class Join(_StrictModel):
    file: str
    key: str  # not "on": YAML reads a bare on as true


class MergeSource(_StrictModel):
    id: str = Field(pattern=_ID)
    kind: Literal["survey", "simulated"]
    description: str = Field(min_length=3)
    file: str
    join: Join | None = None
    filter: dict[str, Any] = Field(default_factory=dict)
    columns: dict[str, ColumnSource]


class MergeConfig(_StrictModel):
    schema_version: Literal[1]
    output: str
    columns: dict[str, CanonicalColumn]
    sources: tuple[MergeSource, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> MergeConfig:
        ids = [s.id for s in self.sources]
        if len(ids) != len(set(ids)):
            raise ValueError("source ids must be unique")
        if "record_id" not in self.columns:
            raise ValueError("columns must include record_id")
        for source in self.sources:
            unknown = set(source.columns) - set(self.columns)
            if unknown:
                raise ValueError(f"{source.id}: unknown canonical columns {sorted(unknown)}")
            if "record_id" not in source.columns:
                raise ValueError(f"{source.id}: record_id must be mapped")
        return self


def load_merge_config(settings: Settings) -> MergeConfig:
    """Load and validate ``configs/merged_dataset.yaml``."""
    return load_yaml_config(settings.project_root / MERGE_CONFIG_FILE, MergeConfig)
