"""T-13.3: the cohort config loads, every value has a source, and owner rules hold."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import BaseModel

from heartguard.config import Settings, load_settings
from heartguard.config.cohort_config import (
    COHORT_CONFIG_FILE,
    Param,
    TableRef,
    load_cohort_config,
    resolve,
)
from heartguard.errors import ConfigError

pytestmark = pytest.mark.unit
REPO = Path(__file__).resolve().parents[2]
AGE_BANDS = [f"{a}-{a + 4}" for a in range(30, 85, 5)]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(REPO / "configs", tmp_path / "configs")
    shutil.copytree(REPO / "docs" / "evidence", tmp_path / "docs" / "evidence")
    return tmp_path


def _edit(root: Path, change: Any) -> Settings:
    path = root / COHORT_CONFIG_FILE
    data = yaml.safe_load(path.read_text("utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data), "utf-8")
    return load_settings(root, environ={})


def _params(node: Any) -> list[Param | TableRef]:
    if isinstance(node, Param | TableRef):
        return [node]
    if isinstance(node, BaseModel):
        return [p for _, value in node for p in _params(value)]
    if isinstance(node, dict):
        return [p for value in node.values() for p in _params(value)]
    return []


def test_real_config_loads_with_a_source_for_every_value() -> None:
    config = load_cohort_config(load_settings(REPO, environ={}))
    params = _params(config)
    assert len(params) > 40
    assert all(p.source.strip() and p.level in "VSAD" for p in params)
    assert config.cohort.size.value >= 1_000_000
    assert config.cohort.sex_share.value == {"male": 0.70, "female": 0.30}


def test_tables_resolve_to_every_age_band_and_sex() -> None:
    settings = load_settings(REPO, environ={})
    config = load_cohort_config(settings)
    for ref in (config.baseline.sbp_mean_by_age_sex, config.baseline.tc_mean_by_age_sex):
        values = resolve(settings, config, ref)
        assert set(values) == {"men", "women"}
        assert all(list(rows) == AGE_BANDS for rows in values.values())
    nqx = resolve(settings, config, config.competing.non_cvd_death)
    assert set(nqx) == {"total", "rural", "urban"}
    assert all(0 < q < 1 for area in nqx.values() for rows in area.values() for q in rows.values())


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["cohort"]["size"].update(value=999_999), "at least 1,000,000"),
        (lambda d: d["cohort"]["sex_share"].update(value={"male": 0.5, "female": 0.5}), "majority"),
        (lambda d: d["cohort"]["sex_share"].update(value={"male": 0.7, "female": 0.2}), "sum to 1"),
        (lambda d: d["baseline"]["sbp_sd"].pop("source"), "source"),
        (lambda d: d["baseline"]["sbp_sd"].update(level="X"), "level"),
        (lambda d: d["baseline"]["sbp_mean_by_age_sex"].update(table="nope"), "unknown table"),
        (
            lambda d: d["correlations"]["value"].update(sbp_tc=0.99, tc_hdl=-0.99),
            "positive definite",
        ),
        (lambda d: d["events"]["relative_risk_mi"]["value"].update(smoking=0), "positive"),
        (lambda d: d["cohort"].update(typo={"value": 1}), "typo"),
    ],
)
def test_invalid_configs_are_rejected(root: Path, change: Any, message: str) -> None:
    settings = _edit(root, change)
    with pytest.raises(ConfigError, match=message):
        load_cohort_config(settings)


def test_changed_evidence_table_is_rejected(root: Path) -> None:
    evidence = root / "docs" / "evidence" / "P13_srs_2016_20_nqx.json"
    evidence.write_text(evidence.read_text("utf-8").replace("0.01065", "0.01066"), "utf-8")
    with pytest.raises(ConfigError, match="changed since"):
        load_cohort_config(load_settings(root, environ={}))


def test_missing_table_key_is_rejected(root: Path) -> None:
    settings = _edit(
        root, lambda d: d["baseline"]["tc_mean_by_age_sex"].update(key="cholesterol.ldl")
    )
    with pytest.raises(ConfigError, match="not found"):
        load_cohort_config(settings)
