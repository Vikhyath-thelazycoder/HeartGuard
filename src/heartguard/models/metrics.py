"""Probability and ranking metrics (docs/05 §7). Log loss is the selection criterion (D-11)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from heartguard.contracts.ml import Metrics

EPS = 1e-6
ECE_BINS = 10


def clip(p: np.ndarray) -> np.ndarray:
    clipped: np.ndarray = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return clipped


def expected_calibration_error(y: np.ndarray, p: np.ndarray, bins: int = ECE_BINS) -> float:
    """Σ (n_bin / N) × |mean predicted − observed rate| over quantile bins."""
    order = np.argsort(p, kind="stable")
    total = 0.0
    for chunk in np.array_split(order, bins):
        if len(chunk):
            total += len(chunk) / len(p) * abs(float(p[chunk].mean()) - float(y[chunk].mean()))
    return total


def calibration_line(y: np.ndarray, p: np.ndarray) -> tuple[float | None, float | None]:
    """Intercept and slope of a logistic fit of the outcome on logit(p) (ideal: 0 and 1)."""
    if len(np.unique(y)) < 2:
        return None, None
    logit = np.log(clip(p) / (1 - clip(p))).reshape(-1, 1)
    fit = LogisticRegression(C=np.inf, max_iter=1000).fit(logit, y)  # unpenalised
    return float(fit.intercept_[0]), float(fit.coef_[0, 0])


def compute_metrics(y: np.ndarray | pd.Series, p: np.ndarray | pd.Series) -> Metrics:
    y = np.asarray(y, dtype=float)
    p = clip(np.asarray(p, dtype=float))
    prevalence = float(y.mean())
    both = len(np.unique(y)) == 2
    brier = float(brier_score_loss(y, p))
    reference = prevalence * (1 - prevalence)
    intercept, slope = calibration_line(y, p)
    return Metrics(
        log_loss=round(float(log_loss(y, p, labels=[0, 1])), 6),
        brier=round(brier, 6),
        brier_skill=round(1 - brier / reference, 6) if reference > 0 else 0.0,
        roc_auc=round(float(roc_auc_score(y, p)), 6) if both else None,
        pr_auc=round(float(average_precision_score(y, p)), 6) if both else None,
        ece=round(expected_calibration_error(y, p), 6),
        calibration_intercept=None if intercept is None else round(intercept, 4),
        calibration_slope=None if slope is None else round(slope, 4),
        prevalence=round(prevalence, 6),
        rows=len(y),
        positives=int(y.sum()),
    )


def accuracy(y: np.ndarray | pd.Series, p: np.ndarray | pd.Series, threshold: float = 0.5) -> float:
    return float(
        (np.asarray(p) >= threshold).astype(float).__eq__(np.asarray(y, dtype=float)).mean()
    )
