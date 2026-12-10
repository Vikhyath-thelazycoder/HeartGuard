"""A full SYNTHETIC pipeline (split -> train -> select -> build -> evaluate) for P7 tests."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from heartguard.api.app import create_app
from heartguard.config import Settings, load_settings
from heartguard.config.datasets import FeatureSchema, load_feature_schema
from heartguard.config.model_config import load_model_config
from heartguard.data import splitting
from heartguard.models import build, evaluate, train
from heartguard.services.assessment_service import AssessmentService
from tests.data.conftest import REPO_ROOT, synthetic_model_frame, write_model_frame
from tests.models.conftest import shrink_config

ROWS = 8000


def make_root(tmp: Path) -> Path:
    shutil.copytree(REPO_ROOT / "configs", tmp / "configs")
    shrink_config(tmp)
    return tmp


@pytest.fixture(scope="session")
def pipeline_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Built once per session: an ACTIVE, evaluated logistic-regression model."""
    root = make_root(tmp_path_factory.mktemp("p7"))
    settings = load_settings(root, environ={})
    schema = load_feature_schema(settings)
    config = load_model_config(settings)
    write_model_frame(settings, synthetic_model_frame(schema, rows=ROWS))
    splitting.build_splits(settings, schema, config)
    train.run_training(settings, schema, config, names=["logistic_regression"], run_id="p7")
    train.select_model(settings, config, "p7")
    config = load_model_config(settings)
    manifest, _ = build.build_model(settings, schema, config, version="p7-model")
    evaluate.final_evaluation(settings, schema, config, manifest.model_version, resamples=20)
    return root


@pytest.fixture
def settings(pipeline_root: Path) -> Settings:
    return load_settings(pipeline_root, environ={})


@pytest.fixture
def schema(settings: Settings) -> FeatureSchema:
    return load_feature_schema(settings)


@pytest.fixture
def service(settings: Settings, schema: FeatureSchema) -> AssessmentService:
    return AssessmentService(settings, schema)


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


BASE: dict[str, Any] = {
    "age": 45,
    "sex": "male",
    "smoking": "current",
    "sbp": 138,
    "dbp": 88,
    "glucose_mg_dl": 120,
    "diabetes": "no",
    "height_cm": 168,
    "weight_kg": 72,
    "smokeless_tobacco": True,
    "alcohol": True,
    "hypertension": "yes",
}
