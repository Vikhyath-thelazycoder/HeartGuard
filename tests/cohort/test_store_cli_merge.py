"""T-14.2 contracts and manifest, T-14.3 CLI, T-14.6 source-tagged merge. SYNTHETIC data only."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest
import yaml

from heartguard.cli import main
from heartguard.cohort.contracts import validate_cohort
from heartguard.cohort.generate import Cohort, generate
from heartguard.cohort.store import cohort_dir, read_cohort
from heartguard.config import Settings, load_settings
from heartguard.config.cohort_config import CohortConfig, load_cohort_config
from heartguard.config.merge_config import MERGE_CONFIG_FILE, load_merge_config
from heartguard.data.merge import merge_sources
from heartguard.errors import DataValidationError

pytestmark = pytest.mark.unit
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(REPO / "configs", tmp_path / "configs")
    shutil.copytree(REPO / "docs" / "evidence", tmp_path / "docs" / "evidence")
    return tmp_path


@pytest.fixture(scope="module")
def config() -> CohortConfig:
    return load_cohort_config(load_settings(REPO, environ={}))


@pytest.fixture(scope="module")
def sample(config: CohortConfig) -> Cohort:
    return generate(load_settings(REPO, environ={}), config, n_people=3_000)


def test_valid_cohort_passes(sample: Cohort, config: CohortConfig) -> None:
    visits, outcomes = validate_cohort(sample.visits, sample.outcomes, config)
    assert len(outcomes) == 3_000 and len(visits) == len(sample.visits)


@pytest.mark.parametrize(
    ("break_it", "message"),
    [
        (lambda v, o: v.assign(sbp=v.sbp.where(v.index != 0, 400.0)), "sbp"),
        (lambda v, o: v.assign(age=v.age.where(v.index != 1, v.age + 3)), "visit age"),
        (
            lambda v, o: v.assign(smoking=v.smoking.astype(str).where(v.index != 2, "vaping")),
            "smoking",
        ),
        (lambda v, o: v.drop(index=v.index[v.visit_year == 0][:1]), "baseline visit"),
    ],
)
def test_impossible_or_out_of_order_visits_are_rejected(
    sample: Cohort,
    config: CohortConfig,
    break_it: Callable[[pd.DataFrame, pd.DataFrame], pd.DataFrame],
    message: str,
) -> None:
    visits = break_it(sample.visits.copy(), sample.outcomes)
    with pytest.raises(DataValidationError, match=message):
        validate_cohort(visits, sample.outcomes, config)


def test_visits_after_an_event_or_death_are_rejected(sample: Cohort, config: CohortConfig) -> None:
    later = sample.visits[sample.visits.visit_year == 5].person_id.iloc[0]
    outcomes = sample.outcomes.copy()
    outcomes.loc[outcomes.person_id == later, ["outcome", "time_years"]] = ["mi", 2.5]
    with pytest.raises(DataValidationError, match="after follow-up ended"):
        validate_cohort(sample.visits, outcomes, config)


def test_cli_generate_and_validate_a_10000_person_sample(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(root)
    assert main(["cohort", "generate", "--people", "10000", "--name", "sample"]) == 0
    out = capsys.readouterr().out
    assert "generated Simulated cohort (10,000 people" in out
    manifest = json.loads((root / "data/simulated/sample/manifest.json").read_text("utf-8"))
    assert manifest["sample"] is True and manifest["people"] == 10_000
    assert manifest["files"]["outcomes"]["rows"] == 10_000
    # small samples are noisy, so some checks may fail; the command must still finish its report
    code: str | int | None
    try:
        code = main(["cohort", "validate", "--name", "sample", "--sensitivity-people", "0"])
    except SystemExit as exc:  # a failed check exits 1, like other gate commands
        code = exc.code
    assert code in (0, 1)
    assert "validated Simulated cohort" in capsys.readouterr().out
    report = (root / "reports/cohort/validation_sample.md").read_text("utf-8")
    assert "SAMPLE (not for results)" in report and "relative_risk_mi" in report


def test_changed_cohort_file_is_detected(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(root)
    assert main(["cohort", "generate", "--people", "2000", "--name", "t"]) == 0
    settings = load_settings(root, environ={})
    path = cohort_dir(settings, "t") / "outcomes.parquet"
    frame = pd.read_parquet(path)
    frame.loc[0, "time_years"] = 0.5
    frame.to_parquet(path, index=False)
    with pytest.raises(DataValidationError, match="changed since"):
        read_cohort(settings, "t")


def _settings_with_sources(root: Path) -> Settings:
    """A synthetic survey file, a small cohort, and a third source added through config only."""
    data = root / "data"
    (data / "processed").mkdir(parents=True)
    pd.DataFrame(
        {
            "record_id": ["a1", "a2", "a3"],
            "sex": ["female", "male", "female"],
            "age_years": [25.0, 40.0, 33.0],
            "residence": [1.0, 2.0, 2.0],
            "systolic_bp_mean": [118.0, 135.5, None],
            "smokes_tobacco": [0.0, 1.0, 0.0],
            "has_diabetes": [0.0, None, 1.0],
            "bmi": [21.0, 24.5, 27.1],
            "random_glucose": [98.0, 110.0, 160.0],
        }
    ).to_parquet(data / "processed/model_frame.parquet")
    (data / "lasi").mkdir()
    pd.DataFrame(
        {"pid": [10, 11], "gender": ["M", "F"], "age": [61, 70], "sbp": [150.0, 128.0]}
    ).to_parquet(data / "lasi/wave1.parquet")
    path = root / MERGE_CONFIG_FILE
    cfg = yaml.safe_load(path.read_text("utf-8"))
    cfg["sources"].append(
        {
            "id": "synthetic_lasi",
            "kind": "survey",
            "description": "SYNTHETIC third source for the merge test",
            "file": "lasi/wave1.parquet",
            "columns": {
                "record_id": {"from": "pid"},
                "sex": {"from": "gender", "map": {"M": "male", "F": "female"}},
                "age_years": {"from": "age"},
                "sbp_mmhg": {"from": "sbp"},
            },
        }
    )
    path.write_text(yaml.safe_dump(cfg, sort_keys=False), "utf-8")
    return load_settings(root, environ={})


def test_merge_tags_every_row_and_takes_new_sources_from_config(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(root)
    assert main(["cohort", "generate", "--people", "1000", "--name", "main"]) == 0
    settings = _settings_with_sources(root)
    manifest = merge_sources(settings, load_merge_config(settings))
    merged = pd.read_parquet(settings.data_dir / "merged/merged_observations.parquet")
    assert {s: c.rows for s, c in manifest.sources.items()} == {
        "nfhs5": 3,
        "simulated_cohort": 1000,
        "synthetic_lasi": 2,
    }
    assert merged.source.notna().all() and merged.source_kind.notna().all()
    assert merged.groupby("source", observed=True).size().to_dict() == {
        s: c.rows for s, c in manifest.sources.items()
    }
    assert set(merged.source_kind[merged.source == "simulated_cohort"]) == {"simulated"}
    lasi = merged[merged.source == "synthetic_lasi"]
    assert list(lasi.sex) == ["male", "female"] and lasi.total_cholesterol_mmol.isna().all()
    nfhs = merged[merged.source == "nfhs5"].set_index("record_id")
    assert nfhs.loc["a1", "residence"] == "urban" and pd.isna(nfhs.loc["a2", "diabetes"])


def test_merge_rejects_values_outside_the_canonical_levels(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(root)
    assert main(["cohort", "generate", "--people", "1000", "--name", "main"]) == 0
    settings = _settings_with_sources(root)
    (root / "data/lasi/wave1.parquet").unlink()
    pd.DataFrame({"pid": [1], "gender": ["X"], "age": [50], "sbp": [120.0]}).to_parquet(
        root / "data/lasi/wave1.parquet"
    )
    cfg = load_merge_config(settings)
    with pytest.raises(DataValidationError, match="synthetic_lasi.sex"):
        merge_sources(settings, cfg)
