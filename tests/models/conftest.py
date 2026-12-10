"""Fixtures for P5-P6 model tests: a SYNTHETIC model frame, splits and a small, fast config."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from heartguard.config import Settings, load_settings
from heartguard.config.datasets import FeatureSchema, load_feature_schema
from heartguard.config.model_config import ModelConfig, load_model_config
from heartguard.data import splitting
from tests.data.conftest import (  # noqa: F401 — re-exported fixtures
    data_root,
    model_root,
    synthetic_model_frame,
    write_model_frame,
)

ROWS = 6000


def shrink_config(root: Path) -> None:
    """Same structure as the real config, small budgets so tests run in seconds."""
    path = root / "configs" / "model_config.yaml"
    data = yaml.safe_load(path.read_text())
    sel = data["selection"]
    sel.update(cv_folds=3, tuning_folds=2, tuning_subsample_rows=3000)
    cands = data["candidates"]
    cands["logistic_regression"]["grid"] = {"C": [0.1, 1.0]}
    cands["random_forest"].update(n_iter=2)
    cands["random_forest"]["fixed"].update(n_estimators=30, n_jobs=1)
    cands["xgboost"].update(n_iter=2)
    cands["xgboost"]["fixed"].update(n_estimators=300, early_stopping_rounds=10, n_jobs=1)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


@pytest.fixture
def ml(model_root: Path) -> tuple[Settings, FeatureSchema, ModelConfig]:  # noqa: F811
    shrink_config(model_root)
    settings = load_settings(model_root, environ={})
    schema = load_feature_schema(settings)
    config = load_model_config(settings)
    write_model_frame(settings, synthetic_model_frame(schema, rows=ROWS))
    splitting.build_splits(settings, schema, config)
    return settings, schema, config
