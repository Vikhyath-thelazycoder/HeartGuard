"""Checks on the real NFHS-5 extracts (AC-DQ-01, AC-DQ-02). Skipped until data/interim exists."""

from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq
import pytest

from heartguard.config import load_settings
from heartguard.config.datasets import load_dataset_sources, load_feature_schema
from heartguard.data import ingestion

REPO_ROOT = Path(__file__).resolve().parents[2]

pytestmark = [pytest.mark.data, pytest.mark.requires_data(stage="interim")]


def test_real_sources_are_registered_extracted_and_consistent() -> None:
    settings = load_settings(REPO_ROOT)
    sources = load_dataset_sources(settings)
    schema = load_feature_schema(settings)
    for source in sources.sources:
        if schema.link_for(source.id) is not None and not ingestion.is_registered(settings, source):
            continue  # a linked file (household roster) is checked once it is downloaded
        record = ingestion._read_source_record(settings, source)
        archive = ingestion.raw_dir(settings, source) / record.original_filename
        assert ingestion.sha256_file(archive) == record.sha256

        manifest = ingestion.read_extract_manifest(settings, source)
        output = ingestion.interim_dir(settings) / manifest.output_file
        assert manifest.source_sha256 == record.sha256
        assert ingestion.sha256_file(output) == manifest.output_sha256
        expected = [*schema.columns_for(source.id).values(), ingestion.RESPONDENT_FILE_COLUMN]
        assert pq.read_schema(output).names == expected
        assert manifest.count_check.status in {"match", "mismatch_approved"}
        assert manifest.feature_schema_version == schema.schema_version
