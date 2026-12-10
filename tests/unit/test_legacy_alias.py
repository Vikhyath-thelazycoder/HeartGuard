from __future__ import annotations

import importlib
import pickle
from pathlib import Path

import joblib
import pytest

from heartguard.errors import ConfigError

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_old_module_name_is_the_new_module() -> None:
    assert importlib.import_module("heartwise.errors") is importlib.import_module(
        "heartguard.errors"
    )


def test_pickle_with_old_module_path_loads() -> None:
    blob = pickle.dumps(ConfigError("x"), protocol=0).replace(
        b"heartguard.errors", b"heartwise.errors"
    )
    assert b"heartwise.errors" in blob
    assert type(pickle.loads(blob)) is ConfigError  # noqa: S301 - test-built bytes


@pytest.mark.parametrize("path", sorted(REPO_ROOT.glob("artifacts/**/model.joblib")), ids=str)
def test_saved_models_load_after_rename(path: Path) -> None:
    assert joblib.load(path) is not None
