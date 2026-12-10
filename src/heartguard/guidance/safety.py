"""Medical-safety copy and the banned-wording scanner (T-8.1, docs/15).

All safety texts (emergency panel, disclaimers, check-up message) come from
``configs/safety.yaml``. The scanner checks user-visible text against the banned
patterns; it is used by tests over the website, configs and API messages.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from heartguard.config.settings import Settings, load_yaml_config

SAFETY_FILE = Path("configs") / "safety.yaml"
_EXCERPT_CHARS = 40


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EmergencyCopy(_Strict):
    title: str
    message: str = Field(pattern=r"\{number\}")
    source_ref: str


class Disclaimers(_Strict):
    site: str
    estimate: str
    medicine: str
    privacy: str
    what_if: tuple[str, ...] = Field(min_length=5, max_length=5)


class CheckupNudge(_Strict):
    higher_from_percent: int = Field(ge=1, le=100)
    higher: str
    lower: str


class SafetyConfig(_Strict):
    """Contents of ``configs/safety.yaml``."""

    model_config = ConfigDict(extra="forbid", frozen=True, ignored_types=(cached_property,))

    schema_version: Literal[1]
    banned_patterns: tuple[str, ...] = Field(min_length=1)
    exemptions: tuple[str, ...] = ()
    emergency: EmergencyCopy
    disclaimers: Disclaimers
    checkup_nudge: CheckupNudge

    @field_validator("banned_patterns")
    @classmethod
    def _compiles(cls, patterns: tuple[str, ...]) -> tuple[str, ...]:
        for pattern in patterns:
            re.compile(pattern, re.IGNORECASE)
        return patterns

    @cached_property
    def compiled(self) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(p, re.IGNORECASE) for p in self.banned_patterns)


@dataclass(frozen=True)
class Finding:
    """One banned-wording match."""

    pattern: str
    excerpt: str
    location: str = ""


def load_safety_config(settings: Settings) -> SafetyConfig:
    """Load and validate ``configs/safety.yaml``."""
    return load_yaml_config(settings.project_root / SAFETY_FILE, SafetyConfig)


def scan_text(text: str, config: SafetyConfig, location: str = "") -> list[Finding]:
    """Return banned-pattern matches in ``text`` (exempt phrases are ignored)."""
    cleaned = text
    for phrase in config.exemptions:
        cleaned = re.sub(re.escape(phrase), " ", cleaned, flags=re.IGNORECASE)
    findings = []
    for pattern in config.compiled:
        for match in pattern.finditer(cleaned):
            start = max(0, match.start() - _EXCERPT_CHARS)
            excerpt = cleaned[start : match.end() + _EXCERPT_CHARS].replace("\n", " ")
            findings.append(Finding(pattern.pattern, excerpt.strip(), location))
    return findings


def scan_files(paths: Iterable[Path], config: SafetyConfig) -> list[Finding]:
    """Scan files line by line; locations are ``path:line``."""
    findings: list[Finding] = []
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            findings.extend(scan_text(line, config, f"{path}:{number}"))
    return findings


def emergency_message(config: SafetyConfig, number: str) -> str:
    """Emergency panel text with the configured emergency number."""
    return config.emergency.message.format(number=number).strip()


def checkup_message(
    config: SafetyConfig, risk_percent: int | None
) -> tuple[Literal["higher", "lower"], str]:
    """D-26 check-up message: ``("higher"|"lower", text)``; no estimate -> lower wording."""
    nudge = config.checkup_nudge
    if risk_percent is not None and risk_percent >= nudge.higher_from_percent:
        return "higher", nudge.higher.strip()
    return "lower", nudge.lower.strip()
