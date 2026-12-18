"""Harmonization (T-3.2): one canonical table from the women's and men's files.

Field-level recodes (e.g. bidi answer codes that differ between the files) are applied
in :mod:`heartguard.data.cleaning` from the schema. This module adds what needs more than
one column: the household-file link for men's anthropometry and the derived features
listed under ``derived:`` in ``configs/feature_schema.yaml``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from heartguard.config.datasets import FeatureSchema, Link

SEX_BY_FILE = {"women": "female", "men": "male"}
SMOKING = ("smokes_cigarettes", "smokes_bidis")
SMOKELESS = ("uses_khaini", "uses_paan_with_tobacco", "uses_gutkha")
DERIVED = (
    "sex",
    "systolic_bp_mean",
    "diastolic_bp_mean",
    "smokes_tobacco",
    "uses_smokeless_tobacco",
)


def mean_bp(frame: pd.DataFrame, kind: str) -> pd.Series:
    """Mean of the 2nd and 3rd readings; if either is missing, the mean of all valid readings."""
    readings = frame[[f"{kind}_bp_1", f"{kind}_bp_2", f"{kind}_bp_3"]]
    last_two = readings.iloc[:, 1:]
    both = last_two.notna().all(axis=1)
    return last_two.mean(axis=1).where(both, readings.mean(axis=1))


def any_yes(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.Series:
    """1 if any column is 1; 0 if every known answer is 0; missing if all are missing."""
    values = frame[list(columns)]
    known = values.notna().any(axis=1)
    yes = (values == 1).any(axis=1)
    return pd.Series(np.where(yes, 1.0, np.where(known, 0.0, np.nan)), index=frame.index)


def add_derived(frame: pd.DataFrame, schema: FeatureSchema) -> pd.DataFrame:
    """Add every derived feature named in the schema."""
    declared = {feature.name for feature in schema.derived}
    missing = declared - set(DERIVED)
    if missing:
        raise NotImplementedError(f"derived features without an implementation: {sorted(missing)}")
    out = frame.copy()
    out["sex"] = out["respondent_file"].map(SEX_BY_FILE)
    out["systolic_bp_mean"] = mean_bp(out, "systolic")
    out["diastolic_bp_mean"] = mean_bp(out, "diastolic")
    out["smokes_tobacco"] = any_yes(out, SMOKING)
    out["uses_smokeless_tobacco"] = any_yes(out, SMOKELESS)
    return out


def link_fields(target: pd.DataFrame, linked: pd.DataFrame, link: Link) -> tuple[pd.DataFrame, int]:
    """Fill ``link.fields`` into ``target`` from ``linked`` rows with the same ``match_on`` keys.

    Returns the updated frame and the number of target rows that found a match. Keys must
    be unique in the linked file (one roster line per person).
    """
    keys = list(link.match_on)
    right = linked[keys + list(link.fields)]
    if right.duplicated(keys).any():
        raise ValueError(f"{link.source}: link keys are not unique")
    merged = target.drop(columns=[f for f in link.fields if f in target.columns]).merge(
        right, on=keys, how="left", validate="many_to_one", indicator=True
    )
    matched = int((merged.pop("_merge") == "both").sum())
    merged.index = target.index
    return merged, matched
