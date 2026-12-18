"""Contract for ``configs/cohort_simulation.yaml`` (simulated cohort, T-13.3; docs/26 §8).

Every parameter carries ``source`` and ``level`` (V verified, S summary only, A assumption,
D design choice; docs/27). Tables are read from ``docs/evidence`` and pinned by SHA-256 so a
parameter cannot change without the config changing too. Owner rules (D-050): at least
10 lakh people and a men-majority sex ratio.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from heartguard.config.settings import Settings, load_yaml_config
from heartguard.errors import ConfigError

COHORT_CONFIG_FILE = Path("configs") / "cohort_simulation.yaml"
MIN_COHORT_SIZE = 1_000_000  # D-050
Level = Literal["V", "S", "A", "D"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Param(_StrictModel):
    """A value with the evidence behind it."""

    value: Any
    source: str = Field(min_length=3)
    level: Level


class TableRef(_StrictModel):
    """A parameter read from a pinned evidence table (``key`` is a dotted path)."""

    table: str
    key: str = Field(min_length=1)
    source: str = Field(min_length=3)
    level: Level


class TableSpec(_StrictModel):
    file: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: str = Field(min_length=3)
    level: Level


def _shares(param: Param, keys: set[str]) -> dict[str, float]:
    value = param.value
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError(f"expected shares for {sorted(keys)}")
    if any(not 0 < v < 1 for v in value.values()) or abs(sum(value.values()) - 1) > 1e-9:
        raise ValueError("shares must be between 0 and 1 and sum to 1")
    return value


class CohortSection(_StrictModel):
    dataset_source: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    size: Param
    sex_share: Param
    baseline_age: Param
    age_distribution: Param
    residence_share: Param
    visit_years: Param
    step_years: Param
    seed: Param
    chunk_people: Param

    @model_validator(mode="after")
    def _owner_rules(self) -> CohortSection:
        if not isinstance(self.size.value, int) or self.size.value < MIN_COHORT_SIZE:
            raise ValueError(f"size must be at least {MIN_COHORT_SIZE:,} (D-050)")
        if _shares(self.sex_share, {"male", "female"})["male"] <= 0.5:
            raise ValueError("men must be the majority (D-050)")
        _shares(self.residence_share, {"rural", "urban"})
        low, high = self.baseline_age.value
        if not 18 <= low < high <= 100:
            raise ValueError("baseline_age must be [low, high] within 18-100")
        visits = list(self.visit_years.value)
        if visits != sorted(set(visits)) or visits[0] != 0:
            raise ValueError("visit_years must start at 0 and increase")
        return self


class BaselineSection(_StrictModel):
    sbp_mean_by_age_sex: TableRef
    sbp_sd: Param
    tc_mean_by_age_sex: TableRef
    tc_sd: Param
    tc_urban_minus_rural: Param
    hdl_mean_by_age_sex: TableRef
    hdl_sd: Param
    current_smoking: Param
    diabetes_prevalence_30_74: Param
    diabetes_odds_ratio_per_10y: Param
    hypertension_cascade_by_age_sex: TableRef


class CorrelationSection(_StrictModel):
    value: dict[str, float]
    source: str = Field(min_length=3)
    level: Level
    sensitivity_scale: Param

    def matrix(self, scale: float = 1.0) -> tuple[tuple[str, ...], np.ndarray]:
        """Correlation matrix over the variables named in the ``a_b`` keys."""
        names = tuple(dict.fromkeys(n for key in self.value for n in key.split("_", 1)))
        m = np.eye(len(names))
        for key, r in self.value.items():
            a, b = key.split("_", 1)
            i, j = names.index(a), names.index(b)
            m[i, j] = m[j, i] = r * scale
        return names, m

    @model_validator(mode="after")
    def _valid(self) -> CorrelationSection:
        if any("_" not in key for key in self.value):
            raise ValueError("correlation keys must be '<a>_<b>'")
        if any(not -1 < r < 1 for r in self.value.values()):
            raise ValueError("correlations must be between -1 and 1")
        for scale in self.sensitivity_scale.value:
            _, m = self.matrix(scale)
            if np.linalg.eigvalsh(m).min() <= 0:
                raise ValueError(f"correlation matrix is not positive definite at scale {scale}")
        return self


class TransitionSection(_StrictModel):
    sbp_follows_age_curve: Param
    sbp_random_walk_sd: Param
    lipids_random_walk_sd: Param
    hypertension_treatment_effect_mmhg: Param
    smoking_quit_per_year: Param
    smoking_start_per_year: Param
    diabetes_incidence_per_1000py: Param
    diabetes_incidence_under_45_factor: Param
    statin_primary_use: Param
    statin_threshold_tc_mmol: Param
    statin_effect_tc_mmol: Param


class EventSection(_StrictModel):
    age_shape: Param
    target_incidence_per_1000py: Param
    mi_share_of_first_events: Param
    relative_risk_mi: Param
    relative_risk_stroke: Param
    lipid_marker: Param
    lipid_grading: Param

    @model_validator(mode="after")
    def _positive(self) -> EventSection:
        for param in (self.relative_risk_mi, self.relative_risk_stroke):
            if any(v <= 0 for v in param.value.values()):
                raise ValueError("relative risks must be positive")
        if any(not 0 < v < 1 for v in self.mi_share_of_first_events.value.values()):
            raise ValueError("mi_share_of_first_events must be between 0 and 1")
        return self


class CompetingSection(_StrictModel):
    non_cvd_death: TableRef
    cvd_share_of_deaths_30_69: Param
    cvd_share_of_deaths_70_plus: Param
    dropout_year_1: Param
    dropout_per_year_after: Param
    dropout_urban_men_under_45_factor: Param


class ValidationSection(_StrictModel):
    relative_tolerance: Param
    targets: Param


class CohortConfig(_StrictModel):
    schema_version: Literal[1]
    tables: dict[str, TableSpec]
    cohort: CohortSection
    baseline: BaselineSection
    correlations: CorrelationSection
    transitions: TransitionSection
    events: EventSection
    competing: CompetingSection
    validation: ValidationSection

    def table_refs(self) -> list[tuple[str, TableRef]]:
        sections = {"baseline": self.baseline, "competing": self.competing}
        return [
            (f"{name}.{field}", value)
            for name, section in sections.items()
            for field, value in section
            if isinstance(value, TableRef)
        ]

    @model_validator(mode="after")
    def _refs(self) -> CohortConfig:
        for where, ref in self.table_refs():
            if ref.table not in self.tables:
                raise ValueError(f"{where} names unknown table '{ref.table}'")
        return self


def _lookup(data: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(data, dict) or part not in data:
            raise KeyError(dotted)
        data = data[part]
    return data


def load_table(settings: Settings, spec: TableSpec) -> dict[str, Any]:
    """Read an evidence table after checking its SHA-256.

    Raises:
        ConfigError: if the file is missing or its checksum differs from the config.
    """
    path = settings.project_root / spec.file
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise ConfigError(f"Evidence table not found: {spec.file}") from None
    if hashlib.sha256(raw).hexdigest() != spec.sha256:
        raise ConfigError(f"Evidence table changed since the config was written: {spec.file}")
    data: dict[str, Any] = json.loads(raw)
    return data


def resolve(settings: Settings, config: CohortConfig, ref: TableRef) -> Any:
    """The values a table reference points to (``values`` level when present)."""
    entry = _lookup(load_table(settings, config.tables[ref.table]), ref.key.split(".")[0])
    rest = ref.key.split(".")[1:]
    if isinstance(entry, dict) and "values" in entry:
        entry = entry["values"]
    for field in rest:  # e.g. cholesterol.tc -> {sex: {age: tc}}
        entry = {sex: {age: row[field] for age, row in rows.items()} for sex, rows in entry.items()}
    return entry


def load_cohort_config(settings: Settings) -> CohortConfig:
    """Load ``configs/cohort_simulation.yaml`` and check every evidence table it uses.

    Raises:
        ConfigError: on invalid values, a missing source, or a changed evidence table.
    """
    config = load_yaml_config(settings.project_root / COHORT_CONFIG_FILE, CohortConfig)
    for where, ref in config.table_refs():
        try:
            resolve(settings, config, ref)
        except (KeyError, TypeError):
            raise ConfigError(f"{where}: key '{ref.key}' not found in {ref.table}") from None
    return config
