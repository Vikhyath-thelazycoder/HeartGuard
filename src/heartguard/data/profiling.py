"""Column profiles and target distributions for the data-quality report (T-3.4).

Summaries only: counts, missing rates, mean/SD and the 1st/50th/99th percentiles (no
minimum or maximum, so no single respondent's value is published).
"""

from __future__ import annotations

import pandas as pd

from heartguard.config.datasets import FeatureSchema, Kind
from heartguard.contracts.data_quality import ColumnProfile, TargetDistribution

WEIGHT_SCALE = 1_000_000  # DHS sample weights carry 6 implied decimals
GROUPS = {"all": None, "women": "women", "men": "men"}


def _round(value: float | None, digits: int = 3) -> float | None:
    return None if value is None or pd.isna(value) else round(float(value), digits)


def profile_column(
    series: pd.Series, name: str, kind: Kind, labels: dict[int, str] | None = None
) -> ColumnProfile:
    rows = len(series)
    missing = int(series.isna().sum())
    known = series.dropna()
    numeric = kind == "numeric"
    categories = None
    if kind == "category":
        categories = {
            (labels or {}).get(int(k), str(k)) if isinstance(k, float) else str(k): int(v)
            for k, v in known.value_counts().sort_index().items()
        }
    return ColumnProfile(
        column=name,
        kind=kind,
        rows=rows,
        missing=missing,
        missing_pct=round(100 * missing / rows, 2) if rows else 0.0,
        mean=_round(known.mean()) if numeric else None,
        std=_round(known.std()) if numeric else None,
        p1=_round(known.quantile(0.01)) if numeric else None,
        median=_round(known.median()) if numeric else None,
        p99=_round(known.quantile(0.99)) if numeric else None,
        share_yes=_round(known.mean(), 4) if kind == "binary" and len(known) else None,
        categories=categories,
    )


def profiles(frame: pd.DataFrame, schema: FeatureSchema) -> dict[str, tuple[ColumnProfile, ...]]:
    """Profiles of every cleaned field and model feature, for all rows, women and men."""
    columns: list[tuple[str, Kind, dict[int, str] | None]] = []
    for field in schema.fields:
        if field.cleaning is not None and field.name in frame:
            columns.append((field.name, field.cleaning.kind, field.cleaning.categories or None))
    for feature in schema.model_features:
        if feature.name not in {c[0] for c in columns}:
            columns.append((feature.name, feature.kind, None))
    out: dict[str, tuple[ColumnProfile, ...]] = {}
    for group, value in GROUPS.items():
        part = frame if value is None else frame[frame["respondent_file"] == value]
        out[group] = tuple(
            profile_column(part[name], name, kind, labels) for name, kind, labels in columns
        )
    return out


def target_distribution(
    frame: pd.DataFrame, schema: FeatureSchema
) -> tuple[TargetDistribution, ...]:
    """Unweighted and survey-weighted share of 'yes', for all, women and men."""
    out = []
    for group, value in GROUPS.items():
        part = frame if value is None else frame[frame["respondent_file"] == value]
        y = part[schema.target.name] == schema.target.positive
        w = part["sample_weight"] / WEIGHT_SCALE
        positive = int(y.sum())
        out.append(
            TargetDistribution(
                group=group,
                positive=positive,
                negative=len(part) - positive,
                positive_pct=round(100 * positive / len(part), 3) if len(part) else 0.0,
                weighted_positive_pct=round(100 * float((w * y).sum() / w.sum()), 3)
                if len(part)
                else 0.0,
            )
        )
    return tuple(out)
