"""SHAP explanations (T-7.4, docs/07 Part 1, D-16, D-047).

* Logistic Regression -> ``LinearExplainer``; Random Forest / XGBoost -> interventional
  ``TreeExplainer``; both against a stored 1,000-row training background.
* SHAP explains the *uncalibrated* score: log-odds for LR and XGBoost, probability for RF.
  Calibration is monotone, so directions hold; magnitudes are not percentage points.
* One-hot and missing-indicator columns are summed back to the question they came from.
* Additivity is checked on every local explanation (base + contributions = raw score).
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
import shap

from heartguard.config.datasets import FeatureSchema
from heartguard.errors import ExplanationError
from heartguard.models.calibration import CalibratedModel

ADDITIVITY_TOLERANCE = 1e-4
MISSING_PREFIX = "missingindicator_"
SCALE = {"logistic_regression": "log-odds", "xgboost": "log-odds", "random_forest": "probability"}


def original_features(names_out: list[str], schema: FeatureSchema) -> list[str]:
    """The model feature (question) each preprocessed column belongs to."""
    features = [f.name for f in schema.model_features]
    groups = []
    for name in names_out:
        if name.startswith(MISSING_PREFIX):
            name = name[len(MISSING_PREFIX) :]
        owner = (
            name
            if name in features
            else next(
                (f for f in sorted(features, key=len, reverse=True) if name.startswith(f + "_")),
                None,
            )
        )
        if owner is None:
            raise ExplanationError(f"preprocessed column {name!r} has no source feature")
        groups.append(owner)
    return groups


def _estimator(model: CalibratedModel) -> Any:
    return model.pipeline.named_steps["model"]


def preprocess(model: CalibratedModel, frame: pd.DataFrame) -> np.ndarray:
    pre = model.pipeline.named_steps["preprocess"]
    return np.asarray(pre.transform(frame[list(model.feature_names_in)]), dtype=float)


def raw_score(model: CalibratedModel, matrix: np.ndarray) -> np.ndarray:
    """The score SHAP decomposes, for the preprocessed rows."""
    estimator = _estimator(model)
    algorithm = model.meta.get("algorithm", "")
    if algorithm == "xgboost":
        return np.asarray(estimator.predict(matrix, output_margin=True), dtype=float)
    if algorithm == "random_forest":
        return np.asarray(estimator.predict_proba(matrix)[:, 1], dtype=float)
    return np.asarray(estimator.decision_function(matrix), dtype=float)


def make_explainer(model: CalibratedModel, background: np.ndarray) -> Any:
    estimator = _estimator(model)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if model.meta.get("algorithm") == "logistic_regression":
            return shap.LinearExplainer(estimator, background)
        return shap.TreeExplainer(
            estimator, data=background, feature_perturbation="interventional", model_output="raw"
        )


def shap_values(explainer: Any, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(base value per row, contributions [rows, columns]) for the positive class."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = explainer(matrix)
    values = np.asarray(result.values, dtype=float)
    base = np.asarray(result.base_values, dtype=float)
    if values.ndim == 3:  # classifiers with one column per class
        values = values[:, :, 1]
        base = base[:, 1] if base.ndim == 2 else base
    return np.broadcast_to(base.reshape(-1), (len(values),)).copy(), values


def aggregate(values: np.ndarray, groups: list[str], order: list[str]) -> np.ndarray:
    """Sum columns that belong to the same question; columns follow ``order``."""
    out = np.zeros((len(values), len(order)))
    index = {name: i for i, name in enumerate(order)}
    for column, owner in enumerate(groups):
        out[:, index[owner]] += values[:, column]
    return out


def global_importance(
    model: CalibratedModel, schema: FeatureSchema, explainer: Any, sample: pd.DataFrame
) -> list[dict[str, Any]]:
    """Mean |SHAP| per question on a sample of rows the model was not fitted on."""
    matrix = preprocess(model, sample)
    _, values = shap_values(explainer, matrix)
    names_out = list(model.pipeline.named_steps["preprocess"].get_feature_names_out())
    order = list(model.feature_names_in)
    per_feature = aggregate(values, original_features(names_out, schema), order)
    means = np.abs(per_feature).mean(axis=0)
    return sorted(
        (
            {"name": name, "mean_abs_shap": round(float(v), 6)}
            for name, v in zip(order, means, strict=True)
        ),
        key=lambda item: -item["mean_abs_shap"],
    )


def local_explanation(
    model: CalibratedModel, schema: FeatureSchema, explainer: Any, row: pd.DataFrame, top: int = 5
) -> dict[str, Any]:
    """Top contributions for one input, checked for additivity."""
    matrix = preprocess(model, row)
    base, values = shap_values(explainer, matrix)
    score = raw_score(model, matrix)
    if abs(float(base[0] + values[0].sum() - score[0])) > ADDITIVITY_TOLERANCE:
        raise ExplanationError("explanation does not add up to the model score")
    names_out = list(model.pipeline.named_steps["preprocess"].get_feature_names_out())
    order = list(model.feature_names_in)
    per_feature = aggregate(values, original_features(names_out, schema), order)[0]
    ranked = sorted(range(len(order)), key=lambda i: -abs(per_feature[i]))
    shown = ranked[:top]
    return {
        "scale": SCALE.get(str(model.meta.get("algorithm")), "model score"),
        "base_value": round(float(base[0]), 6),
        "score": round(float(score[0]), 6),
        "contributions": [
            {
                "feature": order[i],
                "value": round(float(per_feature[i]), 6),
                "direction": "raised" if per_feature[i] > 0 else "lowered",
            }
            for i in shown
        ],
        "rest": round(float(per_feature[ranked[top:]].sum()), 6) if len(ranked) > top else 0.0,
    }
