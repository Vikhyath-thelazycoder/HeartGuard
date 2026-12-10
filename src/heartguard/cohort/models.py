"""Candidate 10-year models (T-15.2). Each predicts the cumulative incidence of a first MI or
stroke at years 1..H with non-CVD death competing, and explains the CVD hazard on its own scale.

* ``dummy``             — Aalen-Johansen incidence of the training split, the same for everyone;
* ``cox``               — cause-specific Cox models for CVD and death (Breslow), combined into a
                          cumulative incidence on a fine time grid;
* ``discrete_logistic`` — multinomial logistic regression on person-years (none / CVD / death);
* ``discrete_xgboost``  — gradient-boosted trees, same person-year formulation.
"""

from __future__ import annotations

from typing import Any, Protocol

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression

from heartguard.cohort.dataset import CVD, DEATH, SurvivalData, all_years, person_period
from heartguard.cohort.metrics import aalen_johansen

GRID_STEPS_PER_YEAR = 20


class CifModel(Protocol):
    name: str

    def fit(self, data: SurvivalData) -> CifModel: ...

    def predict_cif(self, x: pd.DataFrame) -> np.ndarray: ...

    def explain(self, x: pd.DataFrame) -> np.ndarray | None: ...


def _curve_from_hazards(h_cvd: np.ndarray, h_death: np.ndarray) -> np.ndarray:
    """CIF at each step from per-step event probabilities (n x steps)."""
    alive = np.cumprod(1.0 - h_cvd - h_death, axis=1)
    before = np.hstack([np.ones((len(h_cvd), 1)), alive[:, :-1]])
    result: np.ndarray = np.cumsum(before * h_cvd, axis=1)
    return result


class DummyModel:
    name = "dummy"

    def __init__(self, horizon: int, **_: Any) -> None:
        self.horizon = horizon
        self.curve = np.zeros(horizon)

    def fit(self, data: SurvivalData) -> DummyModel:
        self.curve = aalen_johansen(data.time, data.cause, np.arange(1, self.horizon + 1.0))
        return self

    def predict_cif(self, x: pd.DataFrame) -> np.ndarray:
        return np.tile(self.curve, (len(x), 1))

    def explain(self, x: pd.DataFrame) -> np.ndarray | None:
        return None


class _Standardise:
    def fit(self, x: pd.DataFrame) -> _Standardise:
        self.mean, self.sd = x.mean().to_numpy(), x.std().replace(0, 1).to_numpy()
        return self

    def __call__(self, x: pd.DataFrame) -> np.ndarray:
        result: np.ndarray = (x.to_numpy(dtype=float) - self.mean) / self.sd
        return result


