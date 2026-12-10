"""Calibration and experimental thresholds (T-6.1, T-6.2; docs/05 §10-11; D-12, D-13, D-046).

* The frozen configuration is refitted on the development rows (train + validation).
* Calibrators (none / sigmoid / isotonic) are compared by k-fold log loss *inside the
  calibration split* and the winner is refitted on the whole calibration split. Validation and
  test rows never fit or choose a calibrator (AC-ML-04).
* Before/after curves and the thresholds use the development out-of-fold predictions saved by
  the training run, passed through the chosen calibrator.
* Thresholds are experimental (D-13): reported, never used to label a user.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline

from heartguard.contracts.ml import CalibrationCurve, CalibratorScore, ThresholdRow
from heartguard.models import candidates, metrics

Method = Literal["none", "sigmoid", "isotonic"]
METHODS: tuple[Method, ...] = ("none", "sigmoid", "isotonic")  # simplest first
TIE_BREAK = 0.005
SENSITIVITY_TARGET = 0.80


def _logit(p: np.ndarray) -> np.ndarray:
    p = metrics.clip(p)
    logit: np.ndarray = np.log(p / (1 - p)).reshape(-1, 1)
    return logit


@dataclass
class Calibrator:
    """Maps raw model probabilities to calibrated ones."""

    method: Method
    model: Any = None

    def fit(self, p: np.ndarray, y: np.ndarray) -> Calibrator:
        if self.method == "sigmoid":
            self.model = LogisticRegression(C=np.inf, max_iter=1000).fit(_logit(p), y)
        elif self.method == "isotonic":
            self.model = IsotonicRegression(
                y_min=metrics.EPS, y_max=1 - metrics.EPS, out_of_bounds="clip"
            ).fit(p, y)
        return self

    def transform(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, dtype=float)
        if self.method == "sigmoid":
            return np.asarray(self.model.predict_proba(_logit(p))[:, 1], dtype=float)
        if self.method == "isotonic":
            return np.asarray(self.model.predict(p), dtype=float)
        return p


@dataclass
class CalibratedModel:
    """The registered model: preprocessing + classifier + calibrator, one ``predict_proba``."""

    pipeline: Pipeline
    calibrator: Calibrator
    feature_names_in: tuple[str, ...]
    meta: dict[str, Any] = field(default_factory=dict)

    def raw_proba(self, frame: pd.DataFrame) -> np.ndarray:
        return candidates.predict_proba(self.pipeline, frame[list(self.feature_names_in)])

    def predict_proba(self, frame: pd.DataFrame) -> np.ndarray:
        return metrics.clip(self.calibrator.transform(self.raw_proba(frame)))


def choose_calibrator(
    p: np.ndarray, y: np.ndarray, folds: int, seed: int
) -> tuple[Method, tuple[CalibratorScore, ...]]:
    """Score each method by k-fold log loss within the calibration rows; simplest within 0.5 %."""
    scores = []
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    for method in METHODS:
        out = np.empty(len(y))
        for tr, va in splitter.split(p.reshape(-1, 1), y):
            out[va] = Calibrator(method).fit(p[tr], y[tr]).transform(p[va])
        m = metrics.compute_metrics(y, out)
        scores.append(CalibratorScore(method=method, cv_log_loss=m.log_loss, cv_ece=m.ece))
    best = min(s.cv_log_loss for s in scores)
    chosen = next(s.method for s in scores if s.cv_log_loss <= best * (1 + TIE_BREAK))
    return chosen, tuple(scores)


def reliability_curve(
    y: np.ndarray, p: np.ndarray, label: str, bins: int = metrics.ECE_BINS
) -> CalibrationCurve:
    order = np.argsort(p, kind="stable")
    points, counts = [], []
    for chunk in np.array_split(order, bins):
        if len(chunk):
            points.append((round(float(p[chunk].mean()), 6), round(float(y[chunk].mean()), 6)))
            counts.append(len(chunk))
    return CalibrationCurve(label=label, points=tuple(points), counts=tuple(counts))


def confusion(y: np.ndarray, p: np.ndarray, threshold: float) -> dict[str, Any]:
    pred = p >= threshold
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    tn = int((~pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    sens = tp / (tp + fn) if tp + fn else 0.0
    spec = tn / (tn + fp) if tn + fp else 0.0
    prec = tp / (tp + fp) if tp + fp else None
    f1 = 2 * prec * sens / (prec + sens) if prec and sens else None
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "sensitivity": round(sens, 6),
        "specificity": round(spec, 6),
        "precision": None if prec is None else round(prec, 6),
        "f1": None if f1 is None else round(f1, 6),
    }


def thresholds(y: np.ndarray, p: np.ndarray) -> tuple[ThresholdRow, ...]:
    """T_youden (max sensitivity + specificity - 1), T_sens80 (the strictest cut-off that still
    finds at least 80 % of cases) and 0.5 for comparison — all from development predictions."""
    y = np.asarray(y, dtype=float)
    fpr, tpr, cuts = roc_curve(y, p)  # one pass over the sorted predictions
    finite = np.isfinite(cuts)
    youden = float(cuts[finite][np.argmax((tpr - fpr)[finite])])
    reaching = finite & (tpr >= SENSITIVITY_TARGET)
    sens80 = float(cuts[reaching].max()) if reaching.any() else float(np.min(p))
    rows = []
    for name, t in (("T_youden", youden), ("T_sens80", sens80), ("0.5", 0.5)):
        rows.append(ThresholdRow(name=name, threshold=round(t, 6), **confusion(y, p, t)))  # type: ignore[arg-type]
    return tuple(rows)
