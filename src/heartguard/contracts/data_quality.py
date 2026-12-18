"""Records written by cleaning, the leakage audit and the data-quality report (P3).

Like the provenance manifests, these hold counts and summary statistics only — never
an individual respondent's values.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ValueCleaningCount(_Record):
    """How many values of one field were set to missing (or flagged) for one reason."""

    field: str
    respondent_file: str
    reason: str
    """A documented code reason (e.g. ``refused``), ``implausible``, ``bp_inconsistent``,
    ``unlinked`` or ``top_coded`` (kept, only counted)."""
    count: int = Field(ge=0)


class LinkResult(_Record):
    source_id: str
    into: str
    status: Literal["linked", "not_available"]
    rows_in_target: int = Field(ge=0)
    rows_matched: int = Field(ge=0)


class CleaningManifest(_Record):
    """``data/processed/cleaning_manifest.json``: what cleaning did and why (AC-DQ-03/04)."""

    manifest_version: Literal[1] = 1
    feature_schema_version: int
    input_sha256: dict[str, str]
    """Source id -> SHA-256 of the interim extract that was cleaned."""
    input_rows: dict[str, int]
    """Respondent file -> rows read."""
    exclusions: dict[str, int]
    """Exclusion reason -> rows removed (every removed row has exactly one reason)."""
    exclusions_by_file: dict[str, dict[str, int]]
    retained_rows: int = Field(ge=0)
    retained_by_file: dict[str, int]
    target_counts: dict[str, int]
    """``positive`` / ``negative`` counts among retained rows."""
    value_cleaning: tuple[ValueCleaningCount, ...]
    links: tuple[LinkResult, ...]
    model_features: tuple[str, ...]
    output_file: str
    output_sha256: str
    exclusions_file: str
    created_at: datetime

    @property
    def input_total(self) -> int:
        return sum(self.input_rows.values())


class LeakageCheck(_Record):
    id: str
    """L1-L7 (docs/04 §6)."""
    title: str
    kind: Literal["automated", "manual"]
    status: Literal["pass", "fail", "warn", "pending"]
    detail: str


class FeatureAuc(_Record):
    feature: str
    auc: float | None
    """Single-feature ROC-AUC on labelled rows (direction-free: max(auc, 1 - auc))."""
    rows_used: int


class LeakageAudit(_Record):
    """``reports/data_quality/leakage_audit.json``."""

    audit_version: Literal[1] = 1
    feature_schema_version: int
    checks: tuple[LeakageCheck, ...]
    single_feature_auc: tuple[FeatureAuc, ...]
    reverse_causation_notes: dict[str, str]
    created_at: datetime

    @property
    def blocking_failures(self) -> tuple[LeakageCheck, ...]:
        return tuple(check for check in self.checks if check.status == "fail")


class ColumnProfile(_Record):
    """Summary of one cleaned column within one group (women, men or all)."""

    column: str
    kind: Literal["numeric", "binary", "category"]
    rows: int
    missing: int
    missing_pct: float
    mean: float | None = None
    std: float | None = None
    p1: float | None = None
    median: float | None = None
    p99: float | None = None
    share_yes: float | None = None
    categories: dict[str, int] | None = None


class TargetDistribution(_Record):
    group: str
    positive: int
    negative: int
    positive_pct: float
    weighted_positive_pct: float


class CountRow(_Record):
    stage: str
    women: int
    men: int
    total: int


class DataQualityReport(_Record):
    """``reports/data_quality/data_quality.json`` (FR-DQ-01), rendered by the Model & Data page."""

    report_version: Literal[1] = 1
    dataset_version: str
    feature_schema_version: int
    feature_schema_status: str
    sources: tuple[dict[str, str | int], ...]
    counts: tuple[CountRow, ...]
    usable_labelled_records: int
    record_count_rule: str
    exclusions: dict[str, int]
    value_cleaning: tuple[ValueCleaningCount, ...]
    links: tuple[LinkResult, ...]
    target: tuple[TargetDistribution, ...]
    model_features: tuple[str, ...]
    profiles: dict[str, tuple[ColumnProfile, ...]]
    """Group (``all``, ``women``, ``men``) -> column profiles."""
    warnings: tuple[str, ...]
    leakage: LeakageAudit
    limitations: tuple[str, ...]
    created_at: datetime