class CoxModel:
    """Cause-specific Cox proportional hazards for CVD and for death, Breslow baselines."""

    name = "cox"

    def __init__(self, horizon: int, l2: float = 1e-4, max_iter: int = 200) -> None:
        self.horizon, self.l2, self.max_iter = horizon, l2, max_iter
        self.beta: dict[int, np.ndarray] = {}
        self.base: dict[int, np.ndarray] = {}  # baseline hazard per grid step

    @staticmethod
    def _risk_sets(time: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        order = np.argsort(-time, kind="stable")
        t = time[order]
        last = np.searchsorted(-t, -t, side="right") - 1  # last index sharing the time (ties)
        return order, last

    def _fit_cause(self, z: np.ndarray, time: np.ndarray, event: np.ndarray) -> np.ndarray:
        order, last = self._risk_sets(time)
        zs, es = z[order], event[order]

        def objective(beta: np.ndarray) -> tuple[float, np.ndarray]:
            eta = zs @ beta
            w = np.exp(eta - eta.max())
            s0 = np.cumsum(w)[last]
            s1 = np.cumsum(w[:, None] * zs, axis=0)[last]
            ll = np.sum(es * (eta - eta.max() - np.log(s0)))
            grad = np.sum(es[:, None] * (zs - s1 / s0[:, None]), axis=0)
            return -ll + 0.5 * self.l2 * beta @ beta, -grad + self.l2 * beta

        result = minimize(
            objective,
            np.zeros(z.shape[1]),
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": self.max_iter},
        )
        beta: np.ndarray = result.x
        return beta

    def _baseline(
        self, z: np.ndarray, time: np.ndarray, event: np.ndarray, beta: np.ndarray
    ) -> np.ndarray:
        order, last = self._risk_sets(time)
        w = np.exp(z[order] @ beta)
        s0 = np.cumsum(w)[last]
        steps = self.horizon * GRID_STEPS_PER_YEAR
        bins = np.minimum((time[order] * GRID_STEPS_PER_YEAR).astype(int), steps - 1)
        increments = np.where(event[order], 1.0 / s0, 0.0)
        return np.bincount(bins, weights=increments, minlength=steps)

    def fit(self, data: SurvivalData) -> CoxModel:
        self.scale = _Standardise().fit(data.x)
        z = self.scale(data.x)
        for cause in (CVD, DEATH):
            event = (data.cause == cause).astype(float)
            self.beta[cause] = self._fit_cause(z, data.time, event)
            self.base[cause] = self._baseline(z, data.time, event, self.beta[cause])
        return self

    def predict_cif(self, x: pd.DataFrame) -> np.ndarray:
        z = self.scale(x)
        rate = {c: np.exp(z @ self.beta[c]) for c in (CVD, DEATH)}
        h = {c: -np.expm1(-np.outer(rate[c], self.base[c])) for c in (CVD, DEATH)}
        cif = _curve_from_hazards(h[CVD], h[DEATH])
        return cif[:, GRID_STEPS_PER_YEAR - 1 :: GRID_STEPS_PER_YEAR]

    def explain(self, x: pd.DataFrame) -> np.ndarray | None:
        """Exact contributions to the CVD log-hazard relative to the training mean."""
        result: np.ndarray = self.scale(x) * self.beta[CVD]
        return result


class DiscreteLogisticModel:
    name = "discrete_logistic"

    def __init__(self, horizon: int, C: float = 1.0, max_iter: int = 500) -> None:  # noqa: N803
        self.horizon = horizon
        self.model = LogisticRegression(C=C, max_iter=max_iter)

    def fit(self, data: SurvivalData) -> DiscreteLogisticModel:
        x, y = person_period(data, self.horizon)
        self.scale = _Standardise().fit(x)
        self.model.fit(self.scale(x), y)
        return self

    def _hazards(self, x: pd.DataFrame) -> np.ndarray:
        probs: np.ndarray = self.model.predict_proba(self.scale(all_years(x, self.horizon)))
        return probs.reshape(len(x), self.horizon, 3)

    def predict_cif(self, x: pd.DataFrame) -> np.ndarray:
        h = self._hazards(x)
        return _curve_from_hazards(h[:, :, CVD], h[:, :, DEATH])

    def explain(self, x: pd.DataFrame) -> np.ndarray | None:
        """Exact contributions to the CVD-vs-none log-odds at year 0 (the ``year`` term dropped)."""
        coef = self.model.coef_[CVD] - self.model.coef_[0]
        z = self.scale(x.assign(year=0.0))
        result: np.ndarray = (z * coef)[:, :-1]
        return result


class DiscreteXGBoostModel:
    name = "discrete_xgboost"

    def __init__(self, horizon: int, **params: Any) -> None:
        from xgboost import XGBClassifier

        self.horizon = horizon
        self.model = XGBClassifier(
            objective="multi:softprob", num_class=3, n_jobs=-1, random_state=20261019, **params
        )

    def fit(self, data: SurvivalData) -> DiscreteXGBoostModel:
        x, y = person_period(data, self.horizon)
        self.model.fit(x, y)
        return self

    def predict_cif(self, x: pd.DataFrame) -> np.ndarray:
        probs = self.model.predict_proba(all_years(x, self.horizon)).reshape(
            len(x), self.horizon, 3
        )
        return _curve_from_hazards(probs[:, :, CVD], probs[:, :, DEATH])

    def explain(self, x: pd.DataFrame) -> np.ndarray | None:
        """TreeSHAP contributions to the CVD-vs-none margin at year 0 (``year`` dropped)."""
        from xgboost import DMatrix

        contrib = self.model.get_booster().predict(DMatrix(x.assign(year=0.0)), pred_contribs=True)
        result: np.ndarray = (contrib[:, CVD, :-1] - contrib[:, 0, :-1])[:, :-1]
        return result


MODELS: dict[str, type] = {
    "dummy": DummyModel,
    "cox": CoxModel,
    "discrete_logistic": DiscreteLogisticModel,
    "discrete_xgboost": DiscreteXGBoostModel,
}


def make(name: str, horizon: int, params: dict[str, Any]) -> CifModel:
    model: CifModel = MODELS[name](horizon, **params)
    return model
