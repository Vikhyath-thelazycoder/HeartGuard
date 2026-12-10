from __future__ import annotations

import hashlib
import json
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq
import pytest

from heartguard.config import Settings, load_settings
from heartguard.config.datasets import (
    DatasetSource,
    DatasetSourcesConfig,
    FeatureSchema,
    load_dataset_sources,
)
from heartguard.contracts.manifests import ExtractManifest
from heartguard.data import ingestion
from heartguard.errors import ConfigError, IngestionError, ProvenanceError, SchemaMismatchError
from tests.data.conftest import (
    JUNK_COLUMN,
    MEN,
    SECRET_SBP,
    SYNTHETIC_ROWS,
    WOMEN,
    MakeArchive,
    synthetic_frame,
    write_sources,
)

pytestmark = pytest.mark.data


def _reload(
    data_root: Path, edit: Callable[[dict[str, Any]], None]
) -> tuple[Settings, DatasetSourcesConfig]:
    write_sources(data_root, edit)
    settings = load_settings(data_root, environ={})
    return settings, load_dataset_sources(settings)


# --- register ---------------------------------------------------------------


def test_register_copies_archive_and_records_checksum(
    settings: Settings, sources: DatasetSourcesConfig, make_archive: MakeArchive
) -> None:
    archive = make_archive()
    record = ingestion.register_source(settings, sources, WOMEN, archive)

    stored = ingestion.raw_dir(settings, sources.get(WOMEN)) / archive.name
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert record.sha256 == expected == hashlib.sha256(stored.read_bytes()).hexdigest()
    assert record.archive_member == "IAIR7XFL.DTA"
    assert record.bytes == archive.stat().st_size
    on_disk = json.loads((stored.parent / "SOURCE.json").read_text())
    assert on_disk["sha256"] == expected
    assert on_disk["source_url"].startswith("https://")


def test_register_same_file_twice_is_a_no_op(
    settings: Settings, sources: DatasetSourcesConfig, make_archive: MakeArchive
) -> None:
    archive = make_archive()
    first = ingestion.register_source(settings, sources, WOMEN, archive)
    assert ingestion.register_source(settings, sources, WOMEN, archive) == first


def test_register_refuses_a_different_file_for_a_registered_source(
    settings: Settings,
    sources: DatasetSourcesConfig,
    make_archive: MakeArchive,
    schema: FeatureSchema,
) -> None:
    ingestion.register_source(settings, sources, WOMEN, make_archive())
    other = make_archive(frame=synthetic_frame(schema, WOMEN, rows=10), name="OTHER.ZIP")
    with pytest.raises(ProvenanceError, match="already registered"):
        ingestion.register_source(settings, sources, WOMEN, other)


def test_register_unknown_source_fails(
    settings: Settings, sources: DatasetSourcesConfig, make_archive: MakeArchive
) -> None:
    with pytest.raises(ConfigError, match="Unknown source 'nope'"):
        ingestion.register_source(settings, sources, "nope", make_archive())


def test_register_rejects_non_zip(
    settings: Settings, sources: DatasetSourcesConfig, tmp_path: Path
) -> None:
    fake = tmp_path / "IAIR7XDT.ZIP"
    fake.write_bytes(b"not a zip")
    with pytest.raises(ProvenanceError, match="not a readable zip"):
        ingestion.register_source(settings, sources, WOMEN, fake)


def test_register_rejects_missing_file(
    settings: Settings, sources: DatasetSourcesConfig, tmp_path: Path
) -> None:
    with pytest.raises(ProvenanceError, match="not found"):
        ingestion.register_source(settings, sources, WOMEN, tmp_path / "absent.zip")


def test_register_rejects_archive_without_matching_member(
    settings: Settings, sources: DatasetSourcesConfig, make_archive: MakeArchive
) -> None:
    archive = make_archive(member="SOMETHING.DTA")
    with pytest.raises(ProvenanceError, match="found 0"):
        ingestion.register_source(settings, sources, WOMEN, archive)


def test_register_rejects_ambiguous_members(
    settings: Settings, sources: DatasetSourcesConfig, make_archive: MakeArchive
) -> None:
    archive = make_archive(extra_members=("copy/IAIR7YFL.DTA",))
    with pytest.raises(ProvenanceError, match="found 2"):
        ingestion.register_source(settings, sources, WOMEN, archive)


