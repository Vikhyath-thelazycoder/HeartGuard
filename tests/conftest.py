"""Shared fixtures. Everything here is SYNTHETIC and must never be presented as survey data."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

REPO_ROOT = Path(__file__).resolve().parents[1]


def _has_data(stage_dir: Path) -> bool:
    return stage_dir.is_dir() and any(p.name != "README.md" for p in stage_dir.iterdir())


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip ``requires_data`` tests, with a visible reason, when real data is absent.

    ``@pytest.mark.requires_data`` needs ``data/processed``; ``requires_data(stage="interim")``
    needs ``data/interim`` (ingestion output).
    """
    for item in items:
        marker = item.get_closest_marker("requires_data")
        if marker is None:
            continue
        stage_dir = REPO_ROOT / "data" / marker.kwargs.get("stage", "processed")
        if not _has_data(stage_dir):
            reason = f"requires_data: {stage_dir} is absent or empty"
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture
def project_root(tmp_path: Path) -> Path:
    """A throwaway project root holding a copy of the real ``configs/app_config.yaml``."""
    (tmp_path / "configs").mkdir()
    shutil.copy(REPO_ROOT / "configs" / "app_config.yaml", tmp_path / "configs")
    return tmp_path


@pytest.fixture
def synthetic_assessment_payload() -> dict[str, object]:
    """SYNTHETIC person-like record used to prove values never reach logs."""
    return {"age_years": 47123, "systolic_bp_mmhg": 18877, "sex": "synthetic-sex-value"}
