"""T-19.2: file layouts, harmonisation, exclusion log and schema. SYNTHETIC records only."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from heartguard.config import load_settings
from heartguard.config.survival_config import SurvivalConfig, load_survival_config
from heartguard.errors import ConfigError, DataValidationError, IngestionError
from heartguard.survival import harmonise, sources
from heartguard.survival.harmonise import COLUMNS, Counts, check_schema
from tests.survival.synthetic import REPO, people

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def config() -> SurvivalConfig:
    return load_survival_config(load_settings(REPO, environ={}))


def lmf_line(seqn: int, elig: str, mort: str, ucod: str, exm: str) -> str:
    """A record in the public LMF layout (columns from the CDC R read-in program)."""
    line = [" "] * 48
    line[0:6] = f"{seqn:06d}"
    line[14], line[15] = elig, mort
    line[16:19] = ucod.ljust(3)
    line[19], line[20] = "0", "0"
    line[42:45] = exm.rjust(3)
    line[45:48] = exm.rjust(3)
    return "".join(line).rstrip()


def fixed_line(values: dict[str, str], layout: dict[str, tuple[int, int]], width: int) -> str:
    line = [" "] * width
    for key, text in values.items():
        a, b = layout[key]
        line[a - 1 : b] = text.rjust(b - a + 1)
    return "".join(line)


# --- linked mortality file ------------------------------------------------------------------


def test_lmf_parses_alive_dead_and_ineligible() -> None:
    lines = [
        lmf_line(1, "1", "0", "", "120"),
        lmf_line(2, "1", "1", "001", "35"),
        lmf_line(3, "1", "1", "", "50"),  # death without a released cause
        "000004        2.   ..                     .  .",  # under 18, all missing
    ]
    df = sources.parse_lmf(lines)
    assert df.seqn.tolist() == [1, 2, 3, 4]
    assert df.mortstat.tolist()[:3] == [0, 1, 1] and np.isnan(df.mortstat[3])
    assert df.ucod_leading.tolist() == ["", "001", "", ""]
    assert df.permth_exm.tolist()[:3] == [120, 35, 50] and np.isnan(df.permth_exm[3])


def test_lmf_rejects_duplicates_and_bad_eligibility() -> None:
    with pytest.raises(IngestionError, match="duplicate"):
        sources.parse_lmf([lmf_line(1, "1", "0", "", "1"), lmf_line(1, "1", "0", "", "2")])
    with pytest.raises(IngestionError, match="ELIGSTAT"):
        sources.parse_lmf([lmf_line(1, "7", "0", "", "1")])


def test_download_plan_covers_every_file(config: SurvivalConfig) -> None:
    plan = dict(sources.planned_downloads(config))
    assert len(plan) == 10 * 8 + 10 + 1 + 3 - 3  # 1999-2003 hold TC and HDL in one file
    assert plan["nhanes/2017/BPX_J.xpt"].endswith("/2017/DataFiles/BPX_J.xpt")
    assert "lmf/NHANES_III_MORT_2019_PUBLIC.dat" in plan
    assert all(u.startswith("https://") for u in plan.values())


def test_cycle_files_follow_the_cdc_names() -> None:
    assert sources.cycle_files(1999).hdl_column == "LBDHDL"
    assert sources.cycle_files(2003).hdl_column == "LBXHDD"
    j = sources.cycle_files(2017)
    assert (j.tc, j.hdl, j.hdl_column, j.lmf) == (
        "TCHOL_J",
        "HDL_J",
        "LBDHDD",
        "NHANES_2017_2018_MORT_2019_PUBLIC.dat",
    )


# --- NHANES 1999-2018 -----------------------------------------------------------------------


def cycle_tables(year: int, n: int = 6, seed: int = 0) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed + year)
    f = sources.cycle_files(year)
    seqn = np.arange(year * 100, year * 100 + n)
    demo = pd.DataFrame(
        {
            "SEQN": seqn,
            "RIDAGEYR": rng.integers(30, 80, n),
            "RIAGENDR": rng.integers(1, 3, n),
            "WTMEC2YR": rng.uniform(1000, 9000, n),
            "SDMVPSU": 1,
            "SDMVSTRA": 10,
            "RIDEXPRG": 2,
        }
    )
    if year <= 2001:
        demo["WTMEC4YR"] = demo.WTMEC2YR / 2
    tables = {
        f.demo: demo,
        f.bpx: pd.DataFrame(
            {"SEQN": seqn, "BPXSY1": 120.0, "BPXSY2": 124.0, "BPXSY3": 0.0, "BPXPLS": 70.0}
        ),
        f.bmx: pd.DataFrame({"SEQN": seqn, "BMXBMI": 27.0}),
        f.diq: pd.DataFrame({"SEQN": seqn, "DIQ010": 2.0}),
        f.smq: pd.DataFrame({"SEQN": seqn, "SMQ020": 2.0, "SMQ040": np.nan}),
        f.mcq: pd.DataFrame({"SEQN": seqn, **{f"MCQ160{c}": 2.0 for c in "BCDEF"}}),
        f.tc: pd.DataFrame({"SEQN": seqn, "LBXTC": 193.35}),
    }
    hdl = pd.DataFrame({"SEQN": seqn, f.hdl_column: 50.0})
    tables[f.hdl] = tables[f.tc].merge(hdl) if f.hdl == f.tc else hdl
    return tables


@pytest.mark.parametrize("year", [1999, 2003, 2017])
def test_cycle_harmonised_with_units_and_weights(year: int) -> None:
    t = cycle_tables(year)
    out = harmonise.harmonise_cycle(year, t, 10)
    demo = t[sources.cycle_files(year).demo]
    assert out.sbp.tolist() == [122.0] * 6  # a 0 reading is not a reading
    assert out.total_chol_mmol.round(3).tolist() == [5.0] * 6
    assert out.hdl_mmol.round(3).tolist() == [round(50 / 38.67, 3)] * 6
    expected = demo.WTMEC4YR * 2 / 10 if year <= 2001 else demo.WTMEC2YR / 10
    assert np.allclose(out.weight, expected)
    assert (out.prior_cvd == 0).all() and (out.smoker == 0).all() and (out.diabetes == 0).all()


def test_cycle_codes_smoking_diabetes_and_history() -> None:
    t = cycle_tables(2017)
    f = sources.cycle_files(2017)
    t[f.smq] = pd.DataFrame(
        {
            "SEQN": t[f.demo].SEQN,
            "SMQ020": [1, 1, 1, 2, 7, 1],
            "SMQ040": [1, 2, 3, np.nan, np.nan, np.nan],
        }
    )
    t[f.diq] = pd.DataFrame({"SEQN": t[f.demo].SEQN, "DIQ010": [1, 2, 3, 7, 9, 1]})
    mcq = {f"MCQ160{c}": [2.0] * 6 for c in "BCDEF"}
    mcq["MCQ160E"] = [1, 2, 2, 9, 2, 2]  # heart attack yes / no / unknown
    t[f.mcq] = pd.DataFrame({"SEQN": t[f.demo].SEQN, **mcq})
    out = harmonise.harmonise_cycle(2017, t, 10)
    assert out.smoker.tolist()[:4] == [1.0, 1.0, 0.0, 0.0] and out.smoker[4:].isna().all()
    assert out.diabetes.tolist()[:3] == [1.0, 0.0, 0.0] and out.diabetes[3:5].isna().all()
    assert out.prior_cvd.tolist()[:3] == [1.0, 0.0, 0.0] and np.isnan(out.prior_cvd[3])


def test_cycle_missing_file_or_column_fails_loudly() -> None:
    t = cycle_tables(2017)
    del t["BMX_J"]
    with pytest.raises(IngestionError, match="missing file BMX_J"):
        harmonise.harmonise_cycle(2017, t, 10)
    t = cycle_tables(2017)
    t["BPX_J"] = t["BPX_J"].drop(columns="BPXPLS")
    with pytest.raises(IngestionError, match="BPXPLS"):
        harmonise.harmonise_cycle(2017, t, 10)


def test_xpt_zero_is_read_as_zero(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = pd.DataFrame({"SEQN": [1.0, 2.0], "WTMEC2YR": [5.397605346934028e-79, 1234.5]})
    monkeypatch.setattr(pd, "read_sas", lambda *a, **k: fake.copy())
    out = harmonise.read_xpt(tmp_path / "DEMO_J.xpt")
    assert out.WTMEC2YR.tolist() == [0.0, 1234.5]


# --- NHANES III -----------------------------------------------------------------------------


def nhanes3_lines(n: int = 4) -> dict[str, list[str]]:
    lay = sources.NHANES3_LAYOUT
    adult, exam, lab = [], [], []
    for i in range(1, n + 1):
        adult.append(
            fixed_line(
                {
                    "seqn": f"{i:05d}",
                    "hssex": "1" if i % 2 else "2",
                    "hsageir": "55",
                    "sdppsu6": "1",
                    "sdpstra6": "12",
                    "had1": "2",
                    "hac1c": "2",
                    "hac1d": "2",
                    "haf10": "1" if i == 4 else "2",
                    "har1": "1",
                    "har3": "1" if i == 1 else "2",
                },
                lay["adult.dat"],
                3346,
            )
        )
        exam.append(
            fixed_line(
                {
                    "seqn": f"{i:05d}",
                    "wtpfex6": "001234.56",
                    "pep6dr": "072",
                    "pepmnk1r": "888" if i == 2 else "131",
                    "bmpbmi": "8888" if i == 3 else "26.4",
                    "mapf12r": "2",
                },
                lay["exam.dat"],
                6229,
            )
        )
        lab.append(
            fixed_line({"seqn": f"{i:05d}", "tcp": "212", "hdp": "045"}, lay["lab.dat"], 1977)
        )
    return {"adult.dat": adult, "exam.dat": exam, "lab.dat": lab}


def test_nhanes3_layout_and_missing_codes() -> None:
    lines = nhanes3_lines()
    tables = {k: sources.parse_fixed(v, sources.NHANES3_LAYOUT[k]) for k, v in lines.items()}
    out = harmonise.harmonise_nhanes3(tables)
    assert out.sbp.tolist()[0] == 131 and np.isnan(out.sbp[1])  # 888 = blank
    assert np.isnan(out.bmi[2]) and out.bmi[0] == pytest.approx(26.4)
    assert out.smoker.tolist() == [1.0, 0.0, 0.0, 0.0]
    assert out.prior_cvd.tolist() == [0.0, 0.0, 0.0, 1.0]
    assert out.weight.tolist() == [1234.56] * 4
    assert out.total_chol_mmol[0] == pytest.approx(212 / 38.67)


# --- population, schema, end-to-end prepare -------------------------------------------------


def test_population_steps_are_counted_in_order(config: SurvivalConfig) -> None:
    base = people(50, 3).drop(columns=["eligstat", "mortstat", "ucod_leading", "months"])
    base.loc[0, "age"] = 25
    base.loc[1, "pregnant"] = 1.0
    base.loc[2, "prior_cvd"] = 1.0
    base.loc[3, "prior_cvd"] = np.nan
    base.loc[4, "weight"] = 0.0
    base.loc[5, "sbp"] = 999.0  # out of range -> missing, not dropped
    lmf = pd.DataFrame(
        {
            "seqn": base.seqn,
            "eligstat": [2] + [1] * 49,
            "mortstat": [0] * 49 + [np.nan],
            "ucod_leading": "",
            "diabetes_mcod": 0,
            "hyperten_mcod": 0,
            "permth_int": 100,
            "permth_exm": 100,
        }
    )
    counts = Counts("nhanes")
    out = harmonise.apply_population(base, lmf, config, counts)
    assert [n for _, n in counts.steps] == [50, 49, 48, 48, 47, 46, 45, 44]
    assert counts.out_of_range["sbp"] == 1 and out.sbp.isna().sum() == 1
    check_schema(out)


def test_schema_rejects_bad_tables() -> None:
    good = people(20, 4)
    check_schema(good)
    bad = good.copy()
    bad.loc[0, "ucod_leading"] = "001"
    bad.loc[0, "mortstat"] = 0
    with pytest.raises(DataValidationError, match="living person"):
        check_schema(bad)
    with pytest.raises(DataValidationError, match="columns"):
        check_schema(good.drop(columns="pulse"))
    bad = good.copy()
    bad.loc[0, "smoker"] = 0.5
    with pytest.raises(DataValidationError, match="smoker"):
        check_schema(bad)


def test_prepare_end_to_end_writes_tables_and_counts(tmp_path: Path) -> None:
    import shutil

    shutil.copytree(REPO / "configs", tmp_path / "configs")
    settings = load_settings(tmp_path, environ={})
    config = load_survival_config(settings)
    raw = sources.raw_dir(settings.data_dir)
    xpt: dict[str, pd.DataFrame] = {}
    for year in sources.CYCLES:
        tables = cycle_tables(year)
        xpt.update(tables)
        f = sources.cycle_files(year)
        (raw / "lmf").mkdir(parents=True, exist_ok=True)
        seqn = tables[f.demo].SEQN
        (raw / "lmf" / f.lmf).write_text(
            "\n".join(
                lmf_line(int(s), "1", "1" if i == 0 else "0", "001" if i == 0 else "", "60")
                for i, s in enumerate(seqn)
            )
            + "\n"
        )
    (raw / "nhanes3").mkdir(parents=True)
    for name, lines in nhanes3_lines().items():
        (raw / "nhanes3" / name).write_text("\n".join(lines) + "\n")
    (raw / "lmf" / sources.LMF_NHANES3).write_text(
        "\n".join(lmf_line(i, "1", "0", "", "300") for i in range(1, 5)) + "\n"
    )
    summary = harmonise.prepare(settings, config, reader=lambda p: xpt[p.stem])
    nh = summary["surveys"]["nhanes"]
    assert nh["people"] == 60 and nh["heart_disease_deaths"] == 10
    assert summary["surveys"]["nhanes3"]["people"] == 3  # one had a heart attack before
    table = pd.read_parquet(settings.data_dir / "processed" / "survival" / "nhanes.parquet")
    assert tuple(table.columns) == COLUMNS
    text = (settings.reports_dir / "survival" / "counts.md").read_text()
    assert "No prior heart disease or stroke" in text and "NHANES III" in text


# --- config ---------------------------------------------------------------------------------


def _with(tmp_path: Path, change: dict[str, object]) -> None:
    import shutil

    shutil.copytree(REPO / "configs", tmp_path / "configs")
    path = tmp_path / "configs" / "survival.yaml"
    data = yaml.safe_load(path.read_text())
    data.update(change)
    path.write_text(yaml.safe_dump(data))
    load_survival_config(load_settings(tmp_path, environ={}))


def test_config_rejects_bad_horizons_and_india(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        _with(tmp_path / "a", {"horizons_years": [1, 1.25, 10]})
    with pytest.raises(ConfigError):
        _with(
            tmp_path / "b",
            {"india": {"source": None, "year": None, "rates_per_100k": {"male": {"30-39": 1.0}}}},
        )
    bands = {b: 10.0 for b in ("30-39", "40-49", "50-59", "60-69", "70-79")}
    with pytest.raises(ConfigError):  # reference table must be complete too
        _with(
            tmp_path / "c",
            {
                "india": {
                    "source": "x",
                    "year": 2019,
                    "rates_per_100k": {"male": bands, "female": bands},
                    "us_reference_per_100k": {"male": bands},
                }
            },
        )


def test_real_config_matches_the_plan(config: SurvivalConfig) -> None:
    assert config.horizons_years == (1, 1.5, 2, 3, 5, 7, 10)
    assert config.steps == 20 and config.step_of(1.5) == 3
    assert config.outcomes["heart"].codes == ["001"]
    assert 2015 not in config.outcomes["heart_stroke"].cycles  # 005 not released for 2015-2018
    # D-65: WHO GHE 2019, India and US from the same file, so the ratio is like with like
    assert config.india.ready and config.india.year == 2019
    assert "WHO Global Health Estimates" in str(config.india.source)
    assert set(config.india.us_reference_per_100k) == {"male", "female"}
