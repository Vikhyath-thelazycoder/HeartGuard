"""Candidate models (docs/05 §5, D-10): each is preprocessing + classifier in one Pipeline.

The preprocessor is always fitted on the same rows as the classifier (L5). XGBoost uses early
stopping on a separate set of rows; its preprocessor is fitted on the training rows only and
then applied to the early-stopping rows.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import CandidateSpec
from heartguard.features.preprocessing import build_preprocessor

EARLY_STOPPING_KEY = "early_stopping_rounds"


def sample_params(spec: CandidateSpec, seed: int) -> list[dict[str, Any]]:
    """Configurations to try: the full grid, or ``n_iter`` random draws from the space."""
    if spec.grid:
        keys = list(spec.grid)
        combos: list[dict[str, Any]] = [{}]
        for key in keys:
            combos = [{**c, key: v} for c in combos for v in spec.grid[key]]
        return combos
    rng = np.random.default_rng(seed)
    draws: list[dict[str, Any]] = []
    for _ in range(spec.n_iter or 1):
        params: dict[str, Any] = {}
        for key, domain in spec.space.items():
            if isinstance(domain, list):
                params[key] = domain[int(rng.integers(len(domain)))]
            elif "uniform" in domain:
                low, high = domain["uniform"]
                params[key] = round(float(rng.uniform(low, high)), 4)
            elif "log_uniform" in domain:
                low, high = domain["log_uniform"]
                params[key] = round(float(math.exp(rng.uniform(math.log(low), math.log(high)))), 5)
            else:
                raise ValueError(f"unknown search domain for {key}: {domain}")
        draws.append(params)
    return draws


def _classifier(name: str, kwargs: dict[str, Any], seed: int) -> Any:
    if name == "logistic_regression":
        return LogisticRegression(random_state=seed, **kwargs)
    if name == "random_forest":
        return RandomForestClassifier(random_state=seed, **kwargs)
    if name == "xgboost":
        return XGBClassifier(random_state=seed, objective="binary:logistic", **kwargs)
    raise ValueError(f"unknown candidate {name}")


def fit_candidate(
    name: str,
    spec: CandidateSpec,
    params: dict[str, Any],
    schema: FeatureSchema,
    x: pd.DataFrame,
    y: pd.Series,
    seed: int,
    early_stop: tuple[pd.DataFrame, pd.Series] | None = None,
) -> tuple[Pipeline, int | None]:
    """Fit one candidate; returns the fitted pipeline and XGBoost's best iteration (if any).

    Without ``early_stop`` rows, XGBoost trains exactly ``params['n_estimators']`` trees.
    """
    preprocessor = build_preprocessor(schema, scale_numeric=spec.scale_numeric)
    kwargs = {**spec.fixed, **params}  # tuned values win over fixed ones
    if name != "xgboost":
        model = _classifier(name, kwargs, seed)
        pipeline = Pipeline([("preprocess", preprocessor), ("model", model)]).fit(x, y)
        return pipeline, None
    x_fit = preprocessor.fit_transform(x)
    if early_stop is None:
        kwargs.pop(EARLY_STOPPING_KEY, None)
        model = _classifier(name, kwargs, seed).fit(x_fit, y)
        best = None
    else:
        model = _classifier(name, kwargs, seed)
        x_es, y_es = early_stop
        model.fit(x_fit, y, eval_set=[(preprocessor.transform(x_es), y_es)], verbose=False)
        best = int(model.best_iteration) + 1
    return Pipeline([("preprocess", preprocessor), ("model", model)]), best


def predict_proba(pipeline: Pipeline, x: pd.DataFrame) -> np.ndarray:
    """Probability of the positive class."""
    return np.asarray(pipeline.predict_proba(x)[:, 1], dtype=float)