def test_register_rejects_member_above_size_limit(
    data_root: Path, make_archive: MakeArchive
) -> None:
    settings, sources = _reload(
        data_root, lambda d: d["ingestion"].update(max_uncompressed_bytes=100)
    )
    with pytest.raises(IngestionError, match="above the configured limit"):
        ingestion.register_source(settings, sources, WOMEN, make_archive())


def test_register_enforces_pinned_checksum(data_root: Path, make_archive: MakeArchive) -> None:
    settings, sources = _reload(data_root, lambda d: d["sources"][0].update(sha256="0" * 64))
    with pytest.raises(ProvenanceError, match="does not match the value pinned"):
        ingestion.register_source(settings, sources, WOMEN, make_archive())
    assert not (ingestion.raw_dir(settings, sources.get(WOMEN)) / "SOURCE.json").exists()


# --- extract ----------------------------------------------------------------


def _register_and_extract(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    archive: Path,
    source_id: str = WOMEN,
) -> ExtractManifest:
    ingestion.register_source(settings, sources, source_id, archive)
    return ingestion.extract_source(settings, sources, schema, source_id)


@pytest.mark.parametrize("source_id", [WOMEN, MEN])
def test_extract_writes_exactly_the_schema_columns(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
    source_id: str,
) -> None:
    frame = synthetic_frame(schema, source_id)
    manifest = _register_and_extract(
        settings, sources, schema, make_archive(source_id, frame=frame), source_id
    )

    output = ingestion.interim_dir(settings) / manifest.output_file
    table = pq.read_table(output)
    expected = list(schema.columns_for(source_id).values()) + ["respondent_file"]
    assert table.column_names == expected  # AC-DQ-02: exactly the schema-listed columns
    assert JUNK_COLUMN not in table.column_names
    for excluded in schema.excluded_for(source_id):
        assert excluded not in table.column_names
    assert manifest.row_count == table.num_rows == SYNTHETIC_ROWS
    assert manifest.count_check.status == "match"
    assert manifest.key_unique and manifest.duplicate_key_rows == 0
    assert manifest.output_sha256 == hashlib.sha256(output.read_bytes()).hexdigest()
    assert manifest.peak_rss_bytes > 0
    assert manifest.columns == {v: k for k, v in schema.columns_for(source_id).items()}
    assert output.name == f"nfhs5_{'women' if source_id == WOMEN else 'men'}_extract.parquet"


def test_extract_preserves_values_across_chunks(
    data_root: Path, schema: FeatureSchema, make_archive: MakeArchive
) -> None:
    settings, sources = _reload(data_root, lambda d: d["ingestion"].update(chunk_rows=7))
    frame = synthetic_frame(schema, WOMEN)
    manifest = _register_and_extract(settings, sources, schema, make_archive(frame=frame))

    result = pd.read_parquet(ingestion.interim_dir(settings) / manifest.output_file)
    for raw, canonical in schema.columns_for(WOMEN).items():
        if canonical == schema.key_field:
            assert result[canonical].tolist() == frame[raw].tolist()
        else:
            assert result[canonical].dtype == "float64"
            pd.testing.assert_series_equal(
                result[canonical], frame[raw].astype("float64"), check_names=False
            )
    assert set(result["respondent_file"]) == {"women"}


def test_extract_counts_target_codes_and_interview_results(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
) -> None:
    frame = synthetic_frame(schema, WOMEN)
    manifest = _register_and_extract(settings, sources, schema, make_archive(frame=frame))

    target = frame[schema.target.sources[WOMEN].variable]
    assert manifest.target_value_counts == {
        "0": int((target == 0).sum()),
        "1": int((target == 1).sum()),
        "missing": int(target.isna().sum()),
    }
    assert manifest.interview_result_counts == {"1": SYNTHETIC_ROWS, "missing": 0}


def test_extract_reports_duplicate_keys(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
) -> None:
    frame = synthetic_frame(schema, WOMEN)
    key = schema.fields[0].sources[WOMEN]
    assert key is not None
    frame.loc[3, key.variable] = frame.loc[2, key.variable]
    manifest = _register_and_extract(settings, sources, schema, make_archive(frame=frame))
    assert not manifest.key_unique
    assert manifest.duplicate_key_rows == 1


