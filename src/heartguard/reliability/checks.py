"""Model input mapping and reliability checks (T-7.1, T-7.3; docs/06; D-047).

A — validity: the request contract (``RiskRequest``) plus the BMI range below; invalid input never
    reaches the model.
B — plausibility: warnings that never block and never call a value abnormal.
C — support against the model's reference profile (training aggregates only):
    * a numeric value outside the range the training data were cleaned to, or an age outside the
      survey's ages for that sex -> ``outside_support`` (the probability is withheld);
    * outside the 0.5th-99.5th training percentiles, an answer seen in < 0.1 % of training rows, or
      an answer combination shared by < 20 training rows -> ``sparse_support`` (warning only).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from heartguard.contracts.assessment import Reliability, SupportStatus
from heartguard.errors import DataValidationError
from heartguard.features.preprocessing import _as_levels
from heartguard.services.risk_service import RiskRequest

BMI_VALID = (12.0, 100.0)
SEX_WORDS = {"female": "women", "male": "men"}
RARE_SHARE = 0.001
JOINT_MIN = 20
LABELS = {
    "sex": "Sex",
    "age_years": "Age",
    "systolic_bp_mean": "Systolic blood pressure",
    "diastolic_bp_mean": "Diastolic blood pressure",
    "random_glucose": "Blood sugar",
    "bmi": "BMI",
    "smokes_tobacco": "Smoking",
    "uses_smokeless_tobacco": "Smokeless tobacco",
    "drinks_alcohol": "Alcohol",
    "has_diabetes": "Diabetes",
    "has_hypertension": "Diagnosed high blood pressure",
}


def _yes_no(value: bool | str | None) -> float:
    if value is None or value == "unknown":
        return np.nan
    return 1.0 if value in (True, "yes") else 0.0


def model_row(request: RiskRequest) -> pd.DataFrame:
    """The 11 model features for one validated request (missing = not reported)."""
    bmi = request.bmi
    if bmi is not None and not BMI_VALID[0] <= bmi < BMI_VALID[1]:
        raise DataValidationError("height and weight give a BMI outside 12-100; check the units")
    row: dict[str, Any] = {
        "sex": request.sex,
        "age_years": float(request.age),
        "systolic_bp_mean": float(request.sbp),
        "diastolic_bp_mean": np.nan if request.dbp is None else float(request.dbp),
        "random_glucose": np.nan if request.glucose_mg_dl is None else float(request.glucose_mg_dl),
        "bmi": np.nan if bmi is None else float(bmi),
        "smokes_tobacco": 1.0 if request.smoking == "current" else 0.0,
        "uses_smokeless_tobacco": _yes_no(request.smokeless_tobacco),
        "drinks_alcohol": _yes_no(request.alcohol),
        "has_diabetes": _yes_no(request.diabetes),
        "has_hypertension": _yes_no(request.hypertension),
    }
    return pd.DataFrame([row])


def plausibility(request: RiskRequest) -> tuple[str, ...]:
    notes = []
    bmi = request.bmi
    if bmi is not None and (bmi < 15 or bmi > 60):
        notes.append("This BMI is unusual. Please check the height and weight units.")
    for name, value, low, high in (
        ("height", request.height_cm, 100, 230),
        ("weight", request.weight_kg, 25, 250),
    ):
        if value is not None and (value <= low * 1.05 or value >= high * 0.95):
            notes.append(f"Please confirm the {name} value.")
    return tuple(notes)


def support(
    row: pd.DataFrame,
    profile: dict[str, Any],
    age_by_sex: dict[str, tuple[float, float]] | None = None,
) -> tuple[SupportStatus, tuple[str, ...]]:
    """Compare one model row with the training reference profile.

    ``age_by_sex`` (from ``dataset_sources.yaml``) withholds ages a sex was never interviewed at,
    e.g. women over 49 in NFHS-5, which the pooled age range would let through.
    """
    outside: list[str] = []
    sparse: list[str] = []
    for name, entry in profile["features"].items():
        value = row[name].iloc[0]
        label = LABELS.get(name, name)
        if entry["kind"] == "numeric":
            if pd.isna(value):
                continue
            low, high = entry["support_range"]
            if not low <= value <= high:
                outside.append(
                    f"{label} ({value:g}) is outside the range in the survey data "
                    f"({low:g}–{high:g}), so the model's output would not be meaningful."
                )
                continue
            q = entry["quantiles"]
            if value < q["0.005"] or value > q["0.995"]:
                sparse.append(f"{label} is unusual for the survey data the model learned from.")
        else:
            level = _as_levels(row[[name]]).iloc[0, 0]
            if entry["shares"].get(str(level), 0.0) < RARE_SHARE:
                sparse.append(f"Very few survey respondents gave this answer for {label.lower()}.")
    age, sex = row["age_years"].iloc[0], row["sex"].iloc[0]
    if age_by_sex and sex in age_by_sex and not outside:
        low, high = age_by_sex[sex]
        if not low <= age <= high:
            outside.append(
                f"Age ({age:g}) is outside the ages of {SEX_WORDS[sex]} in the survey data "
                f"({low:g}–{high:g}), so the model's output would not be meaningful."
            )
    joint = profile.get("joint")
    if joint:
        key = "|".join(_as_levels(row[joint["features"]]).iloc[0].astype(str))
        count = int(joint["counts"].get(key, 0))
        if count == 0:
            sparse.append(
                "No survey respondent gave exactly this combination of answers; treat the "
                "model's output with extra caution."
            )
        elif count < JOINT_MIN:
            sparse.append("Few survey respondents gave this combination of answers.")
    if outside:
        return "outside_support", tuple(outside)
    return ("sparse_support" if sparse else "supported"), tuple(sparse)


def reliability(
    request: RiskRequest,
    row: pd.DataFrame,
    profile: dict[str, Any],
    age_by_sex: dict[str, tuple[float, float]] | None = None,
) -> Reliability:
    status, reasons = support(row, profile, age_by_sex)
    return Reliability(support=status, reasons=reasons, plausibility=plausibility(request))
