"""Write tests/fixtures/survival/export_vectors.json: a SYNTHETIC exported model (made-up
numbers, not trained on anything) and the risks Python computes for a few inputs. The Kotlin
SurvivalModelTest and the Python tests both replay it, so the phone and the API agree."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from heartguard.survival.model import export_risk

OUT = Path("tests/fixtures/survival/export_vectors.json")


def synthetic_model() -> dict[str, Any]:
    rng = np.random.default_rng(19)
    steps, grid = 20, 20
    t = np.arange(steps * grid)
    bands = ["30-39", "40-49", "50-59", "60-69", "70-79"]
    return {
        "format": 1,
        "label": "SYNTHETIC test model (not trained on any data)",
        "caveat": "SYNTHETIC",
        "version": "synthetic-fixture",
        "outcome": "heart",
        "selected": "cox",
        "exported_model": "cox",
        "features": ["age", "male", "sbp", "bmi", "diabetes", "smoker", "pulse"],
        "mean": [52.0, 0.48, 124.0, 28.5, 0.1, 0.2, 72.0],
        "sd": [13.0, 0.5, 18.0, 6.0, 0.3, 0.4, 11.0],
        "beta_event": [1.1, 0.35, 0.3, 0.05, 0.25, 0.3, 0.12],
        "beta_other": [1.0, 0.2, 0.05, -0.05, 0.2, 0.35, 0.1],
        "base_event": (0.00008 * (1 + t / 400) * rng.uniform(0.8, 1.2, t.size)).round(10).tolist(),
        "base_other": (0.0004 * (1 + t / 300) * rng.uniform(0.8, 1.2, t.size)).round(10).tolist(),
        "grid_per_step": grid,
        "steps_per_year": 2,
        "horizons_years": [1, 1.5, 2, 3, 5, 7, 10],
        "recalibration": [0.1, 0.95],
        "india": {
            "source": "SYNTHETIC",
            "year": 2020,
            "ratios": {
                "male": dict(zip(bands, [0.9, 1.4, 1.8, 1.6, 1.3], strict=True)),
                "female": dict(zip(bands, [0.7, 1.2, 1.5, 1.4, 1.1], strict=True)),
            },
        },
    }


def main() -> None:
    model = synthetic_model()
    inputs: list[dict[str, float]] = [
        {"age": 35, "male": 0, "sbp": 112, "bmi": 23, "diabetes": 0, "smoker": 0, "pulse": 66},
        {"age": 52, "male": 1, "sbp": 138, "bmi": 27.3, "diabetes": 0, "smoker": 1, "pulse": 79},
        {"age": 68, "male": 1, "sbp": 165, "bmi": 31, "diabetes": 1, "smoker": 1, "pulse": 88},
        {"age": 79, "male": 0, "sbp": 150, "bmi": 26, "diabetes": 1, "smoker": 0, "pulse": 74},
    ]
    cases = []
    for values in inputs:
        risk = export_risk(model, {k: float(v) for k, v in values.items()})
        horizons = model["horizons_years"]
        cases.append(
            {
                "input": values,
                "us": [risk["us"][h] for h in horizons],
                "india": [risk["india"][h] for h in horizons],
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"model": model, "cases": cases}, indent=1) + "\n", "utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
