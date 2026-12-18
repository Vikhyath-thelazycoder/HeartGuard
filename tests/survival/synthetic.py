"""SYNTHETIC NHANES-shaped tables for the P19 tests. Made-up people; never survey data."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from heartguard.config import Settings, load_settings
from heartguard.survival.harmonise import COLUMNS

REPO = Path(__file__).resolve().parents[2]


def people(n: int, seed: int, survey: str = "nhanes") -> pd.DataFrame:
    """Harmonised-table rows with heart-disease death driven by age, SBP, smoking, sex."""
    rng = np.random.default_rng(seed)
    age = rng.uniform(30, 79, n)
    male = rng.integers(0, 2, n).astype(float)
    sbp = rng.normal(125, 18, n).clip(80, 220)
    tc = rng.normal(5.2, 1.0, n).clip(2, 10)
    hdl = rng.normal(1.35, 0.35, n).clip(0.4, 3)
    diabetes = (rng.random(n) < 0.1).astype(float)
    smoker = (rng.random(n) < 0.2).astype(float)
    bmi = rng.normal(28, 5, n).clip(15, 60)
    pulse = rng.normal(72, 11, n).clip(40, 140)
    lin = 0.08 * (age - 55) + 0.02 * (sbp - 125) + 0.6 * smoker + 0.4 * male + 0.5 * diabetes
    heart = rng.exponential(1 / (0.004 * np.exp(lin)))
    other = rng.exponential(1 / (0.008 * np.exp(0.07 * (age - 55))))
    follow = rng.uniform(1, 20, n)
    years = np.minimum.reduce([heart, other, follow])
    dead = years < follow
    ucod = np.where(dead & (heart <= other), "001", np.where(dead, "002", ""))
    cycles = [1988] if survey == "nhanes3" else list(range(1999, 2019, 2))
    return pd.DataFrame(
        {
            "seqn": np.arange(1, n + 1),
            "survey": survey,
            "cycle": rng.choice(cycles, n),
            "weight": rng.uniform(1000, 30000, n),
            "psu": rng.integers(1, 3, n).astype(float),
            "stratum": rng.integers(1, 50, n).astype(float),
            "age": np.floor(age),
            "male": male,
            "sbp": sbp,
            "total_chol_mmol": tc,
            "hdl_mmol": hdl,
            "diabetes": diabetes,
            "smoker": smoker,
            "bmi": bmi,
            "pulse": pulse,
            "pregnant": 0.0,
            "prior_cvd": 0.0,
            "eligstat": 1.0,
            "mortstat": dead.astype(float),
            "ucod_leading": ucod,
            "months": np.floor(years * 12),
        }
    )[list(COLUMNS)]


def project(tmp: Path, *, n: int = 4000, india: bool = False) -> Settings:
    """A throwaway project with the real configs (made fast) and synthetic prepared tables."""
    shutil.copytree(REPO / "configs", tmp / "configs")
    path = tmp / "configs" / "survival.yaml"
    config = yaml.safe_load(path.read_text("utf-8"))
    config["candidates"]["discrete_xgboost"]["n_estimators"] = 25
    config["evaluation"]["bootstrap"] = 10
    if india:
        bands = ["30-39", "40-49", "50-59", "60-69", "70-79"]
        config["india"] = {
            "source": "SYNTHETIC test rates",
            "year": 2020,
            "rates_per_100k": {
                "male": dict(zip(bands, [60.0, 200.0, 600.0, 1500.0, 3500.0], strict=True)),
                "female": dict(zip(bands, [20.0, 80.0, 300.0, 900.0, 2500.0], strict=True)),
            },
        }
    else:
        config["india"] = {"source": None, "year": None, "rates_per_100k": {}}
    path.write_text(yaml.safe_dump(config, sort_keys=False), "utf-8")
    out = tmp / "data" / "processed" / "survival"
    out.mkdir(parents=True)
    people(n, 1).to_parquet(out / "nhanes.parquet", index=False)
    people(n // 2, 2, "nhanes3").to_parquet(out / "nhanes3.parquet", index=False)
    return load_settings(tmp, environ={})
