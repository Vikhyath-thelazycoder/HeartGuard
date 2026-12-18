"""Register raw survey archives and extract schema columns to Parquet (T-2.3).

Trust boundary: downloaded archives are untrusted input. Registration pins a
SHA-256; extraction re-hashes before reading, refuses oversized or ambiguous
archive members, unpacks under a byte limit, and reads only the columns listed in
``configs/feature_schema.yaml`` (excluded variables are never read). Logs and
manifests carry file facts and aggregate counts only, never survey values.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import logging
import os
import resource
import shutil
import sys
import time
import zipfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel

from heartguard.config.datasets import DatasetSource, DatasetSourcesConfig, FeatureSchema
from heartguard.config.settings import Settings
from heartguard.contracts.manifests import CountCheck, ExtractManifest, SourceRecord
from heartguard.errors import ConfigError, IngestionError, ProvenanceError, SchemaMismatchError

logger = logging.getLogger(__name__)

SOURCE_RECORD_FILE = "SOURCE.json"
RESPONDENT_FILE_COLUMN = "respondent_file"
INTERVIEW_RESULT_FIELD = "interview_result"
MISSING_CODE = "missing"
_HASH_BLOCK_BYTES = 1 << 20


def raw_dir(settings: Settings, source: DatasetSource) -> Path:
    """Directory holding a source's registered archive and ``SOURCE.json``."""
    return settings.data_dir / "raw" / source.dataset / source.id


def interim_dir(settings: Settings) -> Path:
    """Directory holding interim extracts and their manifests."""
    return settings.data_dir / "interim"


def sha256_file(path: Path) -> str:
    """Stream a file through SHA-256."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(_HASH_BLOCK_BYTES):
            digest.update(block)
    return digest.hexdigest()


def _get_source(sources: DatasetSourcesConfig, source_id: str) -> DatasetSource:
    try:
        return sources.get(source_id)
    except KeyError:
        known = ", ".join(source.id for source in sources.sources)
        raise ConfigError(f"Unknown source '{source_id}'; configured: {known}") from None


def _write_json_atomic(path: Path, model: BaseModel) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _find_member(archive: Path, source: DatasetSource, max_bytes: int) -> zipfile.ZipInfo:
    """Return the single archive member matching the source's pattern."""
    try:
        with zipfile.ZipFile(archive) as zf:
            infos = zf.infolist()
    except zipfile.BadZipFile:
        raise ProvenanceError(f"{archive.name} is not a readable zip archive") from None
    pattern = source.member_pattern.upper()
    matches = [
        info
        for info in infos
        if not info.is_dir() and fnmatch.fnmatchcase(Path(info.filename).name.upper(), pattern)
    ]
    if len(matches) != 1:
        raise ProvenanceError(
            f"{archive.name}: expected exactly one member matching {source.member_pattern}, "
            f"found {len(matches)}"
        )
    member = matches[0]
    if member.flag_bits & 0x1:
        raise ProvenanceError(f"{archive.name}: member {member.filename} is encrypted")
    if member.file_size > max_bytes:
        raise IngestionError(
            f"{archive.name}: member {member.filename} declares {member.file_size} bytes, "
            f"above the configured limit of {max_bytes}"
        )
    return member


def _read_source_record(settings: Settings, source: DatasetSource) -> SourceRecord:
    path = raw_dir(settings, source) / SOURCE_RECORD_FILE
    if not path.is_file():
        raise ProvenanceError(f"Source {source.id} is not registered (no {path})")
    try:
        return SourceRecord.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ProvenanceError(f"{path} is not a valid source record") from None


