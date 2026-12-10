"""End-to-end integration (T-10.1, Gate J): raw zips -> CLI pipeline -> registry -> API -> site.

Everything is SYNTHETIC. The whole documented command sequence runs through ``heartguard.cli.main``
in a throwaway project root; the API is then exercised with the model it produced, and the
built website (when ``frontend/dist`` exists) is served from the same app.
"""

from __future__ import annotations

import contextlib
import io
import json
import logging
import shutil
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from heartguard.api.app import FRONTEND_DIST, create_app
from heartguard.cli import main
from heartguard.config import Settings, load_settings
from heartguard.config.datasets import load_feature_schema
from heartguard.models import registry
from tests.data.conftest import MEN, REPO_ROOT, STATES, WOMEN, write_sources
from tests.data.test_cleaning import _base
from tests.models.conftest import shrink_config

pytestmark = [pytest.mark.integration, pytest.mark.slow]

ROWS = 3000  # per respondent file
SECRET_AGE = 47  # combined with SECRET_SBP below, must never reach logs or disk
SECRET_SBP = 173
PROFILE = {
    "age": SECRET_AGE,
    "sex": "female",
    "smoking": "never",
    "sbp": SECRET_SBP,
    "dbp": 91,
    "glucose_mg_dl": 131,
    "diabetes": "no",
    "height_cm": 157,
    "weight_kg": 61,
    "smokeless_tobacco": True,
    "alcohol": False,
    "hypertension": "yes",
}


def _archive(root: Path, source_id: str) -> Path:
    """A DHS-style zip holding raw (un-renamed) columns with valid survey codes."""
    schema = load_feature_schema(load_settings(root, environ={}))
    frame = _base(schema, source_id, rows=ROWS).drop(columns="respondent_file")
    frame["state"] = [float(STATES[i % len(STATES)]) for i in range(ROWS)]
    frame = frame.rename(columns={v: k for k, v in schema.columns_for(source_id).items()})
    prefix = "IAIR7X" if source_id == WOMEN else "IAMR7X"
    buffer = io.BytesIO()
    frame.to_stata(buffer, write_index=False, version=118)
    archive = root / "downloads" / f"{prefix}DT.ZIP"
    archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{prefix}FL.DTA", buffer.getvalue())
    return archive


def _expect_rows(data: dict[str, Any]) -> None:
    for source in data["sources"]:
        source["expected_records"] = ROWS


def _run(*argv: str) -> None:
    assert main(list(argv)) == 0, argv


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    root = tmp_path_factory.mktemp("e2e")
    shutil.copytree(REPO_ROOT / "configs", root / "configs")
    write_sources(root, _expect_rows)
    shrink_config(root)
    dist = REPO_ROOT / FRONTEND_DIST
    if (dist / "index.html").is_file():
        shutil.copytree(dist, root / FRONTEND_DIST)

    patch = pytest.MonkeyPatch()
    patch.chdir(root)
    for source_id in (WOMEN, MEN):
        _run("data", "register", "--source", source_id, "--file", str(_archive(root, source_id)))
    _run("data", "extract", "--source", WOMEN, "--source", MEN)
    _run("data", "clean")
    _run("report", "data-quality")
    _run("data", "split")
    _run("train", "run", "--candidate", "logistic_regression")
    _run("train", "select")
    _run("train", "verify")
    _run("model", "build")
    _run("evaluate", "final")
    _run("report", "model-card")
    yield root
    patch.undo()


@pytest.fixture
def settings(root: Path) -> Settings:
    return load_settings(root, environ={})


def test_pipeline_leaves_every_documented_output(settings: Settings, root: Path) -> None:
    version = registry.active_version(settings)
    assert version is not None
    registry.verify(settings, version)
    for path in (
        "data/processed/model_frame.parquet",
        "data/processed/split_assignments.parquet",
        "reports/data_quality/data_quality.json",
        "reports/data_quality/leakage_audit.json",
        f"reports/final_evaluation/{version}/evaluation.json",
        f"reports/final_evaluation/{version}/model_card.md",
    ):
        assert (root / path).is_file(), path
    evaluation = json.loads(
        (root / f"reports/final_evaluation/{version}/evaluation.json").read_text()
    )
    assert evaluation["test_rows"] > 0


