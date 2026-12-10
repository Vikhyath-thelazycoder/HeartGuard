"""Cohort contracts (T-14.2): pandera schemas for the two tables and the run manifest.

Ranges and categories come from ``configs/cohort_simulation.yaml``; cross-table checks catch
visits out of order and visits after a person's follow-up ended (event, death or dropout).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandas as pd
import pandera.pandas as pa
from pydantic import BaseModel, ConfigDict, Field

from heartguard.cohort.generate import CLIP, OUTCOMES, RESIDENCES, SEXES, SMOKING
from heartguard.config.cohort_config import CohortConfig
from heartguard.errors import DataValidationError

LABEL = "Simulated cohort ({people:,} people, parameters from published Indian studies)"


def visit_schema(config: CohortConfig) -> pa.DataFrameSchema:
    low, high = config.cohort.baseline_age.value
    years = max(config.cohort.visit_years.value)
    statin_drop = config.transitions.statin_effect_tc_mmol.value
    return pa.DataFrameSchema(
        {
            "person_id": pa.Column(int, pa.Check.ge(0)),
            "visit_year": pa.Column(int, pa.Check.isin(config.cohort.visit_years.value)),
            "age": pa.Column(int, pa.Check.in_range(low, high + years)),
            "sbp": pa.Column(
                float,
                pa.Check.in_range(
                    CLIP["sbp"][0] + config.transitions.hypertension_treatment_effect_mmhg.value,
                    CLIP["sbp"][1],
                ),
            ),
            "total_cholesterol_mmol": pa.Column(
                float, pa.Check.in_range(CLIP["tc"][0] + statin_drop, CLIP["tc"][1])
            ),
            "hdl_mmol": pa.Column(float, pa.Check.in_range(*CLIP["hdl"])),
            "smoking": pa.Column("category", pa.Check.isin(SMOKING)),
            "diabetes": pa.Column(bool),
            "bp_treated": pa.Column(bool),
            "statin": pa.Column(bool),
        },
        strict=True,
        coerce=True,
        unique=["person_id", "visit_year"],
        name="cohort_visits",
    )


def outcome_schema(config: CohortConfig) -> pa.DataFrameSchema:
    low, high = config.cohort.baseline_age.value
    years = max(config.cohort.visit_years.value)
    return pa.DataFrameSchema(
        {
            "person_id": pa.Column(int, pa.Check.ge(0), unique=True),
            "source": pa.Column(str, pa.Check.eq(config.cohort.dataset_source)),
            "sex": pa.Column("category", pa.Check.isin(SEXES)),
            "residence": pa.Column("category", pa.Check.isin(RESIDENCES)),
            "baseline_age": pa.Column(int, pa.Check.in_range(low, high)),
            "outcome": pa.Column("category", pa.Check.isin(OUTCOMES)),
            "time_years": pa.Column(float, pa.Check.in_range(0, years)),
        },
        strict=True,
        coerce=True,
        name="cohort_outcomes",
    )


def validate_cohort(
    visits: pd.DataFrame, outcomes: pd.DataFrame, config: CohortConfig
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate both tables and their links.

    Raises:
        DataValidationError: with the first failing checks (no values are logged).
    """
    try:
        visits = visit_schema(config).validate(visits, lazy=True)
        outcomes = outcome_schema(config).validate(outcomes, lazy=True)
    except pa.errors.SchemaErrors as exc:
        failed = exc.failure_cases[["schema_context", "column", "check"]].drop_duplicates()
        raise DataValidationError(f"cohort schema failed:\n{failed.head(10).to_string()}") from None
    linked = visits.merge(
        outcomes[["person_id", "baseline_age", "time_years"]], on="person_id", how="left"
    )
    problems = {
        "visit for an unknown person": linked.baseline_age.isna(),
        "visit age differs from baseline age + visit year": linked.age
        != linked.baseline_age + linked.visit_year,
        "visit after follow-up ended (event, death or dropout)": linked.visit_year
        > linked.time_years,
    }
    missing = ~outcomes.person_id.isin(visits.person_id[visits.visit_year == 0])
    problems_found = [
        f"{name}: {int(mask.sum())} rows" for name, mask in problems.items() if mask.any()
    ]
    if missing.any():
        problems_found.append(f"person without a baseline visit: {int(missing.sum())}")
    dropout_times = outcomes.time_years[outcomes.outcome == "dropout"]
    if (dropout_times != dropout_times.round()).any():
        problems_found.append("dropout not at a whole year")
    if problems_found:
        raise DataValidationError("cohort links failed: " + "; ".join(problems_found))
    return visits, outcomes


class CohortFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rows: int = Field(ge=0)
    sha256: str


class CohortManifest(BaseModel):
    """``manifest.json`` next to a generated cohort (no individual values)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    manifest_version: Literal[1] = 1
    name: str
    label: str
    dataset_source: str
    sample: bool  # True when the size was overridden (tests, pilots); never used for results
    people: int
    seed: int
    config_sha256: str
    evidence_sha256: dict[str, str]
    corr_scale: float
    mi_share_shift: float
    hazard_levels: dict[str, dict[str, float]]
    lipid_cuts: dict[str, list[float]]
    outcome_counts: dict[str, int]
    files: dict[str, CohortFile]
    generated_at: datetime
    elapsed_seconds: float
    peak_rss_bytes: int
