"""Pandera schemas for the three data stages (T-3.1, docs/04 §7).

All three are generated from ``configs/feature_schema.yaml`` so the codes, ranges and
feature order live in one place:

* ``raw_extract_schema``  — an interim extract: exactly the mapped columns, numeric codes
  inside the documented sets, unique keys, the published row count.
* ``harmonized_schema``   — cleaned, retained rows: canonical domains and ranges, target
  in {0, 1} with no missing values.
* ``model_frame_schema``  — the model inputs only, in schema order and kind.
"""

from __future__ import annotations

import pandas as pd
import pandera.pandas as pa

from heartguard.config.datasets import FeatureSchema
from heartguard.errors import DataValidationError

RESPONDENT_FILES = ("women", "men")
SEXES = ("female", "male")
MISSING_WARN = 0.20
MISSING_FAIL = 0.60


def raw_extract_schema(
    schema: FeatureSchema, source_id: str, expected_rows: int | None = None
) -> pa.DataFrameSchema:
    """Schema for one interim extract (raw DHS codes)."""
    columns: dict[str, pa.Column] = {}
    for raw, name in schema.columns_for(source_id).items():
        if name == schema.key_field:
            columns[name] = pa.Column(str, unique=True, nullable=False, coerce=True)
            continue
        checks: list[pa.Check] = []
        if name == schema.target.name:
            target = schema.target
            allowed = {target.positive, target.negative, *target.exclude_codes}
            checks.append(pa.Check.isin([float(code) for code in allowed]))
        else:
            cleaning = schema.field(name).cleaning
            codes = cleaning.allowed_raw_codes(source_id) if cleaning else None
            if codes is not None:
                checks.append(pa.Check.isin(sorted(codes)))
        columns[name] = pa.Column(float, checks=checks, nullable=True, coerce=True, title=raw)
    columns["respondent_file"] = pa.Column(str, nullable=False)
    frame_checks = []
    if expected_rows is not None:
        frame_checks.append(
            pa.Check(lambda df: len(df) == expected_rows, error=f"expected {expected_rows} rows")
        )
    return pa.DataFrameSchema(columns, strict=True, checks=frame_checks, name=f"raw:{source_id}")


def harmonized_schema(schema: FeatureSchema) -> pa.DataFrameSchema:
    """Schema for cleaned, retained rows (canonical values, any column order)."""
    columns: dict[str, pa.Column] = {
        schema.key_field: pa.Column(str, unique=True, nullable=False),
        "respondent_file": pa.Column(str, pa.Check.isin(RESPONDENT_FILES)),
        "sex": pa.Column(str, pa.Check.isin(SEXES)),
        schema.target.name: pa.Column(
            float, pa.Check.isin([float(schema.target.negative), float(schema.target.positive)])
        ),
    }
    for field in schema.fields:
        cleaning = field.cleaning
        if cleaning is None:
            continue
        checks: list[pa.Check] = []
        if cleaning.kind == "numeric" and cleaning.valid_range is not None:
            low, high = cleaning.valid_range
            checks.append(pa.Check.in_range(low, high))
        elif cleaning.kind == "binary":
            checks.append(pa.Check.isin([0.0, 1.0]))
        elif cleaning.kind == "category":
            checks.append(pa.Check.isin([float(code) for code in cleaning.categories]))
        columns[field.name] = pa.Column(float, checks=checks, nullable=True, required=False)
    return pa.DataFrameSchema(columns, strict=False, name="harmonized")


def model_frame_schema(schema: FeatureSchema) -> pa.DataFrameSchema:
    """Schema for the model inputs: exactly ``model_features``, in order."""
    columns: dict[str, pa.Column] = {}
    for feature in schema.model_features:
        if feature.kind == "category":
            columns[feature.name] = pa.Column(str, pa.Check.isin(SEXES), nullable=False)
        elif feature.kind == "binary":
            columns[feature.name] = pa.Column(float, pa.Check.isin([0.0, 1.0]), nullable=True)
        else:
            columns[feature.name] = pa.Column(float, nullable=True)
    return pa.DataFrameSchema(columns, strict=True, ordered=True, name="model_frame")


def validate(frame: pd.DataFrame, frame_schema: pa.DataFrameSchema) -> pd.DataFrame:
    """Validate lazily and raise one readable error listing every failed check (no values)."""
    try:
        return frame_schema.validate(frame, lazy=True)
    except (pa.errors.SchemaErrors, pa.errors.SchemaError) as exc:
        cases = getattr(exc, "failure_cases", None)
        if cases is not None and len(cases):
            summary = (
                cases.groupby(["column", "check"], dropna=False).size().to_string()
                if {"column", "check"} <= set(cases.columns)
                else str(len(cases))
            )
        else:
            summary = str(exc).splitlines()[0]
        raise DataValidationError(f"{frame_schema.name} validation failed:\n{summary}") from None


def missingness_problems(frame: pd.DataFrame, columns: list[str]) -> tuple[list[str], list[str]]:
    """(warnings, failures) for missing rates above 20 % / 60 % and constant columns."""
    warnings: list[str] = []
    failures: list[str] = []
    for column in columns:
        series = frame[column]
        rate = float(series.isna().mean()) if len(series) else 0.0
        if rate > MISSING_FAIL:
            failures.append(f"{column}: {rate:.1%} missing (> {MISSING_FAIL:.0%})")
        elif rate > MISSING_WARN:
            warnings.append(f"{column}: {rate:.1%} missing (> {MISSING_WARN:.0%})")
        if series.nunique(dropna=True) <= 1:
            failures.append(f"{column}: constant")
    return warnings, failures
