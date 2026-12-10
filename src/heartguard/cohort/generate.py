"""Cohort generator (T-14.1): the data-generating mechanism of docs/26 §8.

All parameters come from ``configs/cohort_simulation.yaml`` (with sources) and the pinned evidence
tables; nothing dataset-specific is written here (D-051). People are simulated in independent,
seeded chunks with yearly discrete-time steps:

1. baseline draw (age band, sex, residence; SBP, cholesterol, HDL and a latent diabetes score
   through a Gaussian copula; smoking; hypertension treatment);
2. each year: age-curve drift and random walk, quitting, new diabetes, treatment tracking the
   published cascade, statins;
3. cause-specific hazards for first MI and first stroke, non-CVD death and dropout.

The hazard level ``k`` per sex is calibrated on a pilot so that incidence at ages 35-70 matches
the configured target (PURE South Asia).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm

from heartguard.config.cohort_config import CohortConfig, resolve
from heartguard.config.settings import Settings

SEXES = ("male", "female")
CAUSES = ("mi", "stroke")
RESIDENCES = ("rural", "urban")
CELLS = tuple((s, r) for s in SEXES for r in RESIDENCES)
SMOKING = ("never", "current", "former")
OUTCOMES = ("none", "mi", "stroke", "non_cvd_death", "dropout")
NCD_SEX = {"male": "men", "female": "women"}
CALIBRATION_AGES = (35, 70)
PILOT_PEOPLE = 200_000
# Plausible measured ranges; draws outside are clipped (they are tails of a normal model).
CLIP = {"sbp": (80.0, 250.0), "tc": (2.0, 12.0), "hdl": (0.3, 3.0)}


def _band_start(band: str) -> int:
    return int(band.split("-")[0])


def _curve(rows: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
    """Band means as a curve over age (band midpoints) for linear interpolation."""
    bands = sorted(rows, key=_band_start)
    return np.array([_band_start(b) + 2.5 for b in bands]), np.array([rows[b] for b in bands])


@dataclass(frozen=True)
class Inputs:
    """Config values resolved into arrays the simulation uses."""

    means: dict[str, dict[str, tuple[np.ndarray, np.ndarray]]]  # var -> sex -> (ages, means)
    treated_share: dict[str, dict[int, float]]  # sex -> band start -> treated / hypertensive
    cvd_hazard_shape: dict[tuple[str, str], dict[int, float]]  # (sex, residence) -> band -> a
    noncvd_death: dict[tuple[str, str], dict[int, float]]  # (sex, residence) -> band -> annual p
    corr_names: tuple[str, ...]
    corr: np.ndarray
    params: dict[str, Any] = field(default_factory=dict)


def _annual(q5: float) -> float:
    return float(1.0 - (1.0 - q5) ** (1.0 / 5.0))


def resolve_inputs(
    settings: Settings, config: CohortConfig, corr_scale: float = 1.0, mi_share_shift: float = 0.0
) -> Inputs:
    """Turn the config and evidence tables into simulation inputs (sensitivity knobs included)."""
    b, t, e, c = config.baseline, config.transitions, config.events, config.competing
    means = {
        var: {sex: _curve(resolve(settings, config, ref)[NCD_SEX[sex]]) for sex in SEXES}
        for var, ref in (
            ("sbp", b.sbp_mean_by_age_sex),
            ("tc", b.tc_mean_by_age_sex),
            ("hdl", b.hdl_mean_by_age_sex),
        )
    }
    cascade = resolve(settings, config, b.hypertension_cascade_by_age_sex)
    treated = {
        sex: {_band_start(band): row["treated"] for band, row in cascade[NCD_SEX[sex]].items()}
        for sex in SEXES
    }
    nqx = resolve(settings, config, c.non_cvd_death)
    share_30_69 = c.cvd_share_of_deaths_30_69.value
    share_70 = c.cvd_share_of_deaths_70_plus.value
    shape: dict[tuple[str, str], dict[int, float]] = {}
    noncvd: dict[tuple[str, str], dict[int, float]] = {}
    for sex in SEXES:
        for res in RESIDENCES:
            shape[sex, res], noncvd[sex, res] = {}, {}
            for band, q5 in nqx[res][sex].items():
                start = int(band)
                share = share_30_69[f"{sex}_{res}"] if start < 70 else share_70[sex]
                annual = _annual(q5)
                shape[sex, res][start] = annual * share
                noncvd[sex, res][start] = annual * (1.0 - share)
    names, corr = config.correlations.matrix(corr_scale)
    mi_share = {
        s: float(np.clip(v + mi_share_shift, 0.01, 0.99))
        for s, v in e.mi_share_of_first_events.value.items()
    }
    params = {
        "sex_share": config.cohort.sex_share.value,
        "residence_share": config.cohort.residence_share.value,
        "baseline_age": tuple(config.cohort.baseline_age.value),
        "sd": {"sbp": b.sbp_sd.value, "tc": b.tc_sd.value, "hdl": b.hdl_sd.value},
        "tc_urban_minus_rural": b.tc_urban_minus_rural.value,
        "smoking": b.current_smoking.value,
        "diabetes_prevalence": b.diabetes_prevalence_30_74.value,
        "diabetes_or_10y": b.diabetes_odds_ratio_per_10y.value,
        "sbp_rw": t.sbp_random_walk_sd.value,
        "lipid_rw": t.lipids_random_walk_sd.value,
        "bp_effect": t.hypertension_treatment_effect_mmhg.value,
        "quit": t.smoking_quit_per_year.value,
        "start": t.smoking_start_per_year.value,
        "diabetes_incidence": {
            s: v / 1000.0 for s, v in t.diabetes_incidence_per_1000py.value.items()
        },
        "diabetes_under_45": t.diabetes_incidence_under_45_factor.value,
        "statin_share": t.statin_primary_use.value,
        "statin_threshold": t.statin_threshold_tc_mmol.value,
        "statin_effect": t.statin_effect_tc_mmol.value,
        "target": {s: e.target_incidence_per_1000py.value[s] / 1000.0 for s in SEXES},
        "rural_to_urban": e.target_incidence_per_1000py.value["rural"]
        / e.target_incidence_per_1000py.value["urban"],
        "mi_share": mi_share,
        "rr_mi": e.relative_risk_mi.value,
        "rr_stroke": e.relative_risk_stroke.value,
        "dropout_1": c.dropout_year_1.value,
        "dropout": c.dropout_per_year_after.value,
        "dropout_factor": c.dropout_urban_men_under_45_factor.value,
        "years": max(config.cohort.visit_years.value),
        "visits": tuple(config.cohort.visit_years.value),
    }
    return Inputs(means, treated, shape, noncvd, names, corr, params)


def _by_band(table: dict[int, float], age: np.ndarray) -> np.ndarray:
    starts = np.array(sorted(table))
    values = np.array([table[s] for s in starts])
    idx = np.clip(np.searchsorted(starts, age, side="right") - 1, 0, len(starts) - 1)
    return values[idx]


def _mean(inputs: Inputs, var: str, sex: np.ndarray, age: np.ndarray) -> np.ndarray:
    out = np.empty(age.shape)
    for s in SEXES:
        m = sex == s
        ages, means = inputs.means[var][s]
        out[m] = np.interp(age[m], ages, means)
    return out


def _diabetes_intercept(prevalence: float, log_or: float, ages: np.ndarray) -> float:
    """Logit intercept so the mean prevalence over ``ages`` equals ``prevalence``."""
    lo, hi = -10.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        p = 1 / (1 + np.exp(-(mid + log_or * (ages - 52.0) / 10.0)))
        lo, hi = (mid, hi) if p.mean() < prevalence else (lo, mid)
    return (lo + hi) / 2


def _lipid_cuts(ratio: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "quintile": np.quantile(ratio, [0.2, 0.4, 0.6, 0.8]),
        "tertile": np.quantile(ratio, [1 / 3, 2 / 3]),
    }


@dataclass
class State:
    """One chunk of people; arrays are indexed by person."""

    person_id: np.ndarray
    sex: np.ndarray
    residence: np.ndarray
    baseline_age: np.ndarray
    age: np.ndarray
    raw_sbp: np.ndarray
    raw_tc: np.ndarray
    hdl: np.ndarray
    smoking: np.ndarray  # 0 never, 1 current, 2 former
    diabetes: np.ndarray
    bp_treated: np.ndarray
    statin: np.ndarray
    at_risk: np.ndarray

    def sbp(self, inputs: Inputs) -> np.ndarray:
        return self.raw_sbp + np.where(self.bp_treated, inputs.params["bp_effect"], 0.0)

    def tc(self, inputs: Inputs) -> np.ndarray:
        return self.raw_tc + np.where(self.statin, inputs.params["statin_effect"], 0.0)


def _baseline(inputs: Inputs, rng: np.random.Generator, first_id: int, n: int) -> State:
    p = inputs.params
    sex = rng.choice(SEXES, size=n, p=[p["sex_share"][s] for s in SEXES])
    residence = rng.choice(RESIDENCES, size=n, p=[p["residence_share"][r] for r in RESIDENCES])
    low, high = p["baseline_age"]
    bands = np.arange(low, high + 1, 5)
    band = rng.choice(bands, size=n)
    age = np.minimum(band + rng.integers(0, 5, size=n), high).astype(float)

    z = rng.multivariate_normal(np.zeros(len(inputs.corr_names)), inputs.corr, size=n)
    col = {name: z[:, i] for i, name in enumerate(inputs.corr_names)}
    urban_share = p["residence_share"]["urban"]
    tc_offset = (
        np.where(residence == "urban", 1 - urban_share, -urban_share) * p["tc_urban_minus_rural"]
    )
    raw_sbp = _mean(inputs, "sbp", sex, age) + p["sd"]["sbp"] * col["sbp"]
    raw_tc = _mean(inputs, "tc", sex, age) + tc_offset + p["sd"]["tc"] * col["tc"]
    hdl = _mean(inputs, "hdl", sex, age) + p["sd"]["hdl"] * col["hdl"]

    log_or = np.log(p["diabetes_or_10y"])
    intercept = _diabetes_intercept(p["diabetes_prevalence"], log_or, np.arange(low, high + 1.0))
    prevalence = 1 / (1 + np.exp(-(intercept + log_or * (age - 52.0) / 10.0)))
    diabetes = col["diabetes"] > norm.ppf(1 - prevalence)

    smoking = (rng.random(n) < np.array([p["smoking"][s] for s in sex])).astype(np.int8)
    hypertensive = raw_sbp >= 140
    share = np.empty(n)
    for s in SEXES:
        share[sex == s] = _by_band(inputs.treated_share[s], age[sex == s])
    bp_treated = hypertensive & (rng.random(n) < share)
    high_tc = raw_tc >= p["statin_threshold"]
    statin = high_tc & (rng.random(n) < p["statin_share"])
    return State(
        person_id=np.arange(first_id, first_id + n, dtype=np.int64),
        sex=sex,
        residence=residence,
        baseline_age=age.astype(np.int16),
        age=age,
        raw_sbp=np.clip(raw_sbp, *CLIP["sbp"]),
        raw_tc=np.clip(raw_tc, *CLIP["tc"]),
        hdl=np.clip(hdl, *CLIP["hdl"]),
        smoking=smoking,
        diabetes=diabetes,
        bp_treated=bp_treated,
        statin=statin,
        at_risk=np.ones(n, dtype=bool),
    )


def _relative_risks(
    inputs: Inputs, st: State, cuts: dict[str, np.ndarray]
) -> tuple[np.ndarray, np.ndarray]:
    p = inputs.params
    current = st.smoking == 1
    hypertension = (st.raw_sbp >= 140) | st.bp_treated
    ratio = st.tc(inputs) / st.hdl
    q = np.searchsorted(cuts["quintile"], ratio)  # 0..4
    t = np.searchsorted(cuts["tertile"], ratio)  # 0..2
    rr_mi = (
        np.where(current, p["rr_mi"]["smoking"], 1.0)
        * np.where(hypertension, p["rr_mi"]["hypertension"], 1.0)
        * np.where(st.diabetes, p["rr_mi"]["diabetes"], 1.0)
        * p["rr_mi"]["lipid_top_vs_bottom_quintile"] ** (q / 4.0)
    )
    rr_stroke = (
        np.where(current, p["rr_stroke"]["smoking"], 1.0)
        * np.where(hypertension, p["rr_stroke"]["hypertension"], 1.0)
        * np.where(st.diabetes, p["rr_stroke"]["diabetes"], 1.0)
        * p["rr_stroke"]["lipid_top_vs_bottom_tertile"] ** (t / 2.0)
    )
    return rr_mi, rr_stroke


def _cell(table: dict[tuple[str, str], dict[int, float]], st: State) -> np.ndarray:
    out = np.empty(st.age.shape)
    for s in SEXES:
        for r in RESIDENCES:
            m = (st.sex == s) & (st.residence == r)
            out[m] = _by_band(table[s, r], st.age[m])
    return out


def _track_share(
    rng: np.random.Generator, eligible: np.ndarray, on: np.ndarray, target: np.ndarray
) -> np.ndarray:
    """Start ``on`` among eligible people so the on-share reaches ``target`` (per person)."""
    total = eligible.sum()
    if total == 0:
        return on
    need = max(0.0, float((target * eligible).sum()) - float((on & eligible).sum()))
    off = eligible & ~on
    if off.sum() == 0:
        return on
    started: np.ndarray = on | (off & (rng.random(on.shape) < min(1.0, need / off.sum())))
    return started


@dataclass
class Records:
    visits: list[pd.DataFrame] = field(default_factory=list)
    outcomes: list[pd.DataFrame] = field(default_factory=list)
    hazard_sum: dict[tuple[str, tuple[str, str]], float] = field(
        default_factory=lambda: {(c, cell): 0.0 for c in CAUSES for cell in CELLS}
    )
    person_years: dict[tuple[str, str], float] = field(
        default_factory=lambda: dict.fromkeys(CELLS, 0.0)
    )


def _visit(inputs: Inputs, st: State, year: int) -> pd.DataFrame:
    m = st.at_risk
    return pd.DataFrame(
        {
            "person_id": st.person_id[m],
            "visit_year": np.int8(year),
            "age": st.age[m].astype(np.int16),
            "sbp": np.round(st.sbp(inputs)[m], 1),
            "total_cholesterol_mmol": np.round(st.tc(inputs)[m], 2),
            "hdl_mmol": np.round(st.hdl[m], 2),
            "smoking": pd.Categorical.from_codes(st.smoking[m], list(SMOKING)),
            "diabetes": st.diabetes[m],
            "bp_treated": st.bp_treated[m],
            "statin": st.statin[m],
        }
    )


def simulate_chunk(
    inputs: Inputs,
    rng: np.random.Generator,
    first_id: int,
    n: int,
    k: dict[str, dict[tuple[str, str], float]],
    cuts: dict[str, np.ndarray] | None,
    records: Records,
) -> dict[str, np.ndarray]:
    """Simulate ``n`` people for the follow-up; returns the lipid cut-points used."""
    p = inputs.params
    st = _baseline(inputs, rng, first_id, n)
    if cuts is None:
        cuts = _lipid_cuts(st.tc(inputs) / st.hdl)
    event = np.zeros(n, dtype=np.int8)  # 0 none, 1 MI, 2 stroke, 3 non-CVD death, 4 dropout
    time = np.full(n, float(p["years"]))
    cell_mask = {cell: (st.sex == cell[0]) & (st.residence == cell[1]) for cell in CELLS}
    k_mi, k_stroke = np.empty(n), np.empty(n)
    for cell, m in cell_mask.items():
        k_mi[m], k_stroke[m] = k["mi"][cell], k["stroke"][cell]
    for year in range(p["years"]):
        if year in p["visits"]:
            records.visits.append(_visit(inputs, st, year))
        live = st.at_risk
        rr_mi, rr_stroke = _relative_risks(inputs, st, cuts)
        shape = _cell(inputs.cvd_hazard_shape, st)
        base_mi, base_stroke = shape * rr_mi, shape * rr_stroke
        h_mi, h_stroke = k_mi * base_mi, k_stroke * base_stroke
        h_death = -np.log1p(-_cell(inputs.noncvd_death, st))
        in_window = live & (st.age >= CALIBRATION_AGES[0]) & (st.age < CALIBRATION_AGES[1])
        for cell, cm in cell_mask.items():
            m = in_window & cm
            records.hazard_sum["mi", cell] += float(base_mi[m].sum())
            records.hazard_sum["stroke", cell] += float(base_stroke[m].sum())
            records.person_years[cell] += float(m.sum())
        total = h_mi + h_stroke + h_death
        happens = live & (rng.random(n) < -np.expm1(-total))
        u = rng.random(n) * total
        kind = np.where(u < h_mi, 1, np.where(u < h_mi + h_stroke, 2, 3))
        event[happens] = kind[happens]
        time[happens] = year + rng.random(int(happens.sum()))
        st.at_risk &= ~happens
        drop_p = np.where(year == 0, p["dropout_1"], p["dropout"]) * np.where(
            (st.sex == "male") & (st.residence == "urban") & (st.age < 45), p["dropout_factor"], 1.0
        )
        drops = st.at_risk & (rng.random(n) < drop_p)
        event[drops], time[drops] = 4, year + 1.0
        st.at_risk &= ~drops
        _step(inputs, st, rng)
    if p["years"] in p["visits"]:
        records.visits.append(_visit(inputs, st, p["years"]))
    records.outcomes.append(
        pd.DataFrame(
            {
                "person_id": st.person_id,
                "sex": pd.Categorical(st.sex, list(SEXES)),
                "residence": pd.Categorical(st.residence, list(RESIDENCES)),
                "baseline_age": st.baseline_age,
                "outcome": pd.Categorical.from_codes(event, list(OUTCOMES)),
                "time_years": np.round(time, 3),
            }
        )
    )
    return cuts


def _step(inputs: Inputs, st: State, rng: np.random.Generator) -> None:
    """One year of ageing, risk-factor change and treatment for people still followed."""
    p, n, live = inputs.params, st.age.shape[0], st.at_risk
    nxt = st.age + 1
    for var, arr, rw in (("sbp", st.raw_sbp, p["sbp_rw"]), ("tc", st.raw_tc, p["lipid_rw"])):
        drift = _mean(inputs, var, st.sex, nxt) - _mean(inputs, var, st.sex, st.age)
        arr += np.where(live, drift + rw * rng.standard_normal(n), 0.0)
        np.clip(arr, *CLIP[var], out=arr)
    st.hdl += np.where(
        live,
        _mean(inputs, "hdl", st.sex, nxt)
        - _mean(inputs, "hdl", st.sex, st.age)
        + p["lipid_rw"] * rng.standard_normal(n),
        0.0,
    )
    np.clip(st.hdl, *CLIP["hdl"], out=st.hdl)
    current = st.smoking == 1
    st.smoking[live & current & (rng.random(n) < p["quit"])] = 2
    st.smoking[live & (st.smoking == 0) & (rng.random(n) < p["start"])] = 1
    rate = np.array([p["diabetes_incidence"][s] for s in st.sex]) * np.where(
        st.age < 45, p["diabetes_under_45"], 1.0
    )
    st.diabetes |= live & (rng.random(n) < -np.expm1(-rate))
    st.age = np.where(live, nxt, st.age)
    hypertensive = live & ((st.raw_sbp >= 140) | st.bp_treated)
    for s in SEXES:
        m = st.sex == s
        target = _by_band(inputs.treated_share[s], st.age[m])
        st.bp_treated[m] = _track_share(rng, hypertensive[m], st.bp_treated[m], target)
    high = live & (st.raw_tc >= p["statin_threshold"])
    st.statin = _track_share(rng, high, st.statin, np.full(n, p["statin_share"]))


@dataclass(frozen=True)
class Cohort:
    visits: pd.DataFrame
    outcomes: pd.DataFrame
    k: dict[str, dict[str, float]]  # cause -> "sex_residence" -> level
    lipid_cuts: dict[str, list[float]]


def _cell_targets(
    p: dict[str, Any], person_years: dict[tuple[str, str], float]
) -> dict[tuple[str, str], float]:
    """Incidence per sex and residence: the sex target, split with the rural:urban ratio."""
    out = {}
    for sex in SEXES:
        total = person_years[sex, "rural"] + person_years[sex, "urban"]
        f_rural = person_years[sex, "rural"] / total
        urban = p["target"][sex] / (p["rural_to_urban"] * f_rural + (1 - f_rural))
        out[sex, "urban"], out[sex, "rural"] = urban, urban * p["rural_to_urban"]
    return out


def _lipid_cuts_from_pilot(inputs: Inputs, seed: int, n: int) -> dict[str, np.ndarray]:
    """TC/HDL quintile and tertile cut-points of the baseline population (fixed for the run)."""
    st = _baseline(inputs, np.random.default_rng(np.random.SeedSequence([seed, 999_999])), 0, n)
    return _lipid_cuts(st.tc(inputs) / st.hdl)


def calibrate(
    inputs: Inputs, seed: int, n: int = PILOT_PEOPLE, rounds: int = 4
) -> tuple[dict[str, dict[tuple[str, str], float]], dict[str, np.ndarray]]:
    """Hazard level per cause, sex and residence from pilot runs.

    Expected events at ages 35-70 then match the sex targets, with PURE's rural:urban ratio
    within each sex and the configured MI share. The pilot is repeated with the latest levels
    because high-risk people leave the risk set sooner when hazards are higher (depletion), so
    one pass at a guessed level is biased.
    """
    p = inputs.params
    share = {"mi": p["mi_share"], "stroke": {s: 1 - v for s, v in p["mi_share"].items()}}
    k = {c: dict.fromkeys(CELLS, 1.0) for c in CAUSES}
    cuts = _lipid_cuts_from_pilot(inputs, seed, n)
    for _ in range(rounds):
        records = Records()
        rng = np.random.default_rng(np.random.SeedSequence([seed, 999_999]))
        simulate_chunk(inputs, rng, 0, n, k, cuts, records)
        rate = _cell_targets(p, records.person_years)
        k = {
            c: {
                cell: rate[cell]
                * share[c][cell[0]]
                * records.person_years[cell]
                / records.hazard_sum[c, cell]
                for cell in CELLS
            }
            for c in CAUSES
        }
    return k, cuts


def generate(
    settings: Settings,
    config: CohortConfig,
    *,
    n_people: int | None = None,
    corr_scale: float = 1.0,
    mi_share_shift: float = 0.0,
) -> Cohort:
    """Simulate the cohort. ``n_people`` overrides the configured size for tests and pilots only."""
    inputs = resolve_inputs(settings, config, corr_scale, mi_share_shift)
    seed = config.cohort.seed.value
    n_total = n_people or config.cohort.size.value
    chunk = config.cohort.chunk_people.value
    k, cuts = calibrate(inputs, seed, min(PILOT_PEOPLE, n_total))
    records = Records()
    for index, first in enumerate(range(0, n_total, chunk)):
        rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
        simulate_chunk(inputs, rng, first, min(chunk, n_total - first), k, cuts, records)
    visits = pd.concat(records.visits, ignore_index=True).sort_values(
        ["person_id", "visit_year"], ignore_index=True
    )
    outcomes = pd.concat(records.outcomes, ignore_index=True)
    outcomes.insert(1, "source", config.cohort.dataset_source)
    levels = {
        c: {f"{sex}_{res}": v for (sex, res), v in by_cell.items()} for c, by_cell in k.items()
    }
    return Cohort(visits, outcomes, levels, {name: v.tolist() for name, v in cuts.items()})


def levels_from_manifest(
    levels: dict[str, dict[str, float]],
) -> dict[str, dict[tuple[str, str], float]]:
    """Hazard levels as written in a manifest ("male_rural") back to (sex, residence) keys."""
    return {
        cause: {tuple(cell.split("_", 1)): value for cell, value in by_cell.items()}  # type: ignore[misc]
        for cause, by_cell in levels.items()
    }


def state_from_baseline(inputs: Inputs, frame: pd.DataFrame) -> State:
    """Rebuild generator state from baseline-visit rows (which also carry sex and residence)."""
    p = inputs.params
    treated = frame.bp_treated.to_numpy(dtype=bool)
    statin = frame.statin.to_numpy(dtype=bool)
    age = frame.age.to_numpy(dtype=float)
    return State(
        person_id=frame.person_id.to_numpy(dtype=np.int64),
        sex=frame.sex.astype(str).to_numpy(),
        residence=frame.residence.astype(str).to_numpy(),
        baseline_age=age.astype(np.int16),
        age=age.copy(),
        raw_sbp=frame.sbp.to_numpy(dtype=float) - np.where(treated, p["bp_effect"], 0.0),
        raw_tc=frame.total_cholesterol_mmol.to_numpy(dtype=float)
        - np.where(statin, p["statin_effect"], 0.0),
        hdl=frame.hdl_mmol.to_numpy(dtype=float).copy(),
        smoking=frame.smoking.astype(str)
        .map({v: i for i, v in enumerate(SMOKING)})
        .to_numpy(np.int8),
        diabetes=frame.diabetes.to_numpy(dtype=bool).copy(),
        bp_treated=treated.copy(),
        statin=statin.copy(),
        at_risk=np.ones(len(frame), dtype=bool),
    )


def true_risk(
    inputs: Inputs,
    k: dict[str, dict[tuple[str, str], float]],
    cuts: dict[str, np.ndarray],
    baseline: pd.DataFrame,
    rng: np.random.Generator,
    reps: int,
    years: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """True probability of a first MI or stroke within the follow-up (the estimand, docs/26 §6).

    Non-CVD death competes; there is no dropout. Risk-factor paths are simulated ``reps`` times
    from each person's baseline; events are not sampled — each year's event probability is added
    exactly along the path (conditional expectation), which removes event-sampling noise.
    Returns the mean over paths and its Monte Carlo standard error per person.
    """
    years = inputs.params["years"] if years is None else years
    runs = np.empty((reps, len(baseline)))
    for r in range(reps):
        st = state_from_baseline(inputs, baseline)
        k_mi, k_stroke = np.empty(len(baseline)), np.empty(len(baseline))
        for cell in CELLS:
            m = (st.sex == cell[0]) & (st.residence == cell[1])
            k_mi[m], k_stroke[m] = k["mi"][cell], k["stroke"][cell]
        alive, cif = np.ones(len(baseline)), np.zeros(len(baseline))
        for _ in range(years):
            rr_mi, rr_stroke = _relative_risks(inputs, st, cuts)
            shape = _cell(inputs.cvd_hazard_shape, st)
            h_cvd = k_mi * shape * rr_mi + k_stroke * shape * rr_stroke
            total = h_cvd - np.log1p(-_cell(inputs.noncvd_death, st))
            p_any = -np.expm1(-total)
            cif += alive * p_any * h_cvd / total
            alive *= 1.0 - p_any
            _step(inputs, st, rng)
        runs[r] = cif
    return runs.mean(axis=0), runs.std(axis=0, ddof=1) / np.sqrt(reps)
