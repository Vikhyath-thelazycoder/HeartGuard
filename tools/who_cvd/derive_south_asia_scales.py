"""Derive the WHO South Asia rescaling factors from the published risk charts.

The 2019 WHO paper publishes model coefficients and the recalibration method
(appendix 1, Figure 1.3) but not the numeric rescaling factors per region. This
script fits ``scale1``/``scale2`` for MI and stroke, per sex and model, so that the
engine reproduces every printed South Asia chart cell (appendix 2) when rounded to
a whole percent, then reports any mismatch.

Usage (from the repository root):
    python tools/who_cvd/derive_south_asia_scales.py

Requires scipy (installed with scikit-learn). Prints YAML to paste under
``recalibration.south_asia`` in configs/who_cvd_coefficients.yaml.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, minimize

from heartguard.config import load_settings
from heartguard.risk.who_cvd import OUTCOMES, WhoCvdConfig, WhoCvdEngine, load_who_cvd_config

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "configs" / "who_cvd_south_asia_charts.json"
HALF_PERCENT = 0.499


def chart_values(config: WhoCvdConfig, model: str, cell: dict[str, object]) -> dict[str, float]:
    """Representative input values for one chart cell."""
    rep = config.chart_representative_values
    age_band = str(cell["age_band"])
    values = {
        "age": int(age_band[:2]) + rep.age_offset_from_band_start,
        "sbp": rep.sbp[str(cell["sbp_band"])],
        "smoking": float(bool(cell["smoker"])),
    }
    if model == "laboratory":
        values["cholesterol"] = rep.total_cholesterol_mmol[str(cell["chol_band"])]
        values["diabetes"] = float(bool(cell["diabetes"]))
    else:
        values["bmi"] = rep.bmi[str(cell["bmi_band"])]
    return values


def fit(engine: WhoCvdEngine, model: str, sex: str, cells: list[dict[str, object]]) -> np.ndarray:
    """Fit [scale1_mi, scale2_mi, scale1_stroke, scale2_stroke] for one model and sex."""
    config = engine.config
    target = np.array([float(c["risk_percent"]) for c in cells])  # type: ignore[arg-type]
    cloglog = {
        outcome: np.array(
            [
                math.log(-math.log(config.baseline_survival_10y[outcome][sex]))  # type: ignore[index]
                + engine.linear_predictor(model, outcome, sex, chart_values(config, model, c))  # type: ignore[arg-type]
                for c in cells
            ]
        )
        for outcome in OUTCOMES
    }

    def predict(p: np.ndarray) -> np.ndarray:
        p_mi = 1 - np.exp(-np.exp(p[0] + p[1] * cloglog["mi"]))
        p_stroke = 1 - np.exp(-np.exp(p[2] + p[3] * cloglog["stroke"]))
        return np.asarray(100 * (1 - (1 - p_mi) * (1 - p_stroke)), dtype=float)

    start = least_squares(lambda p: predict(p) - target, [0.0, 1.0, 0.0, 1.0]).x

    def excess(p: np.ndarray) -> float:
        err = np.abs(predict(p) - target)
        return float(np.sum(np.maximum(0, err - HALF_PERCENT) ** 2)) * 1e4 + 1e-6 * float(
            np.sum(err**2)
        )

    best = start
    for _ in range(3):
        best = minimize(
            excess,
            best,
            method="Nelder-Mead",
            options={"xatol": 1e-9, "fatol": 1e-14, "maxiter": 40000, "maxfev": 40000},
        ).x
    mismatches = int(np.sum(np.round(predict(best)) != target))
    print(f"# {model} {sex}: {len(cells)} cells, {mismatches} mismatches after rounding")
    return np.asarray(best)


def main() -> None:
    config = load_who_cvd_config(load_settings(ROOT, environ={}))
    engine = WhoCvdEngine(config, "south_asia")
    charts = json.loads(CHARTS.read_text(encoding="utf-8"))
    print("south_asia:")
    for model in ("laboratory", "non_laboratory"):
        fitted = {
            sex: fit(engine, model, sex, [c for c in charts[model] if c["sex"] == sex])
            for sex in ("male", "female")
        }
        print(f"  {model}:")
        for index, outcome in enumerate(OUTCOMES):
            print(f"    {outcome}:")
            for sex, p in fitted.items():
                s1, s2 = p[2 * index], p[2 * index + 1]
                print(f"      {sex}: {{scale1: {s1:.8f}, scale2: {s2:.8f}}}")


if __name__ == "__main__":
    main()
