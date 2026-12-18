"""Curated guidance references and topic cards (T-8.2/T-8.3, docs/15 §6).

Content is static and identical for every user; it is never generated or tailored
to a result (D-18). Each topic cites references that were opened and checked.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config

GUIDANCE_FILE = Path("configs") / "guidance_references.yaml"
_DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Reference(_Strict):
    """One checked source page (docs/15 §6.1)."""

    ref_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    organisation: str
    title: str
    url: str = Field(pattern=r"^https://")
    publication_or_review_date: str = Field(pattern=rf"{_DATE_PATTERN[:-1]}|^not stated$")
    last_checked: str = Field(pattern=_DATE_PATTERN)
    topic: str
    intended_use: str
    limitations: str

    @property
    def last_checked_date(self) -> date:
        return date.fromisoformat(self.last_checked)


class Topic(_Strict):
    """One guidance card."""

    topic_id: str
    title: str
    summary: str
    references: tuple[str, ...] = Field(min_length=1)


class GuidanceConfig(_Strict):
    """Contents of ``configs/guidance_references.yaml``."""

    schema_version: Literal[1]
    staleness_months: int = Field(gt=0)
    references: tuple[Reference, ...] = Field(min_length=1)
    topics: tuple[Topic, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> GuidanceConfig:
        ids = [ref.ref_id for ref in self.references]
        if len(set(ids)) != len(ids):
            raise ValueError("ref_id values must be unique")
        for topic in self.topics:
            missing = set(topic.references) - set(ids)
            if missing:
                raise ValueError(f"topic {topic.topic_id} cites unknown references")
        return self

    def reference(self, ref_id: str) -> Reference:
        return next(ref for ref in self.references if ref.ref_id == ref_id)


def load_guidance(settings: Settings) -> GuidanceConfig:
    """Load and validate ``configs/guidance_references.yaml``."""
    return load_yaml_config(settings.project_root / GUIDANCE_FILE, GuidanceConfig)


def stale_references(config: GuidanceConfig, today: date) -> list[Reference]:
    """References whose last check is older than the configured number of months."""
    months = config.staleness_months
    stale = []
    for ref in config.references:
        checked = ref.last_checked_date
        age_months = (today.year - checked.year) * 12 + (today.month - checked.month)
        if age_months > months or (age_months == months and today.day > checked.day):
            stale.append(ref)
    return stale
