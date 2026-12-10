"""T-14.1: the cohort generator is reproducible, follows its config and hits its targets."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from heartguard.cohort.generate import Cohort, generate
from heartguard.config import Settings, load_settings
from heartguard.config.cohort_config import CohortConfig, load_cohort_config

pytestmark = pytest.mark.unit
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def settings() -> Settings:
    return load_settings(REPO, environ={})


@pytest.fixture(scope="module")
def config(settings: Settings) -> CohortConfig:
    return load_cohort_config(settings)


@pytest.fixture(scope="module")
def cohort(settings: Settings, config: CohortConfig) -> Cohort:
    return generate(settings, config, n_people=100_000)


def _incidence(outcomes: pd.DataFrame, mask: pd.Series) -> float:
    """First MI/stroke per person-year at ages 35-70."""
    end = outcomes.baseline_age + outcomes.time_years
    years = np.clip(np.minimum(end, 70) - np.maximum(outcomes.baseline_age, 35), 0, None)
    event = outcomes.outcome.isin(["mi", "stroke"]) & (end >= 35) & (end < 70)
    return float(event[mask].sum() / years[mask].sum())


def test_same_seed_gives_identical_data(settings: Settings, config: CohortConfig) -> None:
    a = generate(settings, config, n_people=5_000)
    b = generate(settings, config, n_people=5_000)
    pd.testing.assert_frame_equal(a.outcomes, b.outcomes)
    pd.testing.assert_frame_equal(a.visits, b.visits)


def test_people_follow_the_configured_mix(cohort: Cohort, config: CohortConfig) -> None:
    o = cohort.outcomes
    assert len(o) == 100_000 and o.person_id.is_unique
    assert (o.source == config.cohort.dataset_source.lower()).all()
    for column, shares in (
        ("sex", config.cohort.sex_share.value),
        ("residence", config.cohort.residence_share.value),
    ):
        observed = o[column].value_counts(normalize=True)
        for level, share in shares.items():
            assert observed[level] == pytest.approx(share, abs=0.01)
    low, high = config.cohort.baseline_age.value
    assert o.baseline_age.between(low, high).all()


def test_visits_stop_when_follow_up_ends(cohort: Cohort, config: CohortConfig) -> None:
    v = cohort.visits.merge(cohort.outcomes[["person_id", "time_years"]], on="person_id")
    assert set(v.visit_year.unique()) == set(config.cohort.visit_years.value)
    assert (v.visit_year <= v.time_years).all()
    counts = v.groupby("visit_year").size()
    assert counts.is_monotonic_decreasing
    assert counts[0] == len(cohort.outcomes)


def test_baseline_values_match_published_levels(cohort: Cohort, config: CohortConfig) -> None:
    base = cohort.visits[cohort.visits.visit_year == 0].merge(
        cohort.outcomes[["person_id", "sex"]], on="person_id"
    )
    smoking = base.groupby("sex", observed=True).smoking.apply(lambda s: (s == "current").mean())
    for sex, share in config.baseline.current_smoking.value.items():
        assert smoking[sex] == pytest.approx(share, abs=0.01)
    assert base.diabetes.mean() == pytest.approx(
        config.baseline.diabetes_prevalence_30_74.value, abs=0.01
    )


def test_incidence_and_mi_share_hit_the_targets(cohort: Cohort, config: CohortConfig) -> None:
    o = cohort.outcomes
    targets = config.events.target_incidence_per_1000py.value
    shares = config.events.mi_share_of_first_events.value
    for sex in ("male", "female"):
        mask = o.sex == sex
        assert 1000 * _incidence(o, mask) == pytest.approx(targets[sex], rel=0.10)
        events = o.outcome[mask & o.outcome.isin(["mi", "stroke"])]
        assert (events == "mi").mean() == pytest.approx(shares[sex], abs=0.04)
    rural, urban = (_incidence(o, o.residence == r) for r in ("rural", "urban"))
    assert rural > urban  # PURE South Asia: rural incidence is higher


def test_sensitivity_knobs_change_the_data(settings: Settings, config: CohortConfig) -> None:
    base = generate(settings, config, n_people=20_000)
    more_mi = generate(settings, config, n_people=20_000, mi_share_shift=0.10)

    def share(c: Cohort) -> float:
        events = c.outcomes.outcome[c.outcomes.outcome.isin(["mi", "stroke"])]
        return float((events == "mi").mean())

    assert share(more_mi) > share(base) + 0.05
    weak = generate(settings, config, n_people=20_000, corr_scale=0.5)
    assert not weak.visits.sbp.equals(base.visits.sbp)