def test_extract_requires_registration(
    settings: Settings, sources: DatasetSourcesConfig, schema: FeatureSchema
) -> None:
    with pytest.raises(ProvenanceError, match="not registered"):
        ingestion.extract_source(settings, sources, schema, WOMEN)


def test_extract_detects_archive_changed_after_registration(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
) -> None:
    archive = make_archive()
    ingestion.register_source(settings, sources, WOMEN, archive)
    stored = ingestion.raw_dir(settings, sources.get(WOMEN)) / archive.name
    stored.write_bytes(stored.read_bytes() + b"tampered")
    with pytest.raises(ProvenanceError, match="changed since registration"):
        ingestion.extract_source(settings, sources, schema, WOMEN)


def test_extract_fails_clearly_when_schema_variable_is_missing(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
) -> None:
    frame = synthetic_frame(schema, WOMEN).drop(columns=["sb74"])
    ingestion.register_source(settings, sources, WOMEN, make_archive(frame=frame))
    with pytest.raises(SchemaMismatchError, match="missing from IAIR7XFL.DTA: sb74"):
        ingestion.extract_source(settings, sources, schema, WOMEN)
    leftovers = [p.name for p in ingestion.interim_dir(settings).iterdir()]
    assert leftovers == []  # no partial extract, temp file or unpacked member left behind


def test_extract_unapproved_count_mismatch_fails_after_recording(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
) -> None:
    frame = synthetic_frame(schema, WOMEN, rows=SYNTHETIC_ROWS - 5)
    ingestion.register_source(settings, sources, WOMEN, make_archive(frame=frame))
    with pytest.raises(ProvenanceError, match=f"measured {SYNTHETIC_ROWS - 5} records"):
        ingestion.extract_source(settings, sources, schema, WOMEN)
    manifest = ingestion.read_extract_manifest(settings, sources.get(WOMEN))
    assert manifest.count_check.status == "mismatch"


def test_extract_approved_count_mismatch_passes(
    data_root: Path, schema: FeatureSchema, make_archive: MakeArchive
) -> None:
    note = "Approved at Gate A: file includes incomplete interviews"
    settings, sources = _reload(
        data_root, lambda d: d["sources"][0].update(count_mismatch_note=note)
    )
    frame = synthetic_frame(schema, WOMEN, rows=SYNTHETIC_ROWS + 3)
    manifest = _register_and_extract(settings, sources, schema, make_archive(frame=frame))
    assert manifest.count_check.status == "mismatch_approved"
    assert manifest.count_check.approval_note == note


def test_extract_refuses_when_disk_space_is_short(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ingestion.register_source(settings, sources, WOMEN, make_archive())
    monkeypatch.setattr(
        "heartguard.data.ingestion.shutil.disk_usage", lambda _path: type("U", (), {"free": 10})()
    )
    with pytest.raises(IngestionError, match="Not enough free disk space"):
        ingestion.extract_source(settings, sources, schema, WOMEN)


def test_extract_stops_member_expanding_past_declared_size(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ingestion.register_source(settings, sources, WOMEN, make_archive())
    real_find = ingestion._find_member

    def _understated(archive: Path, source: DatasetSource, max_bytes: int) -> zipfile.ZipInfo:
        member = real_find(archive, source, max_bytes)
        member.file_size = 1024  # header claims far less than the real content
        return member

    monkeypatch.setattr(ingestion, "_find_member", _understated)
    with pytest.raises((IngestionError, ProvenanceError)):
        ingestion.extract_source(settings, sources, schema, WOMEN)
    assert [p.name for p in ingestion.interim_dir(settings).iterdir()] == []


def test_no_survey_values_in_logs_or_manifests(
    settings: Settings,
    sources: DatasetSourcesConfig,
    schema: FeatureSchema,
    make_archive: MakeArchive,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="heartguard")
    frame = synthetic_frame(schema, WOMEN)
    manifest = _register_and_extract(settings, sources, schema, make_archive(frame=frame))

    texts = [caplog.text, manifest.model_dump_json()]
    texts.append((ingestion.raw_dir(settings, sources.get(WOMEN)) / "SOURCE.json").read_text())
    for text in texts:
        assert "SYNTH-CASE" not in text
        assert str(int(SECRET_SBP)) not in text
    assert "extracted nfhs5_women_ir" in caplog.text  # positive control: the log was captured
