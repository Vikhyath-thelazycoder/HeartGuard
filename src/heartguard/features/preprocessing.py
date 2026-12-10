"""The model's preprocessing contract (T-4.2, docs/05 §4).

One scikit-learn ``ColumnTransformer`` built from ``model_features`` in the feature schema and
always fitted inside the model ``Pipeline`` on training rows only (leakage check L5):

* numeric -> median imputation + missing indicator (+ standard scaling for linear models);
* binary and category -> one-hot over a fixed list of levels with an explicit
  ``not_reported`` level; unknown levels raise (input validation blocks them earlier).

The level lists are fixed from the schema, not learned, so the output columns are the same for
every split and every candidate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from heartguard.config.datasets import FeatureSchema

NOT_REPORTED = "not_reported"
CATEGORY_LEVELS = {"sex": ["female", "male"]}
BINARY_LEVELS = ["no", "yes"]


def _as_levels(frame: pd.DataFrame) -> pd.DataFrame:
    """Binary 0/1 -> "no"/"yes", text kept, missing -> "not_reported" (stateless)."""
    out = pd.DataFrame(index=frame.index)
    for column in frame.columns:
        values = frame[column]
        if pd.api.types.is_numeric_dtype(values):
            mapped = values.map({0.0: "no", 1.0: "yes"})
            unknown = values.notna() & mapped.isna()
            if unknown.any():
                raise ValueError(f"{column}: binary values must be 0 or 1")
            values = mapped
        out[column] = values.astype("object").where(values.notna(), NOT_REPORTED)
    return out


def feature_kinds(schema: FeatureSchema) -> tuple[list[str], list[str]]:
    """(numeric features, binary/category features) in schema order."""
    numeric = [f.name for f in schema.model_features if f.kind == "numeric"]
    coded = [f.name for f in schema.model_features if f.kind != "numeric"]
    return numeric, coded


def build_preprocessor(schema: FeatureSchema, *, scale_numeric: bool) -> ColumnTransformer:
    """Unfitted preprocessor for the schema's model features."""
    numeric, coded = feature_kinds(schema)
    numeric_steps: list[tuple[str, object]] = [
        ("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True))
    ]
    if scale_numeric:
        numeric_steps.append(("scale", StandardScaler()))
    levels = [[*CATEGORY_LEVELS.get(name, BINARY_LEVELS), NOT_REPORTED] for name in coded]
    coded_pipeline = Pipeline(
        [
            ("levels", FunctionTransformer(_as_levels, feature_names_out="one-to-one")),
            (
                "onehot",
                OneHotEncoder(
                    categories=levels, handle_unknown="error", sparse_output=False, dtype=np.float64
                ),
            ),
        ]
    )
    return ColumnTransformer(
        [("numeric", Pipeline(numeric_steps), numeric), ("coded", coded_pipeline, coded)],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def model_inputs(frame: pd.DataFrame, schema: FeatureSchema) -> pd.DataFrame:
    """The model-feature columns, in schema order."""
    return frame[[f.name for f in schema.model_features]]
