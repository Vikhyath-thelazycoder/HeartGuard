"""Harmonise NHANES 1999-2018 and NHANES III into one table per survey (T-19.2).

One row per examined adult with: features (age, male, sbp, total_chol_mmol, hdl_mmol, diabetes,
smoker, bmi, pulse), survey design (weight, psu, stratum), and follow-up from the linked
mortality file (eligstat, mortstat, ucod_leading, months from the exam). Every exclusion is
counted (reports/survival/counts.md). Missing feature values stay missing here; each model drops
incomplete rows for its own feature set and logs how many.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from heartguard.config.settings import Settings
from heartguard.config.survival_config import FEATURES, SurvivalConfig
from heartguard.errors import DataValidationError, IngestionError
from heartguard.survival import sources
from heartguard.survival.sources import CYCLES, MG_DL_PER_MMOL, NHANES3

COLUMNS = (
    "seqn",
    "survey",
    "cycle",
    "weight",
    "psu",
    "stratum",
    *FEATURES,
    "pregnant",
    "prior_cvd",
    "eligstat",
    "mortstat",
    "ucod_leading",
    "months",
)
# Plausible ranges; values outside are treated as recording errors (set missing, counted).
RANGES = {
    "sbp": (60, 280),
    "total_chol_mmol": (1.5, 20.0),
    "hdl_mmol": (0.2, 5.0),
    "bmi": (12, 80),
    "pulse": (30, 200),
}


@dataclass
class Counts:
    """Exclusion log for one survey: (step, people left) in order."""

    survey: str
    steps: list[tuple[str, int]] = field(default_factory=list)
    out_of_range: dict[str, int] = field(default_factory=dict)

    def keep(self, df: pd.DataFrame, mask: pd.Series, step: str) -> pd.DataFrame:
        kept = df[mask.fillna(False).astype(bool)].copy()
        self.steps.append((step, len(kept)))
        return kept


def _yes_no(series: pd.Series, yes: int = 1, no: int = 2) -> pd.Series:
    """1/0 with anything else (refused, don't know, blank) missing."""
    out = pd.Series(np.nan, index=series.index)
    out[series == yes] = 1.0
    out[series == no] = 0.0
    return out


def _prior(cols: list[pd.Series]) -> pd.Series:
    """1 if any history question is yes, 0 if all are no, else missing."""
    frame = pd.concat(cols, axis=1)
    any_yes = (frame == 1).any(axis=1)
    all_no = (frame == 2).all(axis=1)
    return pd.Series(np.where(any_yes, 1.0, np.where(all_no, 0.0, np.nan)), index=frame.index)


def _clip_ranges(df: pd.DataFrame, counts: Counts) -> pd.DataFrame:
    for col, (lo, hi) in RANGES.items():
        bad = df[col].notna() & ~df[col].between(lo, hi)
        counts.out_of_range[col] = counts.out_of_range.get(col, 0) + int(bad.sum())
        df.loc[bad, col] = np.nan
    return df


# --- NHANES 1999-2018 -----------------------------------------------------------------------


def harmonise_cycle(year: int, tables: dict[str, pd.DataFrame], n_cycles: int) -> pd.DataFrame:
    """One NHANES cycle from its XPT tables (keyed by file name, e.g. ``DEMO_J``)."""
    f = sources.cycle_files(year)

    def get(name: str, cols: list[str]) -> pd.DataFrame:
        table = tables.get(name)
        if table is None:
            raise IngestionError(f"{year}: missing file {name}")
        missing = [c for c in ["SEQN", *cols] if c not in table.columns]
        if missing:
            raise IngestionError(f"{year}: {name} lacks columns {missing}")
        return table[["SEQN", *cols]]

    demo = get(
        f.demo,
        ["RIDAGEYR", "RIAGENDR", "WTMEC2YR", "SDMVPSU", "SDMVSTRA", "RIDEXPRG"]
        + (["WTMEC4YR"] if year <= 2001 else []),
    )
    bpx = get(f.bpx, ["BPXSY1", "BPXSY2", "BPXSY3", "BPXPLS"])
    bmx = get(f.bmx, ["BMXBMI"])
    diq = get(f.diq, ["DIQ010"])
    smq = get(f.smq, ["SMQ020", "SMQ040"])
    mcq = get(f.mcq, ["MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F"])
    tc = get(f.tc, ["LBXTC"])
    hdl = get(f.hdl, [f.hdl_column]).rename(columns={f.hdl_column: "HDL"})
    df = demo
    for t in (bpx, bmx, diq, smq, mcq, tc, hdl):
        df = df.merge(t.drop_duplicates("SEQN"), on="SEQN", how="left", validate="one_to_one")

    # Combined weights across cycles (NCHS analytic guidelines): 1999-2002 use the 4-year
    # weight x 2/k, later cycles the 2-year weight x 1/k, with k = number of 2-year cycles.
    weight = df.WTMEC4YR * 2 / n_cycles if year <= 2001 else df.WTMEC2YR / n_cycles
    readings = df[["BPXSY1", "BPXSY2", "BPXSY3"]].where(lambda v: v > 0)
    smoker = pd.Series(np.nan, index=df.index)
    smoker[df.SMQ020 == 2] = 0.0
    smoker[(df.SMQ020 == 1) & df.SMQ040.isin([1, 2])] = 1.0
    smoker[(df.SMQ020 == 1) & (df.SMQ040 == 3)] = 0.0
    diabetes = _yes_no(df.DIQ010)
    diabetes[df.DIQ010 == 3] = 0.0  # borderline counts as no (as told by a doctor)
    return pd.DataFrame(
        {
            "seqn": df.SEQN.astype(np.int64),
            "survey": "nhanes",
            "cycle": year,
            "weight": weight,
            "psu": df.SDMVPSU,
            "stratum": df.SDMVSTRA,
            "age": df.RIDAGEYR,
            "male": (df.RIAGENDR == 1).astype(float),
            "sbp": readings.mean(axis=1),
            "total_chol_mmol": df.LBXTC / MG_DL_PER_MMOL,
            "hdl_mmol": df.HDL / MG_DL_PER_MMOL,
            "diabetes": diabetes,
            "smoker": smoker,
            "bmi": df.BMXBMI,
            "pulse": df.BPXPLS,
            "pregnant": (df.RIDEXPRG == 1).astype(float),
            "prior_cvd": _prior([df[f"MCQ160{c}"] for c in "BCDEF"]),
        }
    )


def read_xpt(path: Path) -> pd.DataFrame:
    """Read an XPT file. SAS XPORT stores 0 as a tiny float (pandas gives 5.4e-79), so values
    below 1e-30 in size are set to exactly 0 (else a zero weight or BP reading passes ``> 0``)."""
    table: pd.DataFrame = pd.read_sas(path, format="xport", encoding="latin-1")
    numeric = table.select_dtypes("number").columns
    table[numeric] = table[numeric].mask(table[numeric].abs() < 1e-30, 0.0)
    return table


# --- NHANES III -----------------------------------------------------------------------------


def harmonise_nhanes3(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    adult, exam, lab = (tables[n] for n in sources.NHANES3_FILES)
    df = adult.merge(exam, on="seqn", how="inner", validate="one_to_one").merge(
        lab, on="seqn", how="left", validate="one_to_one"
    )

    def coded(series: pd.Series, missing_from: float) -> pd.Series:
        return series.where(series < missing_from)  # 888 / 8888 = blank but applicable

    smoker = pd.Series(np.nan, index=df.index)
    smoker[df.har1 == 2] = 0.0
    smoker[(df.har1 == 1) & (df.har3 == 1)] = 1.0
    smoker[(df.har1 == 1) & (df.har3 == 2)] = 0.0
    return pd.DataFrame(
        {
            "seqn": df.seqn.astype(np.int64),
            "survey": "nhanes3",
            "cycle": NHANES3,
            "weight": df.wtpfex6,
            "psu": df.sdppsu6,
            "stratum": df.sdpstra6,
            "age": df.hsageir,
            "male": (df.hssex == 1).astype(float),
            "sbp": coded(df.pepmnk1r, 888),
            "total_chol_mmol": coded(df.tcp, 888) / MG_DL_PER_MMOL,
            "hdl_mmol": coded(df.hdp, 888) / MG_DL_PER_MMOL,
            "diabetes": _yes_no(df.had1),
            "smoker": smoker,
            "bmi": coded(df.bmpbmi, 888),
            "pulse": coded(df.pep6dr, 888),
            "pregnant": (df.mapf12r == 1).astype(float),
            "prior_cvd": _prior([df.haf10, df.hac1c, df.hac1d]),
        }
    )


# --- shared steps ---------------------------------------------------------------------------


def apply_population(
    people: pd.DataFrame, lmf: pd.DataFrame, config: SurvivalConfig, counts: Counts
) -> pd.DataFrame:
    """Join follow-up and apply the inclusion steps in a fixed order, counting each."""
    pop = config.population
    df = people.merge(lmf, on="seqn", how="left", validate="one_to_one")
    df = df.rename(columns={"permth_exm": "months"})
    counts.steps.append(("In the survey files", len(df)))
    df = counts.keep(df, df.weight > 0, "Examined (exam weight above zero)")
    df = counts.keep(
        df, df.age.between(pop.age_min, pop.age_max), f"Age {pop.age_min}-{pop.age_max}"
    )
    df = counts.keep(df, df.eligstat == 1, "Eligible for mortality linkage")
    df = counts.keep(df, df.months.notna() & df.mortstat.notna(), "Follow-up time known")
    if pop.exclude_pregnant:
        df = counts.keep(df, df.pregnant != 1, "Not pregnant at the exam")
    if pop.exclude_prior_cvd:
        df = counts.keep(df, df.prior_cvd.notna(), "Heart disease / stroke history answered")
        df = counts.keep(df, df.prior_cvd == 0, "No prior heart disease or stroke")
    df = _clip_ranges(df, counts)
    return df[list(COLUMNS)].reset_index(drop=True)


def _complete(df: pd.DataFrame, config: SurvivalConfig) -> dict[str, int]:
    return {
        name: int(df[list(cols)].notna().all(axis=1).sum())
        for name, cols in config.feature_sets.items()
    }


def processed_dir(settings: Settings) -> Path:
    return settings.data_dir / "processed" / "survival"


def report_dir(settings: Settings) -> Path:
    return settings.reports_dir / "survival"


def prepare(
    settings: Settings,
    config: SurvivalConfig,
    reader: Callable[[Path], pd.DataFrame] = read_xpt,
) -> dict[str, Any]:
    """Read the downloaded files, harmonise, apply the population, write tables and counts."""
    raw = sources.raw_dir(settings.data_dir)
    out = processed_dir(settings)
    out.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {"follow_up_end": config.follow_up_end, "surveys": {}}

    frames, lmfs = [], []
    for year in CYCLES:
        f = sources.cycle_files(year)
        tables = {name: reader(raw / "nhanes" / str(year) / f"{name}.xpt") for name in f.xpt}
        frames.append(harmonise_cycle(year, tables, len(CYCLES)))
        lmfs.append(sources.read_lmf(raw / "lmf" / f.lmf))
    for name, people, lmf in (
        ("nhanes", pd.concat(frames, ignore_index=True), pd.concat(lmfs, ignore_index=True)),
        (
            "nhanes3",
            harmonise_nhanes3(sources.read_nhanes3(raw / "nhanes3")),
            sources.read_lmf(raw / "lmf" / sources.LMF_NHANES3),
        ),
    ):
        counts = Counts(name)
        table = apply_population(people, lmf, config, counts)
        check_schema(table)
        table.to_parquet(out / f"{name}.parquet", index=False)
        summary["surveys"][name] = survey_summary(table, counts, config)
    write_counts(settings, summary)
    return summary


def check_schema(table: pd.DataFrame) -> None:
    """Schema test run on every prepared table (and in the unit tests)."""
    if tuple(table.columns) != COLUMNS:
        raise DataValidationError(f"columns {list(table.columns)} != {list(COLUMNS)}")
    if table.seqn.duplicated().any() and table.survey.nunique() == 1:
        raise DataValidationError("duplicate SEQN within a survey")
    if not table.mortstat.isin([0, 1]).all():
        raise DataValidationError("MORTSTAT must be 0 or 1 after the population steps")
    if (table.months < 0).any() or (table.months > 12 * 32).any():
        raise DataValidationError("follow-up months out of range")
    if ((table.mortstat == 0) & (table.ucod_leading != "")).any():
        raise DataValidationError("a living person has a cause of death")
    for col in ("male", "diabetes", "smoker"):
        if not table[col].dropna().isin([0.0, 1.0]).all():
            raise DataValidationError(f"{col} must be 0/1")
    for col, (lo, hi) in RANGES.items():
        if not table[col].dropna().between(lo, hi).all():
            raise DataValidationError(f"{col} outside {lo}-{hi}")


def survey_summary(table: pd.DataFrame, counts: Counts, config: SurvivalConfig) -> dict[str, Any]:
    dead = table.mortstat == 1
    w = table.weight / table.weight.sum()
    return {
        "steps": counts.steps,
        "out_of_range_set_missing": counts.out_of_range,
        "people": len(table),
        "complete_by_feature_set": _complete(table, config),
        "deaths": int(dead.sum()),
        "heart_disease_deaths": int((dead & (table.ucod_leading == "001")).sum()),
        "stroke_deaths": int((dead & (table.ucod_leading == "005")).sum()),
        "deaths_without_cause": int((dead & (table.ucod_leading == "")).sum()),
        "median_follow_up_years": round(float(table.months.median()) / 12, 1),
        "missing_share": {c: round(float(table[c].isna().mean()), 4) for c in FEATURES},
        "weighted_means": {
            c: round(float((w * table[c]).sum() / w[table[c].notna()].sum()), 3) for c in FEATURES
        },
        "by_cycle": {
            str(c): {
                "people": int((table.cycle == c).sum()),
                "deaths": int(dead[table.cycle == c].sum()),
            }
            for c in sorted(table.cycle.unique())
        },
    }


def write_counts(settings: Settings, summary: dict[str, Any]) -> None:
    folder = report_dir(settings)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "counts.json").write_text(json.dumps(summary, indent=1) + "\n", "utf-8")
    lines = [
        "# P19 data: who is in the model (T-19.2)",
        "",
        "Written by `heartguard survival prepare`. Public NHANES files and NCHS public-use linked",
        f"mortality files, follow-up to {summary['follow_up_end']}. Counts only; no person-level",
        "data is stored in this repository (NCHS data use agreement).",
        "",
    ]
    titles = {
        "nhanes": "NHANES 1999-2018 (model data)",
        "nhanes3": "NHANES III 1988-1994 (external check)",
    }
    for name, s in summary["surveys"].items():
        lines += [f"## {titles[name]}", "", "| Step | People left |", "|---|---:|"]
        lines += [f"| {step} | {n:,} |" for step, n in s["steps"]]
        lines += [
            "",
            f"- Deaths: {s['deaths']:,}; heart disease (UCOD 001): {s['heart_disease_deaths']:,};"
            f" stroke (005): {s['stroke_deaths']:,};"
            f" no released cause: {s['deaths_without_cause']:,}.",
            f"- Median follow-up: {s['median_follow_up_years']} years.",
            "- Complete rows per feature set: "
            + ", ".join(f"{k} {v:,}" for k, v in s["complete_by_feature_set"].items())
            + ".",
            "- Values outside plausible ranges set to missing: "
            + (
                ", ".join(f"{k} {v}" for k, v in s["out_of_range_set_missing"].items() if v)
                or "none"
            )
            + ".",
            "",
            "| Feature | Missing | Survey-weighted mean |",
            "|---|---:|---:|",
        ]
        lines += [
            f"| {c} | {s['missing_share'][c]:.1%} | {s['weighted_means'][c]} |" for c in FEATURES
        ]
        lines.append("")
    (folder / "counts.md").write_text("\n".join(lines), "utf-8")
