"""Provenance manifests written next to raw files and interim extracts (docs/04 §3).

Manifests hold file facts and aggregate counts only — never survey values.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceRecord(_Manifest):
    """``SOURCE.json``: what was registered, from where, and its checksum."""

    manifest_version: Literal[1] = 1
    source_id: str
    source_name: str
    publisher: str
    source_url: str
    data_year: str
    license_terms: str | None
    original_filename: str
    archive_member: str
    format: str
    bytes: int = Field(ge=0)
    sha256: str
    registered_at: datetime


class CountCheck(_Manifest):
    """Measured record count against the published count."""

    expected: int
    expected_source: str
    measured: int
    status: Literal["match", "mismatch", "mismatch_approved"]
    approval_note: str | None = None


class ExtractManifest(_Manifest):
    """``<stem>.json`` next to an interim Parquet extract."""

    manifest_version: Literal[1] = 1
    source_id: str
    source_sha256: str
    feature_schema_version: int
    respondent_file: str
    columns: dict[str, str]
    """Canonical column name -> raw variable name, in file order."""
    output_file: str
    output_sha256: str
    row_count: int
    count_check: CountCheck
    key_unique: bool
    duplicate_key_rows: int
    target_value_counts: dict[str, int]
    """Raw target codes -> row counts; ``"missing"`` for empty values."""
    interview_result_counts: dict[str, int]
    peak_rss_bytes: int
    elapsed_seconds: float
    extracted_at: datetime
