"""Model data for the 10-year cohort models (T-15.1).

* features come from **one visit only** — the baseline (year 0), or the landmark visit for
  landmark models (T-15.7) — as listed in ``configs/cohort_model.yaml``;
* the outcome is (time, cause): 1 = first MI or stroke, 2 = non-CVD death (competing), 0 = censored
  (dropout, or no event by the horizon);
* people are split train/validation/calibration/test by ``person_id`` (no person in two splits),
  stratified on the configured columns;
* ``person_period`` expands people into one row per year at risk for the discrete-time models.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from heartguard.cohort.store import StoredCohort
from heartguard.config.cohort_model_config import SPLITS, CohortModelConfig

CENSORED, CVD, DEATH = 0, 1, 2
CAUSE_OF = {"mi": CVD, "stroke": CVD, "non_cvd_death": DEATH, "dropout": CENSORED, "none": CENSORED}


@dataclass(frozen=True)
class SurvivalData:
    person_id: np.ndarray
    x: pd.DataFrame  # features in config order, float
    time: np.ndarray  # years to the first of event / death / censoring, at most the horizon
    cause: np.ndarray  # CENSORED, CVD or DEATH
    baseline: pd.DataFrame  # the baseline visit row with sex and residence (true risk, WHO)

    def subset(self, rows: np.ndarray) -> SurvivalData:
        """Rows by boolean mask or by position (positions may repeat, e.g. a bootstrap)."""
        rows = np.asarray(rows)
        idx = np.flatnonzero(rows) if rows.dtype == bool else rows
        return SurvivalData(
            self.person_id[idx],
            self.x.iloc[idx].reset_index(drop=True),
            self.time[idx],
            self.cause[idx],
            self.baseline.iloc[idx].reset_index(drop=True),
        )

    def __len__(self) -> int:
        return len(self.person_id)


def baseline_rows(stored: StoredCohort, landmark: int = 0) -> pd.DataFrame:
    """The visit at year ``landmark`` joined to sex, residence and the outcome (one row per
    person still followed at that visit)."""
    base = stored.visits[stored.visits.visit_year == landmark]
    out = base.merge(stored.outcomes, on="person_id", how="inner", validate="one_to_one")
    return out.sort_values("person_id", ignore_index=True)


def features(config: CohortModelConfig, base: pd.DataFrame) -> pd.DataFrame:
    """Model features from baseline columns, as configured (D-051: no feature list in code)."""
    out = {}
    for name, spec in config.features.items():
        column = base[spec.from_]
        if spec.equals is not None:
            out[name] = (column.astype(str) == spec.equals).astype(float)
        else:
            out[name] = column.astype(float)
    return pd.DataFrame(out)


def survival_data(
    config: CohortModelConfig, stored: StoredCohort, landmark: int = 0
) -> SurvivalData:
    """People followed at the ``landmark`` visit; time is counted from that visit and the window
    is ``horizon - landmark`` years (landmark 0 = baseline, the 10-year model)."""
    base = baseline_rows(stored, landmark)
    horizon = float(config.horizon_years - landmark)
    time = base.time_years.to_numpy(dtype=float).copy() - landmark
    cause = base.outcome.astype(str).map(CAUSE_OF).to_numpy(dtype=np.int8).copy()
    after = time > horizon
    cause[after], time[after] = CENSORED, horizon
    return SurvivalData(
        base.person_id.to_numpy(dtype=np.int64), features(config, base), time, cause, base
    )


def assign_splits(config: CohortModelConfig, data: SurvivalData) -> np.ndarray:
    """Split name per person; stratified, seeded, and disjoint by construction."""
    strata = pd.DataFrame(
        {
            "cvd_event": data.cause == CVD,
            **{
                c: data.baseline[c].astype(str)
                for c in config.split.stratify_on
                if c != "cvd_event"
            },
        }
    )[list(config.split.stratify_on)]
    key = strata.astype(str).agg("|".join, axis=1).to_numpy()
    rng = np.random.default_rng(config.split.seed)
    split = np.empty(len(data), dtype=object)
    bounds = np.cumsum([config.split.fractions[s] for s in SPLITS])
    for stratum in np.unique(key):
        idx = np.flatnonzero(key == stratum)
        idx = idx[rng.permutation(len(idx))]
        cuts = np.round(bounds * len(idx)).astype(int)
        for name, lo, hi in zip(SPLITS, np.r_[0, cuts[:-1]], cuts, strict=True):
            split[idx[lo:hi]] = name
    return split


def person_period(data: SurvivalData, horizon: int) -> tuple[pd.DataFrame, np.ndarray]:
    """One row per person-year at risk: features + ``year``; label 0 none, 1 CVD, 2 death.

    An event in [y, y+1) is the label of year y. Dropout at time y+1 contributes years 0..y
    without an event.
    """
    event = data.cause != CENSORED
    rows = np.where(event, np.floor(data.time) + 1, np.ceil(data.time)).astype(int)
    rows = np.clip(rows, 1, horizon)
    owner = np.repeat(np.arange(len(data)), rows)
    start = np.repeat(np.cumsum(rows) - rows, rows)
    year = np.arange(len(owner)) - start
    last = year == rows[owner] - 1
    label = np.where(last & event[owner], data.cause[owner], CENSORED).astype(np.int8)
    x = data.x.iloc[owner].reset_index(drop=True).assign(year=year.astype(float))
    return x, label


def all_years(x: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Each person repeated for years 0..horizon-1 (for predicting a full curve)."""
    n = len(x)
    rep = x.iloc[np.repeat(np.arange(n), horizon)].reset_index(drop=True)
    return rep.assign(year=np.tile(np.arange(horizon, dtype=float), n))
