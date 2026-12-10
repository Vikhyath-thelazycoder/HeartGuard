"""Split assignment and preprocessing contract (T-4.1, T-4.2; AC-ML-01, L5). SYNTHETIC."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from heartguard.config import load_settings
from heartguard.config.datasets import FeatureSchema, load_feature_schema
from heartguard.config.model_config import SPLITS, ModelConfig, load_model_config
from heartguard.data import cleaning, splitting
from heartguard.errors import ProvenanceError, SplitError
from heartguard.features.preprocessing import NOT_REPORTED, build_preprocessor, model_inputs

from .conftest import synthetic_model_frame, write_model_frame

pytestmark = [pytest.mark.data, pytest.mark.leakage]


@pytest.fixture
def ctx(model_root: Path) -> tuple[Any, FeatureSchema, ModelConfig]:
    settings = load_settings(model_root, environ={})
    schema = load_feature_schema(settings)
    write_model_frame(settings, synthetic_model_frame(schema))
    return settings, schema, load_model_config(settings)


def test_split_is_deterministic_disjoint_and_complete(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    frame = cleaning.read_model_frame(settings)
    first = splitting.assign_splits(frame, schema, config)
    shuffled = frame.sample(frac=1, random_state=3)
    second = splitting.assign_splits(shuffled, schema, config).loc[frame.index]
    assert first.equals(second)  # same seed -> same labels, whatever the row order
    assert set(first) == set(SPLITS)
    assert first.notna().all()  # every row exactly one split (a Series cannot hold two)


def test_split_fractions_and_prevalence_per_split(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    manifest = splitting.build_splits(settings, schema, config)
    overall = manifest.overall_prevalence_pct
    for c in (c for c in manifest.counts if c.group == "all"):
        share = c.rows / manifest.rows
        assert share == pytest.approx(config.split.fractions[c.split], abs=0.01)
        assert abs(c.prevalence_pct - overall) <= splitting.PREVALENCE_TOLERANCE_PP
    groups = {c.group for c in manifest.counts}
    assert groups == {"all", "women", "men"}


def test_selection_switches_to_cv_when_a_split_has_few_positives(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    manifest = splitting.build_splits(settings, schema, config)
    assert manifest.smallest_split_positives < config.split.min_positives_per_split
    assert manifest.selection_method == "cv_train_validation"


def test_a_different_seed_gives_a_different_split_id(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    first = splitting.build_splits(settings, schema, config).split_id
    again = splitting.build_splits(settings, schema, config).split_id
    other = config.model_copy(update={"split": config.split.model_copy(update={"seed": 1})})
    assert first == again != splitting.build_splits(settings, schema, other).split_id


def test_heldout_states_are_spread_across_regions_and_stay_in_the_main_split(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    manifest = splitting.build_splits(settings, schema, config)
    frame, _ = splitting.load_split_frame(settings, schema)
    regions = {
        code: region for region, codes in config.heldout_states.regions.items() for code in codes
    }
    present_regions = {regions[int(s)] for s in frame["state"].unique()}
    assert {
        regions[s] for s in manifest.heldout_states
    } == present_regions  # one or more per region
    assert frame["heldout_state"].sum() == manifest.heldout_state_rows > 0
    assert set(frame.loc[frame["heldout_state"], "split"]) == set(SPLITS)  # rows not removed


def test_holding_out_every_state_is_refused(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    frame = synthetic_model_frame(schema)
    frame["state"] = 1.0  # one state: the geography check would have nothing to train on
    write_model_frame(settings, frame)
    with pytest.raises(SplitError, match="at least one state"):
        splitting.build_splits(settings, schema, config)


def test_split_file_must_match_the_current_model_frame(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    splitting.build_splits(settings, schema, config)
    write_model_frame(settings, synthetic_model_frame(schema, seed=99))
    with pytest.raises(ProvenanceError, match="different model frame"):
        splitting.load_split_frame(settings, schema)


# --- preprocessing (L5: learned only from training rows) ----------------------------------


def test_preprocessor_learns_only_from_the_rows_it_is_fitted_on(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, config = ctx
    splitting.build_splits(settings, schema, config)
    frame, _ = splitting.load_split_frame(settings, schema)
    train = frame[frame["split"] == "train"]
    other = frame[frame["split"] != "train"].copy()
    other["bmi"] = 50.0  # if non-train rows leaked into fitting, the median would move
    pre = build_preprocessor(schema, scale_numeric=True)
    pre.fit(model_inputs(train, schema))
    impute = pre.named_transformers_["numeric"].named_steps["impute"]
    numeric = [f.name for f in schema.model_features if f.kind == "numeric"]
    assert impute.statistics_[numeric.index("bmi")] == pytest.approx(train["bmi"].median())
    scale = pre.named_transformers_["numeric"].named_steps["scale"]
    assert scale.mean_[numeric.index("age_years")] == pytest.approx(train["age_years"].mean())


def test_output_columns_are_fixed_and_include_not_reported(
    ctx: tuple[Any, FeatureSchema, ModelConfig],
) -> None:
    settings, schema, _ = ctx
    frame = cleaning.read_model_frame(settings)
    a = build_preprocessor(schema, scale_numeric=False).fit(model_inputs(frame.iloc[:500], schema))
    b = build_preprocessor(schema, scale_numeric=False).fit(model_inputs(frame.iloc[500:], schema))
    names = list(a.get_feature_names_out())
    assert names == list(b.get_feature_names_out())
    assert f"has_diabetes_{NOT_REPORTED}" in names and "sex_female" in names
    assert "missingindicator_bmi" in names


def test_missing_values_and_unknown_levels(ctx: tuple[Any, FeatureSchema, ModelConfig]) -> None:
    settings, schema, _ = ctx
    frame = model_inputs(cleaning.read_model_frame(settings), schema)
    pre = build_preprocessor(schema, scale_numeric=False).fit(frame)
    row = frame.iloc[[0]].copy()
    row[["bmi", "has_diabetes"]] = np.nan
    out = pd.DataFrame(pre.transform(row), columns=pre.get_feature_names_out())
    assert out.loc[0, "missingindicator_bmi"] == 1.0
    assert out.loc[0, f"has_diabetes_{NOT_REPORTED}"] == 1.0
    row["sex"] = "unknown"
    with pytest.raises(ValueError):
        pre.transform(row)
