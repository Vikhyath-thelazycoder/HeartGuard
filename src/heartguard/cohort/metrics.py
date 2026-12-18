"""Competing-risk performance measures for the cohort models (T-15.2–T-15.5; docs/26 §6).

Notation: ``time`` in years, ``cause`` 1 = CVD (the event of interest), 2 = competing non-CVD
death, 0 = censored (dropout or end of follow-up). Censoring is handled by inverse probability of
censoring weights (IPCW) from a Kaplan-Meier fit of the censoring distribution; observed risk is
the Aalen-Johansen cumulative incidence.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.special import expit, logit

CVD, DEATH = 1, 2


def _steps(time: np.ndarray, event: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Unique times, events and numbers at risk (risk set = time >= t)."""
    order = np.argsort(time, kind="stable")
    t, e = time[order], event[order]
    uniq, first = np.unique(t, return_index=True)
    at_risk = len(t) - first
    events = np.add.reduceat(e.astype(float), first)
    return uniq, events, at_risk


def censoring_survival(
    time: np.ndarray, cause: np.ndarray, horizon: float
) -> Callable[[np.ndarray], np.ndarray]:
    """G(t-) = P(not censored before t); censoring = cause 0 strictly before the horizon."""
    censored = (cause == 0) & (time < horizon)
    uniq, events, at_risk = _steps(time, censored)
    surv = np.cumprod(1.0 - events / at_risk)

    def g(t: np.ndarray) -> np.ndarray:
        idx = np.searchsorted(uniq, np.asarray(t, dtype=float), side="left") - 1  # left limit
        values = np.where(idx >= 0, surv[np.clip(idx, 0, None)], 1.0)
        return np.maximum(values, 1e-12)

    return g


