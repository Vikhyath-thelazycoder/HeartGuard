"""Cohort validation report (T-14.4): generated values vs the published targets (docs/26 §8).

Every check compares a generated quantity with its configured target, per sex (D-050), with the
configured relative tolerance. A check outside tolerance is either ``explained`` (a known,
documented reason) or ``fail``. Relative-risk recovery fits a Poisson model (IRLS with a
person-year offset) to first-year events, where the baseline visit holds exactly the risk factors
the generator used. Sensitivity runs repeat the key rates with weaker/stronger correlations and a
shifted MI share (D-053).
"""

from __future__ import annotations

import json
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict

from heartguard.cohort.generate import CALIBRATION_AGES, SEXES, generate, resolve_inputs
from heartguard.cohort.store import StoredCohort
from heartguard.config.cohort_config import CohortConfig, resolve
from heartguard.config.settings import Settings

REPORT_DIR = "cohort"
NCD_SEX = {"male": "men", "female": "women"}
Status = Literal["pass", "explained", "fail", "info"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Check(_Strict):
    name: str
    group: str
    target: float | None
    generated: float
    relative_difference: float | None
    status: Status
    note: str = ""


class SensitivityRow(_Strict):
    run: str
    incidence_male: float
    incidence_female: float
    mi_share_male: float
    mi_share_female: float


class ValidationReport(_Strict):
    label: str
    cohort: str
    sample: bool
    people: int
    tolerance: float
    checks: list[Check]
    sensitivity: list[SensitivityRow]
    summary: dict[str, int]


def _check(
    name: str, group: str, target: float, generated: float, tol: float, explain: str | None = None
) -> Check:
    rel = (generated - target) / target if target else None
    ok = rel is not None and abs(rel) <= tol
    status: Status = "pass" if ok else ("explained" if explain else "fail")
    return Check(
        name=name,
        group=group,
        target=round(target, 5),
        generated=round(generated, 5),
        relative_difference=None if rel is None else round(rel, 4),
        status=status,
        note="" if ok else (explain or ""),
    )


def incidence(outcomes: pd.DataFrame, mask: pd.Series) -> float:
    """First MI/stroke per person-year at the calibration ages."""
    low, high = CALIBRATION_AGES
    end = outcomes.baseline_age + outcomes.time_years
    years = np.clip(np.minimum(end, high) - np.maximum(outcomes.baseline_age, low), 0, None)
    event = outcomes.outcome.isin(["mi", "stroke"]) & (end >= low) & (end < high)
    return float(event[mask].sum() / years[mask].sum())


def mi_share(outcomes: pd.DataFrame, mask: pd.Series) -> float:
    events = outcomes.outcome[mask & outcomes.outcome.isin(["mi", "stroke"])]
    return float((events == "mi").mean())


def poisson_fit(
    x: np.ndarray, y: np.ndarray, exposure: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Poisson regression with log(exposure) offset by IRLS; returns (coef, standard errors)."""
    offset = np.log(exposure)
    beta = np.zeros(x.shape[1])
    beta[0] = np.log(max(y.sum(), 1) / exposure.sum())
    for _ in range(50):
        mu = np.exp(np.clip(x @ beta + offset, -30, 30))
        z = x @ beta + (y - mu) / mu
        xtw = x.T * mu
        step = np.linalg.solve(xtw @ x, xtw @ z) - beta
        beta += step
        if np.abs(step).max() < 1e-9:
            break
    mu = np.exp(x @ beta + offset)
    # Sparse fixture strata can have zero events. QR avoids squaring the condition
    # number and gives standard errors as row norms of the inverse triangular factor.
    r = np.linalg.qr(x * np.sqrt(mu[:, None]), mode="r")
    se = np.linalg.norm(np.linalg.inv(r), axis=1)
    return beta, se


def _first_year_frame(stored: StoredCohort) -> pd.DataFrame:
    base = stored.visits[stored.visits.visit_year == 0].merge(stored.outcomes, on="person_id")
    cuts = stored.manifest.lipid_cuts
    ratio = base.total_cholesterol_mmol / base.hdl_mmol
    return base.assign(
        # half the 0.001-year rounding unit, so an event recorded at 0.000 still has exposure
        exposure=np.clip(base.time_years, 0.0005, 1.0),
        mi=((base.outcome == "mi") & (base.time_years < 1)).astype(float),
        stroke=((base.outcome == "stroke") & (base.time_years < 1)).astype(float),
        smoking_now=(base.smoking == "current").astype(float),
        hypertension=(base.bp_treated | (base.sbp >= 140)).astype(float),
        diabetes_yes=base.diabetes.astype(float),
        lipid_quintile=np.searchsorted(cuts["quintile"], ratio).astype(float),
        lipid_tertile=np.searchsorted(cuts["tertile"], ratio).astype(float),
        cell=(base.baseline_age // 5 * 5).astype(str)
        + "_"
        + base.sex.astype(str)
        + "_"
        + base.residence.astype(str),
    )


def rr_recovery(stored: StoredCohort, config: CohortConfig, tol: float) -> list[Check]:
    """Re-estimate the configured relative risks from first-year events."""
    frame = _first_year_frame(stored)
    cells = pd.get_dummies(frame.cell, drop_first=True, dtype=float)
    checks = []
    specs = (
        (
            "mi",
            config.events.relative_risk_mi.value,
            "lipid_quintile",
            "lipid_top_vs_bottom_quintile",
            4,
        ),
        (
            "stroke",
            config.events.relative_risk_stroke.value,
            "lipid_tertile",
            "lipid_top_vs_bottom_tertile",
            2,
        ),
    )
    for outcome, rr, lipid_col, lipid_key, steps in specs:
        names = ["smoking_now", "hypertension", "diabetes_yes", lipid_col]
        x = np.column_stack([np.ones(len(frame)), frame[names].to_numpy(), cells.to_numpy()])
        beta, se = poisson_fit(x, frame[outcome].to_numpy(), frame.exposure.to_numpy())
        for i, (col, key) in enumerate(
            zip(names, ("smoking", "hypertension", "diabetes", lipid_key), strict=True)
        ):
            est = beta[i + 1] * (steps if col == lipid_col else 1)
            err = se[i + 1] * (steps if col == lipid_col else 1)
            target = float(rr[key])
            within_ci = abs(est - np.log(target)) <= 1.96 * err
            check = _check(
                f"relative_risk_{outcome}",
                key,
                target,
                float(np.exp(est)),
                tol,
                explain=(
                    f"configured value inside the 95 % CI "
                    f"{np.exp(est - 1.96 * err):.2f}–{np.exp(est + 1.96 * err):.2f}"
                    if within_ci
                    else None
                ),
            )
            checks.append(check)
    return checks


def _expected_noncvd(
    settings: Settings, config: CohortConfig, base: pd.DataFrame
) -> dict[str, float]:
    inputs = resolve_inputs(settings, config)
    out = {}
    for sex in SEXES:
        rows = base[base.sex == sex]
        rates = [
            inputs.noncvd_death[sex, res][int(age // 5 * 5)]
            for age, res in zip(rows.baseline_age, rows.residence.astype(str), strict=True)
        ]
        out[sex] = float(np.mean(rates))
    return out


def build_report(
    settings: Settings,
    config: CohortConfig,
    stored: StoredCohort,
    *,
    sensitivity_people: int | None = 200_000,
) -> ValidationReport:
    """Compare a stored cohort with its targets and write ``reports/cohort/validation.*``."""
    tol = float(config.validation.relative_tolerance.value)
    o, v = stored.outcomes, stored.visits
    base = v[v.visit_year == 0].merge(o, on="person_id")
    base = base.assign(band=(base.baseline_age // 5 * 5))
    checks: list[Check] = []

    for sex, share in config.baseline.current_smoking.value.items():
        rows = base[base.sex == sex]
        checks.append(
            _check("current_smoking", sex, share, float((rows.smoking == "current").mean()), tol)
        )
    checks.append(
        _check(
            "diabetes_prevalence_30_74",
            "all",
            config.baseline.diabetes_prevalence_30_74.value,
            float(base.diabetes.mean()),
            tol,
        )
    )
    tables = {
        "sbp_mean": resolve(settings, config, config.baseline.sbp_mean_by_age_sex),
        "tc_mean": resolve(settings, config, config.baseline.tc_mean_by_age_sex),
    }
    cascade = resolve(settings, config, config.baseline.hypertension_cascade_by_age_sex)
    for sex in SEXES:
        for band, rows in base[base.sex == sex].groupby("band"):
            key = f"{band}-{band + 4}"
            group = f"{sex} {key}"
            checks.append(
                _check(
                    "sbp_mean",
                    group,
                    tables["sbp_mean"][NCD_SEX[sex]][key],
                    float(rows.sbp.mean()),
                    tol,
                )
            )
            checks.append(
                _check(
                    "total_cholesterol_mean",
                    group,
                    tables["tc_mean"][NCD_SEX[sex]][key],
                    float(rows.total_cholesterol_mmol.mean()),
                    tol,
                )
            )
            generated = float((rows.bp_treated | (rows.sbp >= 140)).mean())
            target = cascade[NCD_SEX[sex]][key]["prevalence"]
            checks.append(
                _check(
                    "hypertension_prevalence",
                    group,
                    target,
                    generated,
                    tol,
                    explain=(
                        "target also counts diastolic ≥ 90 mmHg, which the cohort does not simulate"
                        if generated < target
                        else None
                    ),
                )
            )

    targets = config.events.target_incidence_per_1000py.value
    shares = config.events.mi_share_of_first_events.value
    for sex in SEXES:
        mask = o.sex == sex
        checks.append(
            _check("cvd_incidence_per_1000py", sex, targets[sex], 1000 * incidence(o, mask), tol)
        )
        checks.append(_check("mi_share_of_first_events", sex, shares[sex], mi_share(o, mask), tol))
    rural, urban = (incidence(o, o.residence == r) for r in ("rural", "urban"))
    checks.append(
        _check(
            "rural_to_urban_incidence_ratio",
            "all",
            targets["rural"] / targets["urban"],
            rural / urban,
            tol,
        )
    )
    by_sex = {s: incidence(o, o.sex == s) for s in SEXES}
    checks.append(
        Check(
            name="cvd_incidence_sex_standardised_per_1000py",
            group="50:50 men:women",
            target=None,
            generated=round(500 * (by_sex["male"] + by_sex["female"]), 5),
            relative_difference=None,
            status="info",
            note=(
                f"crude pooled {1000 * incidence(o, o.sex.notna()):.2f} "
                f"(cohort is {config.cohort.sex_share.value['male']:.0%} men, D-050)"
            ),
        )
    )

    expected = _expected_noncvd(settings, config, base)
    for sex in SEXES:
        rows = base[base.sex == sex]
        died = ((rows.outcome == "non_cvd_death") & (rows.time_years < 1)).mean()
        checks.append(_check("non_cvd_death_year_1", sex, expected[sex], float(died), tol))
    young_urban_men = (
        (base.sex == "male") & (base.residence == "urban") & (base.baseline_age < 45)
    ).mean()
    c = config.competing
    expected_drop = c.dropout_year_1.value * (
        1 + (c.dropout_urban_men_under_45_factor.value - 1) * young_urban_men
    )
    still = base[base.time_years >= 1]
    checks.append(
        _check(
            "dropout_year_1",
            "all",
            float(expected_drop),
            float(((still.outcome == "dropout") & (still.time_years == 1)).mean()),
            tol,
        )
    )
    checks.extend(rr_recovery(stored, config, tol))

    sensitivity = []
    if sensitivity_people:
        runs = [
            ("corr x0.5", 0.5, 0.0),
            ("corr x1.5", 1.5, 0.0),
            ("mi share -0.10", 1.0, -0.10),
            ("mi share +0.10", 1.0, 0.10),
        ]
        for label, scale, shift in runs:
            run = generate(
                settings,
                config,
                n_people=sensitivity_people,
                corr_scale=scale,
                mi_share_shift=shift,
            ).outcomes
            sensitivity.append(
                SensitivityRow(
                    run=label,
                    incidence_male=round(1000 * incidence(run, run.sex == "male"), 2),
                    incidence_female=round(1000 * incidence(run, run.sex == "female"), 2),
                    mi_share_male=round(mi_share(run, run.sex == "male"), 3),
                    mi_share_female=round(mi_share(run, run.sex == "female"), 3),
                )
            )
    summary = {
        s: sum(ch.status == s for ch in checks) for s in ("pass", "explained", "fail", "info")
    }
    report = ValidationReport(
        label=stored.manifest.label,
        cohort=stored.manifest.name,
        sample=stored.manifest.sample,
        people=stored.manifest.people,
        tolerance=tol,
        checks=checks,
        sensitivity=sensitivity,
        summary=summary,
    )
    _write(settings, report)
    return report


def _write(settings: Settings, report: ValidationReport) -> None:
    out = settings.reports_dir / REPORT_DIR
    out.mkdir(parents=True, exist_ok=True)
    suffix = "" if report.cohort == "main" else f"_{report.cohort}"
    (out / f"validation{suffix}.json").write_text(
        json.dumps(report.model_dump(), indent=1) + "\n", "utf-8"
    )
    (out / f"validation{suffix}.md").write_text(render_markdown(report), "utf-8")


def render_markdown(report: ValidationReport) -> str:
    s = report.summary
    lines = [
        "# Cohort validation (T-14.4)",
        "",
        f"> {report.label}. Not real people; never presented as a real study (D-048).",
        "",
        f"Cohort `{report.cohort}` · {report.people:,} people"
        f"{' · SAMPLE (not for results)' if report.sample else ''} · "
        f"tolerance ±{report.tolerance:.0%} relative · "
        f"**{s['pass']} pass, {s['explained']} explained, {s['fail']} fail**",
        "",
        "Generated by `heartguard cohort validate`; targets and their sources are in "
        "`configs/cohort_simulation.yaml` and docs/26.",
        "",
        "| Check | Group | Target | Generated | Difference | Status | Note |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in report.checks:
        diff = "" if c.relative_difference is None else f"{c.relative_difference:+.1%}"
        target = "" if c.target is None else f"{c.target:g}"
        lines.append(
            f"| {c.name} | {c.group} | {target} | {c.generated:g} | {diff} "
            f"| {c.status} | {c.note} |"
        )
    if report.sensitivity:
        lines += [
            "",
            "## Sensitivity runs (D-053)",
            "",
            "| Run | Incidence men /1,000 PY | Incidence women | MI share men | MI share women |",
            "|---|---|---|---|---|",
        ]
        lines += [
            f"| {r.run} | {r.incidence_male} | {r.incidence_female} "
            f"| {r.mi_share_male} | {r.mi_share_female} |"
            for r in report.sensitivity
        ]
    return "\n".join(lines) + "\n"