def test_api_serves_both_engines_from_the_built_model(
    settings: Settings, root: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = TestClient(create_app(settings))
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    with caplog.at_level(logging.DEBUG):
        health = client.get("/api/health").json()
        risk = client.post("/api/risk", json=PROFILE)
        assess = client.post("/api/assess", json=PROFILE)
        scenario = client.post(
            "/api/assess/scenario",
            json={"base": PROFILE, "mode": "intervention", "changes": {"smokeless_tobacco": False}},
        )
    assert health["ml_model"] == registry.active_version(settings)
    assert risk.status_code == 200
    assert assess.status_code == 200 and assess.json()["state"] == "ok"
    assert 0.0 <= assess.json()["probability"] <= 1.0
    assert scenario.status_code == 200 and len(scenario.json()["disclaimers"]) == 5

    # AC-SEC-02: no input values in logs, and nothing written to disk while answering.
    logged = caplog.text + "".join(
        p.read_text("utf-8", "ignore") for p in (root / "logs").glob("*.log")
    )
    assert str(SECRET_SBP) not in logged
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert {p for p in after if after[p] != before.get(p)} <= set((root / "logs").glob("*"))


def test_built_site_is_served(settings: Settings, root: Path) -> None:
    if not (root / FRONTEND_DIST / "index.html").is_file():
        pytest.skip("frontend/dist not built (run `npx vite build` in frontend/)")
    client = TestClient(create_app(settings))
    home = client.get("/")
    assert home.status_code == 200 and "HeartGuard" in home.text
    assert client.get("/model").status_code == 200
    asset = next(p for p in (root / FRONTEND_DIST / "assets").iterdir() if p.suffix == ".js")
    assert client.get(f"/assets/{asset.name}").status_code == 200


def test_model_frame_holds_both_respondent_files(root: Path) -> None:
    frame = pd.read_parquet(root / "data/processed/model_frame.parquet")
    assert set(frame["respondent_file"]) == {"women", "men"}


# --- simulated cohort pipeline (T-16.4): generate -> validate -> merge -> train -> evaluate ---


@pytest.fixture(scope="module")
def cohort_root(root: Path) -> Path:
    """The same project, extended with a small cohort and fast cohort-model settings."""
    import yaml

    shutil.copytree(REPO_ROOT / "docs" / "evidence", root / "docs" / "evidence", dirs_exist_ok=True)
    path = root / "configs" / "cohort_model.yaml"
    cfg = yaml.safe_load(path.read_text("utf-8"))
    cfg["evaluation"].update(bootstrap=10, true_risk_paths=3, shap_sample=200)
    cfg["candidates"]["discrete_xgboost"]["n_estimators"] = 20
    path.write_text(yaml.safe_dump(cfg, sort_keys=False), "utf-8")
    patch = pytest.MonkeyPatch()
    patch.chdir(root)
    try:
        _run("cohort", "generate", "--people", "12000")
        manifest = root / "data/simulated/main/manifest.json"
        record = json.loads(manifest.read_text("utf-8"))
        record["sample"] = False  # test-only: allow the model pipeline on a small cohort
        manifest.write_text(json.dumps(record), "utf-8")
        # a 12,000-person sample may miss a tolerance (exit 1); the report is still written
        with contextlib.suppress(SystemExit):
            main(["cohort", "validate", "--sensitivity-people", "0"])
        _run("data", "merge")
        _run("cohort", "train")
        _run("cohort", "evaluate")
        _run("cohort", "train", "--landmark", "1")
        _run("cohort", "evaluate", "--landmark", "1")
    finally:
        patch.undo()
    return root


def test_cohort_pipeline_outputs_and_api(cohort_root: Path) -> None:
    for path in (
        "data/simulated/main/visits.parquet",
        "data/merged/merged_observations.parquet",
        "reports/cohort/validation.md",
        "reports/cohort/evaluation.md",
        "reports/cohort/evaluation_L1.md",
        "reports/cohort/model_card.md",
    ):
        assert (cohort_root / path).is_file(), path
    merged = pd.read_parquet(cohort_root / "data/merged/merged_observations.parquet")
    assert set(merged["source"]) == {"nfhs5", "simulated_cohort"}
    client = TestClient(create_app(load_settings(cohort_root, environ={})))
    evaluation = client.get("/api/reports/cohort-evaluation").json()
    assert evaluation["label"].startswith("Simulated cohort")
    assert [
        r["landmark"] for r in client.get("/api/reports/cohort-landmarks").json()["landmarks"]
    ] == [1]
    if (cohort_root / FRONTEND_DIST / "index.html").is_file():
        assert 'data-report="cohort-evaluation"' in client.get("/model").text
        assert "Simulated cohort" not in client.get("/").text  # never on Home (OQ-15)
