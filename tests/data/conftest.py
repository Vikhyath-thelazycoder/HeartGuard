"""SYNTHETIC DHS-like archives for ingestion tests. Never survey data."""

from __future__ import annotations

import io
import shutil
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
import yaml

from heartguard.config import Settings, load_settings
from heartguard.config.datasets import (
    DatasetSourcesConfig,
    FeatureSchema,
    load_dataset_sources,
    load_feature_schema,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_ROWS = 50
WOMEN = "nfhs5_women_ir"
MEN = "nfhs5_men_mr"
SECRET_SBP = 47123.0
"""Distinctive synthetic value that must never appear in logs or manifests."""
JUNK_COLUMN = "zzjunk"


def write_sources(root: Path, edit: Callable[[dict[str, Any]], None] | None = None) -> None:
    """Copy the real dataset_sources.yaml with synthetic counts and no pinned checksums."""
    data = yaml.safe_load((REPO_ROOT / "configs" / "dataset_sources.yaml").read_text())
    for source in data["sources"]:
        source["expected_records"] = SYNTHETIC_ROWS
        source["sha256"] = None  # the real archives' checksums never match synthetic archives
    if edit is not None:
        edit(data)
    (root / "configs" / "dataset_sources.yaml").write_text(yaml.safe_dump(data, sort_keys=False))


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    """Project root with the real app config and feature schema, synthetic source counts."""
    (tmp_path / "configs").mkdir()
    for name in ("app_config.yaml", "feature_schema.yaml"):
        shutil.copy(REPO_ROOT / "configs" / name, tmp_path / "configs" / name)
    write_sources(tmp_path)
    return tmp_path


@pytest.fixture
def settings(data_root: Path) -> Settings:
    return load_settings(data_root, environ={})


@pytest.fixture
def sources(settings: Settings) -> DatasetSourcesConfig:
    return load_dataset_sources(settings)


@pytest.fixture
def schema(settings: Settings) -> FeatureSchema:
    return load_feature_schema(settings)


def synthetic_frame(
    schema: FeatureSchema, source_id: str, rows: int = SYNTHETIC_ROWS
) -> pd.DataFrame:
    """A frame holding every schema variable for a source, plus an excluded and a junk column."""
    rng = np.random.default_rng(20261012)
    frame = pd.DataFrame(index=range(rows))
    for raw, canonical in schema.columns_for(source_id).items():
        if canonical == schema.key_field:
            frame[raw] = [f"SYNTH-CASE-{source_id[-2:]}-{i:04d}" for i in range(rows)]
        elif canonical == schema.target.name:
            codes = rng.choice([0.0, 1.0], size=rows)
            codes[::10] = np.nan
            frame[raw] = codes
        elif canonical == "interview_result":
            frame[raw] = np.ones(rows, dtype="int8")
        else:
            frame[raw] = rng.integers(0, 200, size=rows).astype("int16")
    first_sbp = next(
        raw
        for raw, canonical in schema.columns_for(source_id).items()
        if canonical == "systolic_bp_1"
    )
    values = frame[first_sbp].astype("float64")
    values.iloc[0] = SECRET_SBP
    values.iloc[25:30] = np.nan  # missing values after the first chunk
    frame[first_sbp] = values
    frame[schema.excluded_for(source_id)[0]] = 1
    frame[JUNK_COLUMN] = 7
    return frame


MakeArchive = Callable[..., Path]


@pytest.fixture
def make_archive(tmp_path: Path, schema: FeatureSchema) -> MakeArchive:
    """Build a DHS-style zip (Stata member + a .DO file) for a source."""

    def _make(
        source_id: str = WOMEN,
        frame: pd.DataFrame | None = None,
        member: str | None = None,
        extra_members: tuple[str, ...] = (),
        name: str | None = None,
    ) -> Path:
        frame = synthetic_frame(schema, source_id) if frame is None else frame
        prefix = "IAIR7X" if source_id == WOMEN else "IAMR7X"
        buffer = io.BytesIO()
        frame.to_stata(buffer, write_index=False, version=118)
        downloads = tmp_path / "downloads"
        downloads.mkdir(exist_ok=True)
        archive = downloads / (name or f"{prefix}DT.ZIP")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(member or f"{prefix}FL.DTA", buffer.getvalue())
            zf.writestr(f"{prefix}FL.DO", "* synthetic do-file\n")
            for extra in extra_members:
                zf.writestr(extra, buffer.getvalue())
        return archive

    return _make


# --- SYNTHETIC model frames for P4-P6 tests (never survey data) ---------------------------

STATES = (1, 2, 3, 8, 9, 10, 12, 18, 19, 22, 23, 24, 27, 29, 32, 33, 36)


def synthetic_model_frame(schema: FeatureSchema, rows: int = 4000, seed: int = 11) -> pd.DataFrame:
    """A cleaned model frame with a known signal: age, hypertension and BMI raise the target."""
    rng = np.random.default_rng(seed)
    male = rng.random(rows) < 0.15
    age = rng.integers(15, 55, rows).astype(float)
    hypertension = (rng.random(rows) < 0.05 + 0.004 * (age - 15)).astype(float)
    bmi = rng.normal(22.5, 4, rows).clip(13, 55)
    logit = -6.0 + 0.07 * (age - 15) + 1.4 * hypertension + 0.06 * (bmi - 22) + 0.3 * male
    target = (rng.random(rows) < 1 / (1 + np.exp(-logit))).astype(float)
    frame = pd.DataFrame(
        {
            "record_id": [f"SYNTH-{i:06d}" for i in range(rows)],
            "respondent_file": np.where(male, "men", "women"),
            "sex": np.where(male, "male", "female"),
            "state": rng.choice(STATES, rows).astype(float),
            "sample_weight": rng.integers(200_000, 2_000_000, rows).astype(float),
            "age_years": age,
            "systolic_bp_mean": rng.normal(120, 15, rows).clip(75, 250),
            "diastolic_bp_mean": rng.normal(79, 10, rows).clip(45, 140),
            "random_glucose": rng.normal(110, 25, rows).clip(45, 499),
            "bmi": bmi,
            "smokes_tobacco": (rng.random(rows) < 0.05).astype(float),
            "uses_smokeless_tobacco": (rng.random(rows) < 0.08).astype(float),
            "drinks_alcohol": (rng.random(rows) < 0.06).astype(float),
            "has_diabetes": (rng.random(rows) < 0.03).astype(float),
            "has_hypertension": hypertension,
            "heart_disease_current": target,
        }
    )
    for column, rate in (
        ("bmi", 0.04),
        ("random_glucose", 0.05),
        ("systolic_bp_mean", 0.04),
        ("has_diabetes", 0.01),
    ):
        frame.loc[rng.random(rows) < rate, column] = np.nan
    frame["diastolic_bp_mean"] = frame["diastolic_bp_mean"].where(frame["systolic_bp_mean"].notna())
    return frame[
        [
            "record_id",
            "respondent_file",
            "state",
            "sample_weight",
            *[f.name for f in schema.model_features],
            "heart_disease_current",
        ]
    ]


def write_model_frame(settings: Settings, frame: pd.DataFrame) -> None:
    """Write a model frame + cleaning manifest exactly where cleaning would."""
    from datetime import UTC, datetime

    from heartguard.contracts.data_quality import CleaningManifest
    from heartguard.data import cleaning, ingestion

    out = cleaning.processed_dir(settings)
    out.mkdir(parents=True, exist_ok=True)
    path = out / cleaning.MODEL_FRAME_FILE
    frame.to_parquet(path, index=False)
    positives = int(frame["heart_disease_current"].sum())
    manifest = CleaningManifest(
        feature_schema_version=1,
        input_sha256={},
        input_rows={"all": len(frame)},
        exclusions={},
        exclusions_by_file={},
        retained_rows=len(frame),
        retained_by_file=frame["respondent_file"].value_counts().to_dict(),
        target_counts={"positive": positives, "negative": len(frame) - positives},
        value_cleaning=(),
        links=(),
        model_features=tuple(
            c
            for c in frame.columns
            if c
            not in (
                "record_id",
                "respondent_file",
                "state",
                "sample_weight",
                "heart_disease_current",
            )
        ),
        output_file=path.name,
        output_sha256=ingestion.sha256_file(path),
        exclusions_file="none",
        created_at=datetime.now(UTC),
    )
    ingestion._write_json_atomic(out / cleaning.CLEANING_MANIFEST_FILE, manifest)


@pytest.fixture
def model_root(data_root: Path) -> Path:
    """data_root plus the real model_config.yaml."""
    shutil.copy(
        REPO_ROOT / "configs" / "model_config.yaml", data_root / "configs" / "model_config.yaml"
    )
    return data_root