def aalen_johansen(time: np.ndarray, cause: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Cumulative incidence of CVD at each time in ``at`` with death competing."""
    uniq, any_event, at_risk = _steps(time, cause > 0)
    _, cvd_events, _ = _steps(time, cause == CVD)
    surv_before = np.r_[1.0, np.cumprod(1.0 - any_event / at_risk)[:-1]]
    cif = np.cumsum(surv_before * cvd_events / at_risk)
    idx = np.searchsorted(uniq, np.asarray(at, dtype=float), side="right") - 1
    return np.where(idx >= 0, cif[np.clip(idx, 0, None)], 0.0)


def _event_free_after(time: np.ndarray, cause: np.ndarray, t: float) -> np.ndarray:
    """Known to be event-free at ``t``. Follow-up ends at the horizon, so people still
    event-free there have ``time == t`` with cause 0 and must count as event-free."""
    result: np.ndarray = (time > t) | ((time == t) & (cause == 0))
    return result


def ipcw_weights(
    time: np.ndarray, cause: np.ndarray, t: float, g: Callable[[np.ndarray], np.ndarray]
) -> np.ndarray:
    known_by_t = (time <= t) & (cause > 0)
    beyond = _event_free_after(time, cause, t)
    return np.where(
        known_by_t, 1.0 / g(time), np.where(beyond, 1.0 / g(np.full_like(time, t)), 0.0)
    )


def brier(
    p: np.ndarray,
    time: np.ndarray,
    cause: np.ndarray,
    t: float,
    g: Callable[[np.ndarray], np.ndarray],
) -> float:
    y = ((time <= t) & (cause == CVD)).astype(float)
    w = ipcw_weights(time, cause, t, g)
    return float(np.sum(w * (y - p) ** 2) / len(p))


def integrated_brier(
    cif: np.ndarray, time: np.ndarray, cause: np.ndarray, g: Callable[[np.ndarray], np.ndarray]
) -> float:
    """Mean IPCW Brier score over years 1..H (``cif`` has one column per year)."""
    return float(np.mean([brier(cif[:, k], time, cause, k + 1.0, g) for k in range(cif.shape[1])]))


def _weighted_auc(score: np.ndarray, case_w: np.ndarray, control_w: np.ndarray) -> float:
    """P(score_case > score_control) with weights; ties count one half."""
    order = np.argsort(score, kind="stable")
    s, cw, kw = score[order], case_w[order], control_w[order]
    uniq, first = np.unique(s, return_index=True)
    case_t = np.add.reduceat(cw, first)
    ctrl_t = np.add.reduceat(kw, first)
    below = np.cumsum(ctrl_t) - ctrl_t
    concordant = np.sum(case_t * (below + 0.5 * ctrl_t))
    total = case_t.sum() * ctrl_t.sum()
    return float(concordant / total) if total > 0 else float("nan")


def auc_at(
    p: np.ndarray,
    time: np.ndarray,
    cause: np.ndarray,
    t: float,
    g: Callable[[np.ndarray], np.ndarray],
) -> float:
    """Cumulative/dynamic AUC at ``t``; controls include people who died of other causes."""
    case = (time <= t) & (cause == CVD)
    control = _event_free_after(time, cause, t) | ((time <= t) & (cause == DEATH))
    w = ipcw_weights(time, cause, t, g)
    return _weighted_auc(p, np.where(case, w, 0.0), np.where(control, w, 0.0))


def c_index_bruteforce(
    p: np.ndarray, time: np.ndarray, cause: np.ndarray, horizon: float, chunk: int = 200
) -> float:
    """Reference implementation of :func:`c_index` (pairwise; used by the tests)."""
    cases = np.flatnonzero((cause == CVD) & (time <= horizon))
    competing = cause == DEATH
    concordant = comparable = 0.0
    for start in range(0, len(cases), chunk):
        idx = cases[start : start + chunk]
        eligible = (time[None, :] > time[idx, None]) | competing[None, :]
        higher = p[idx, None] > p[None, :]
        tie = p[idx, None] == p[None, :]
        concordant += float(np.sum(eligible & higher) + 0.5 * np.sum(eligible & tie))
        comparable += float(np.sum(eligible))
    return concordant / comparable if comparable else float("nan")


def _count_below(sorted_values: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Values strictly below each query plus half the ties."""
    lo = np.searchsorted(sorted_values, query, side="left")
    hi = np.searchsorted(sorted_values, query, side="right")
    result: np.ndarray = lo + 0.5 * (hi - lo)
    return result


def c_index(
    p: np.ndarray, time: np.ndarray, cause: np.ndarray, horizon: float, block: int = 512
) -> float:
    """Wolbers' competing-risk C, truncated at the horizon (unweighted).

    A CVD case at t_i is compared with everyone still event-free after t_i and with everyone who
    died of another cause; concordant when the case has the higher predicted risk (ties = 1/2).
    Exact, in O(n log n): people without a competing death are sorted by time and cut into
    blocks whose risks are pre-sorted, so each case counts whole later blocks by binary search
    and scans only the block it falls in.
    """
    cases = np.flatnonzero((cause == CVD) & (time <= horizon))
    if len(cases) == 0:
        return float("nan")
    pc, tc = p[cases], time[cases]
    competing = cause == DEATH
    concordant = _count_below(np.sort(p[competing]), pc)
    comparable = np.full(len(cases), float(competing.sum()))

    order = np.argsort(time[~competing], kind="stable")
    tb, pb = time[~competing][order], p[~competing][order]
    n = len(tb)
    pos = np.searchsorted(tb, tc, side="right")  # first index with time > t_i
    starts = np.arange(0, n, block)
    first_full = -(-pos // block)  # ceil: first block entirely after pos
    below = np.zeros((len(starts) + 1, len(cases)))
    for k, s0 in enumerate(starts):
        below[k] = _count_below(np.sort(pb[s0 : s0 + block]), pc)
    suffix = np.cumsum(below[::-1], axis=0)[::-1]  # suffix[k] = sum of blocks k..end
    concordant += suffix[np.minimum(first_full, len(starts)), np.arange(len(cases))]
    comparable += n - np.minimum(first_full * block, n)
    partial = pos // block
    for k in np.unique(partial[pos < first_full * block]):
        sel = np.flatnonzero((partial == k) & (pos < first_full * block))
        lo, hi = k * block, min((k + 1) * block, n)
        idx = np.arange(lo, hi)
        eligible = idx[None, :] >= pos[sel, None]
        values = pb[lo:hi][None, :]
        concordant[sel] += np.sum(eligible & (values < pc[sel, None]), axis=1) + 0.5 * np.sum(
            eligible & (values == pc[sel, None]), axis=1
        )
        comparable[sel] += eligible.sum(axis=1)
    total = comparable.sum()
    return float(concordant.sum() / total) if total else float("nan")


def calibration(
    p: np.ndarray,
    time: np.ndarray,
    cause: np.ndarray,
    t: float,
    g: Callable[[np.ndarray], np.ndarray],
    bins: int,
) -> dict[str, object]:
    """O/E, IPCW logistic calibration intercept/slope, and observed vs predicted by risk group."""
    observed = float(aalen_johansen(time, cause, np.array([t]))[0])
    a, b = recalibration_fit(p, time, cause, t, g)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    group = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    table = [
        {
            "group": int(k + 1),
            "people": int((group == k).sum()),
            "predicted": round(float(p[group == k].mean()), 5),
            "observed": round(
                float(aalen_johansen(time[group == k], cause[group == k], np.array([t]))[0]), 5
            ),
        }
        for k in range(bins)
        if (group == k).any()
    ]
    return {
        "observed": round(observed, 5),
        "predicted": round(float(p.mean()), 5),
        "o_e": round(observed / float(p.mean()), 4),
        "intercept": round(a, 4),
        "slope": None if np.isnan(b) else round(b, 4),
        "by_group": table,
    }


def recalibration_fit(
    p: np.ndarray,
    time: np.ndarray,
    cause: np.ndarray,
    t: float,
    g: Callable[[np.ndarray], np.ndarray],
) -> tuple[float, float]:
    """IPCW-weighted logistic fit of the outcome at ``t`` on logit(p): returns (a, b)."""
    y = ((time <= t) & (cause == CVD)).astype(float)
    w = ipcw_weights(time, cause, t, g)
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    keep = w > 0
    if np.ptp(z[keep]) < 1e-9:  # everyone has the same prediction: no slope can be estimated
        rate = float(np.sum(w * y) / np.sum(w))
        return float(logit(rate) - z[keep][0]), float("nan")
    x = np.column_stack([np.ones(keep.sum()), z[keep]])
    beta = np.zeros(2)
    for _ in range(50):
        mu = expit(x @ beta)
        grad = x.T @ (w[keep] * (y[keep] - mu))
        hess = (x.T * (w[keep] * mu * (1 - mu))) @ x
        step = np.linalg.solve(hess, grad)
        beta += step
        if np.abs(step).max() < 1e-10:
            break
    return float(beta[0]), float(beta[1])


def recalibrate(cif: np.ndarray, a: float, b: float) -> np.ndarray:
    """Apply logit(p') = a + b logit(p) to every year of a cumulative-incidence curve."""
    out = expit(a + b * logit(np.clip(cif, 1e-9, 1 - 1e-9)))
    result: np.ndarray = np.maximum.accumulate(out, axis=1)  # keep the curve non-decreasing
    return result
