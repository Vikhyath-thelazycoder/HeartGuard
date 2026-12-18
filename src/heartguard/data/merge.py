"""Multi-dataset merge (T-14.6, D-051): every configured source into one source-tagged table.

Nothing here names a dataset: sources, files, column mappings, value maps and filters all come
from ``configs/merged_dataset.yaml``. Each row carries ``source`` and ``source_kind`` so results
can always be split by source and simulated people are never mistaken for survey respondents.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict

from heartguard.config.merge_config import (
    MERGE_CONFIG_FILE,
    CanonicalColumn,
    MergeConfig,
    MergeSource,
)
from heartguard.config.settings import Settings
from heartguard.errors import DataValidationError

SOURCE_COLUMNS = ("source", "source_kind")


class SourceCount(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: str
    rows: int
    input_sha256: dict[str, str]


class MergeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    manifest_version: int = 1
    output: str
    rows: int
    output_sha256: str
    config_sha256: str
    sources: dict[str, SourceCount]
    merged_at: datetime


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _read(settings: Settings, relative: str) -> pd.DataFrame:
    path = settings.data_dir / relative
    if not path.is_file():
        raise DataValidationError(f"merge input not found: data/{relative}")
    return pd.read_parquet(path)


def _convert(
    values: pd.Series, column: CanonicalColumn, mapping: dict[Any, Any] | None
) -> pd.Series:
    if mapping is not None:
        present = values.dropna()
        unmapped = set(present[~present.isin(list(mapping))].astype(str))
        if unmapped:  # never turn an unknown code into a silent missing value
            raise DataValidationError(f"values with no mapping: {sorted(unmapped)[:5]}")
        values = values.astype(object).map(lambda v: mapping.get(v) if pd.notna(v) else None)
    if column.kind == "number":
        return pd.to_numeric(values, errors="raise").astype("Float64")
    if column.kind == "yes_no":
        return values.astype("boolean")
    if column.kind == "category":
        levels = list(column.levels or ())
        bad = set(values.dropna().astype(str)) - set(levels)
        if bad:
            raise DataValidationError(f"values outside {levels}: {sorted(bad)[:5]}")
        return pd.Categorical(values.astype(object).where(values.notna(), None), categories=levels)
    return values.astype("string")


def source_frame(settings: Settings, config: MergeConfig, source: MergeSource) -> pd.DataFrame:
    """One source mapped onto the canonical columns (absent columns stay empty)."""
    frame = _read(settings, source.file)
    if source.join is not None:
        frame = frame.merge(_read(settings, source.join.file), on=source.join.key, how="left")
    for field, value in source.filter.items():
        frame = frame[frame[field] == value]
    out: dict[str, Any] = {}
    for name, column in config.columns.items():
        spec = source.columns.get(name)
        if spec is None:
            out[name] = _convert(pd.Series([None] * len(frame), dtype=object), column, None)
            continue
        if spec.from_ not in frame.columns:
            raise DataValidationError(f"{source.id}: column '{spec.from_}' not in {source.file}")
        try:
            out[name] = _convert(frame[spec.from_].reset_index(drop=True), column, spec.map)
        except (DataValidationError, ValueError, TypeError) as exc:
            raise DataValidationError(f"{source.id}.{name}: {exc}") from None
    result = pd.DataFrame(out)
    result.insert(0, "source_kind", source.kind)
    result.insert(0, "source", source.id)
    return result


def merge_sources(settings: Settings, config: MergeConfig) -> MergeManifest:
    """Merge every configured source and write the table and its manifest under data/."""
    frames, counts = [], {}
    for source in config.sources:
        frame = source_frame(settings, config, source)
        files = [source.file] + ([source.join.file] if source.join else [])
        counts[source.id] = SourceCount(
            kind=source.kind,
            rows=len(frame),
            input_sha256={f: _sha256(settings.data_dir / f) for f in files},
        )
        frames.append(frame)
    merged = pd.concat(frames, ignore_index=True)
    for name in SOURCE_COLUMNS:
        merged[name] = merged[name].astype("category")
    if merged.duplicated(["source", "record_id"]).any():
        raise DataValidationError("record_id is not unique within a source")
    out = settings.data_dir / config.output
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.to_parquet(out, index=False)
    manifest = MergeManifest(
        output=config.output,
        rows=len(merged),
        output_sha256=_sha256(out),
        config_sha256=_sha256(settings.project_root / MERGE_CONFIG_FILE),
        sources=counts,
        merged_at=datetime.now(UTC),
    )
    out.with_name("manifest.json").write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=1) + "\n", "utf-8"
    )
    return manifest