def register_source(
    settings: Settings,
    sources: DatasetSourcesConfig,
    source_id: str,
    archive: Path,
) -> SourceRecord:
    """Checksum a downloaded archive, copy it into ``data/raw`` and write ``SOURCE.json``.

    Registering the same file again is a no-op that returns the existing record.

    Raises:
        ConfigError: unknown source id.
        ProvenanceError: unreadable archive, ambiguous member, checksum mismatch, or
            a different file already registered for this source.
        IngestionError: archive member larger than the configured limit.
    """
    source = _get_source(sources, source_id)
    if not archive.is_file():
        raise ProvenanceError(f"Archive not found: {archive}")
    member = _find_member(archive, source, sources.ingestion.max_uncompressed_bytes)
    digest = sha256_file(archive)
    if source.sha256 is not None and digest != source.sha256:
        raise ProvenanceError(
            f"{archive.name}: SHA-256 does not match the value pinned for {source.id}"
        )

    target_dir = raw_dir(settings, source)
    record_path = target_dir / SOURCE_RECORD_FILE
    if record_path.is_file():
        existing = _read_source_record(settings, source)
        if existing.sha256 == digest:
            logger.info("source %s already registered with this file", source.id)
            return existing
        raise ProvenanceError(
            f"{source.id} is already registered with a different file; "
            f"remove {target_dir} to re-register"
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / archive.name
    tmp = target_dir / f".{archive.name}.tmp"
    shutil.copyfile(archive, tmp)
    if sha256_file(tmp) != digest:
        tmp.unlink()
        raise ProvenanceError(f"{archive.name} changed while it was being copied")
    os.replace(tmp, destination)

    record = SourceRecord(
        source_id=source.id,
        source_name=source.name,
        publisher=source.publisher,
        source_url=source.landing_page,
        data_year=source.data_year,
        license_terms=source.terms,
        original_filename=archive.name,
        archive_member=member.filename,
        format=source.format,
        bytes=destination.stat().st_size,
        sha256=digest,
        registered_at=datetime.now(UTC),
    )
    _write_json_atomic(record_path, record)
    logger.info("registered source %s (%d bytes)", source.id, record.bytes)
    return record


@contextmanager
def _unpacked_member(
    archive: Path, member: zipfile.ZipInfo, work_dir: Path, max_bytes: int, min_free: int
) -> Iterator[Path]:
    """Unpack one member to a temporary file under a hard byte limit; always clean up."""
    work_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(work_dir).free
    if free < member.file_size + min_free:
        raise IngestionError(
            f"Not enough free disk space to unpack {member.filename}: need "
            f"{member.file_size + min_free} bytes, {free} available"
        )
    limit = min(member.file_size, max_bytes)
    target = work_dir / "member.tmp"
    written = 0
    try:
        with zipfile.ZipFile(archive) as zf, zf.open(member) as src, target.open("wb") as dst:
            while block := src.read(_HASH_BLOCK_BYTES):
                written += len(block)
                if written > limit:
                    raise IngestionError(
                        f"{member.filename} expands beyond its declared size; refusing to unpack"
                    )
                dst.write(block)
        yield target
    except zipfile.BadZipFile:
        raise ProvenanceError(f"{archive.name}: member {member.filename} is corrupt") from None
    finally:
        target.unlink(missing_ok=True)
        shutil.rmtree(work_dir, ignore_errors=True)


def _code_counts(series: pd.Series) -> Counter[str]:
    """Count raw codes as strings; integral floats print as integers."""
    counts: Counter[str] = Counter()
    counts[MISSING_CODE] += int(series.isna().sum())
    for value, count in series.dropna().value_counts().items():
        integral = isinstance(value, float) and value.is_integer()
        counts[str(int(value)) if integral else str(value)] += int(count)
    return counts


def _arrow_type(series: pd.Series) -> pa.DataType:
    if pd.api.types.is_numeric_dtype(series):
        return pa.float64()
    return pa.string()


def _peak_rss_bytes() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def _count_check(source: DatasetSource, measured: int) -> CountCheck:
    status: Literal["match", "mismatch", "mismatch_approved"]
    if measured == source.expected_records:
        status = "match"
    elif source.count_mismatch_note:
        status = "mismatch_approved"
    else:
        status = "mismatch"
    return CountCheck(
        expected=source.expected_records,
        expected_source=source.expected_records_source,
        measured=measured,
        status=status,
        approval_note=source.count_mismatch_note,
    )


def extract_source(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    source_id: str,
) -> ExtractManifest:
    """Extract the schema's columns for one registered source into interim Parquet.

    Numeric columns are stored as float64 (Stata integer columns that contain
    missing values arrive as floats in some chunks); text columns as strings.
    Raw codes are kept unchanged; cleaning happens in P3.

    Raises:
        ProvenanceError: source not registered, archive changed since registration,
            or measured row count differs from the published count without approval
            (the extract and manifest are still written, with status ``mismatch``).
        SchemaMismatchError: a schema variable is missing from the file.
        IngestionError: resource limits exceeded.
    """
    started = time.monotonic()
    source = _get_source(sources, source_id)
    record = _read_source_record(settings, source)
    archive = raw_dir(settings, source) / record.original_filename
    if not archive.is_file() or sha256_file(archive) != record.sha256:
        raise ProvenanceError(f"{source.id}: raw archive is missing or changed since registration")
    if source.sha256 is not None and record.sha256 != source.sha256:
        raise ProvenanceError(f"{source.id}: registered file does not match the pinned SHA-256")

    columns = schema.columns_for(source.id)
    if not columns:
        raise ConfigError(f"feature_schema.yaml maps no variables for source {source.id}")
    limits = sources.ingestion
    member = _find_member(archive, source, limits.max_uncompressed_bytes)

    out_dir = interim_dir(settings)
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / f"{source.extract_stem}.parquet"
    tmp_output = out_dir / f".{output.name}.tmp"
    work_dir = out_dir / f".unpack-{source.id}"

    row_count = 0
    seen_keys: set[str] = set()
    duplicate_rows = 0
    target_counts: Counter[str] = Counter()
    result_counts: Counter[str] = Counter()
    # Respondent files have one ID column; a linked file (household roster) is keyed by
    # the columns it is matched on.
    link = schema.link_for(source.id)
    key_columns = [schema.key_field] if schema.key_field in columns.values() else []
    if not key_columns and link is not None:
        key_columns = list(link.match_on)
    if not key_columns:
        raise ConfigError(f"feature_schema.yaml defines no key columns for source {source.id}")
    has_target = schema.target.name in columns.values()
    result_column = INTERVIEW_RESULT_FIELD if INTERVIEW_RESULT_FIELD in columns.values() else None
    writer: pq.ParquetWriter | None = None

    logger.info("extracting %s: %d columns", source.id, len(columns))
    try:
        with (
            _unpacked_member(
                archive, member, work_dir, limits.max_uncompressed_bytes, limits.min_free_disk_bytes
            ) as dta,
            pd.read_stata(
                dta,
                iterator=True,
                chunksize=limits.chunk_rows,
                convert_categoricals=False,
                convert_dates=False,
                columns=list(columns),
            ) as reader,
        ):
            missing = sorted(set(columns) - set(reader.variable_labels()))
            if missing:
                raise SchemaMismatchError(
                    f"{source.id}: variables in feature_schema.yaml are missing from "
                    f"{member.filename}: {', '.join(missing)}"
                )
            for chunk in reader:
                frame = chunk.rename(columns=columns)[list(columns.values())]
                frame[RESPONDENT_FILE_COLUMN] = source.respondent_file
                if writer is None:
                    writer = pq.ParquetWriter(
                        tmp_output,
                        pa.schema([(name, _arrow_type(frame[name])) for name in frame.columns]),
                    )
                try:
                    table = pa.Table.from_pandas(frame, schema=writer.schema, preserve_index=False)
                except (pa.ArrowInvalid, pa.ArrowTypeError):
                    raise SchemaMismatchError(
                        f"{source.id}: column types changed between chunks"
                    ) from None
                writer.write_table(table)

                row_count += len(frame)
                keys = (
                    frame[key_columns].astype("string").fillna(MISSING_CODE).agg("|".join, axis=1)
                )
                for key in keys:
                    if key in seen_keys:
                        duplicate_rows += 1
                    else:
                        seen_keys.add(key)
                if has_target:
                    target_counts.update(_code_counts(frame[schema.target.name]))
                if result_column is not None:
                    result_counts.update(_code_counts(frame[result_column]))
        if writer is None:
            raise SchemaMismatchError(f"{source.id}: {member.filename} contains no rows")
        writer.close()
        writer = None
        os.replace(tmp_output, output)
    finally:
        if writer is not None:
            writer.close()
        tmp_output.unlink(missing_ok=True)

    count_check = _count_check(source, row_count)
    manifest = ExtractManifest(
        source_id=source.id,
        source_sha256=record.sha256,
        feature_schema_version=schema.schema_version,
        respondent_file=source.respondent_file,
        columns={canonical: raw for raw, canonical in columns.items()},
        output_file=output.name,
        output_sha256=sha256_file(output),
        row_count=row_count,
        count_check=count_check,
        key_unique=duplicate_rows == 0,
        duplicate_key_rows=duplicate_rows,
        target_value_counts=dict(sorted(target_counts.items())),
        interview_result_counts=dict(sorted(result_counts.items())),
        peak_rss_bytes=_peak_rss_bytes(),
        elapsed_seconds=round(time.monotonic() - started, 3),
        extracted_at=datetime.now(UTC),
    )
    _write_json_atomic(out_dir / f"{source.extract_stem}.json", manifest)
    logger.info(
        "extracted %s: %d rows, count check %s, %d duplicate keys",
        source.id,
        row_count,
        count_check.status,
        duplicate_rows,
    )
    if count_check.status == "mismatch":
        raise ProvenanceError(
            f"{source.id}: measured {row_count} records, published count is "
            f"{source.expected_records}. Review at Gate A; if accepted, record the reason "
            f"in count_mismatch_note in dataset_sources.yaml and re-run."
        )
    return manifest


def is_registered(settings: Settings, source: DatasetSource) -> bool:
    """Whether ``heartguard data register`` has been run for a source."""
    return (raw_dir(settings, source) / SOURCE_RECORD_FILE).is_file()


def read_extract_manifest(settings: Settings, source: DatasetSource) -> ExtractManifest:
    """Load the manifest written by :func:`extract_source`."""
    path = interim_dir(settings) / f"{source.extract_stem}.json"
    if not path.is_file():
        raise ProvenanceError(f"No extract manifest for {source.id} ({path})")
    return ExtractManifest.model_validate(json.loads(path.read_text(encoding="utf-8")))
