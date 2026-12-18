"""Cleaning (T-3.2, docs/04 §8): interim extracts -> one validated model frame.

Value rules come from ``configs/feature_schema.yaml``:

* documented non-answer codes (refused, technical problem, "don't know", ...) -> missing,
  counted per field and reason;
* DHS implied decimals scaled (weight, height, BMI);
* physiologically impossible values -> missing ("implausible"); no statistical outlier removal;
* a BP reading pair with diastolic >= systolic -> both missing ("bp_inconsistent");
* women's and men's answer codes recoded to one canonical meaning.

Row rules (each removed row gets exactly one reason; totals must reconcile, AC-DQ-03):
``interview_incomplete``, then the target's exclusion codes (``target_dont_know``), then
``target_missing``. Duplicate record keys stop the run. A rule removing more than 5 % of
rows stops the run unless acknowledged in the schema (AC-DQ-04). Identical answers from
different people are kept.
"""

from __future__ import annotations

import logging
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from heartguard.config.datasets import DatasetSourcesConfig, FeatureSchema
from heartguard.config.settings import Settings
from heartguard.contracts.data_quality import CleaningManifest, LinkResult, ValueCleaningCount
from heartguard.contracts.manifests import ExtractManifest
from heartguard.data import harmonization, ingestion, validation
from heartguard.errors import DataValidationError, ExcessiveExclusionError, ProvenanceError

logger = logging.getLogger(__name__)

MODEL_FRAME_FILE = "model_frame.parquet"
EXCLUSIONS_FILE = "exclusions.parquet"
CLEANING_MANIFEST_FILE = "cleaning_manifest.json"
EXCLUSION_LIMIT = 0.05
INTERVIEW_COMPLETE = 1.0
BP_PAIRS = (1, 2, 3)

ValueLog = Counter[tuple[str, str, str]]
"""(field, respondent_file, reason) -> count."""


def processed_dir(settings: Settings) -> Path:
    return settings.data_dir / "processed"


def clean_values(
    frame: pd.DataFrame, schema: FeatureSchema, source_id: str, log: ValueLog
) -> pd.DataFrame:
    """Apply every field's cleaning rule for one source; counts go to ``log`` (no values)."""
    out = frame.copy()
    group = str(out["respondent_file"].iloc[0]) if len(out) else source_id
    for field in schema.fields_for(source_id):
        rule = field.cleaning
        if rule is None or field.name not in out.columns:
            continue
        values = pd.to_numeric(out[field.name], errors="coerce").astype("float64")
        for code, reason in rule.missing_codes.items():
            hit = values == code
            if hit.any():
                log[(field.name, group, reason)] += int(hit.sum())
                values = values.mask(hit)
        recode = rule.recode.get(source_id)
        if recode is not None:
            values = values.map({float(k): float(v) for k, v in recode.items()})
        if rule.kind == "numeric":
            values = values * rule.scale
            if rule.valid_range is not None:
                low, high = rule.valid_range
                bad = values.notna() & ((values < low) | (values > high))
                if bad.any():
                    log[(field.name, group, "implausible")] += int(bad.sum())
                    values = values.mask(bad)
            if rule.top_code is not None:
                top = values == rule.top_code
                if top.any():
                    log[(field.name, group, "top_coded")] += int(top.sum())
        out[field.name] = values
    return _check_bp_pairs(out, group, log)


def _check_bp_pairs(frame: pd.DataFrame, group: str, log: ValueLog) -> pd.DataFrame:
    for i in BP_PAIRS:
        sys_col, dia_col = f"systolic_bp_{i}", f"diastolic_bp_{i}"
        if sys_col not in frame or dia_col not in frame:
            continue
        bad = frame[sys_col].notna() & frame[dia_col].notna() & (frame[dia_col] >= frame[sys_col])
        if bad.any():
            log[(sys_col, group, "bp_inconsistent")] += int(bad.sum())
            log[(dia_col, group, "bp_inconsistent")] += int(bad.sum())
            frame.loc[bad, [sys_col, dia_col]] = np.nan
        one_side = frame[sys_col].isna() != frame[dia_col].isna()
        if one_side.any():  # a reading is a pair: keep both halves or neither
            log[(sys_col, group, "bp_pair_incomplete")] += int(
                (one_side & frame[sys_col].notna()).sum()
            )
            log[(dia_col, group, "bp_pair_incomplete")] += int(
                (one_side & frame[dia_col].notna()).sum()
            )
            frame.loc[one_side, [sys_col, dia_col]] = np.nan
    return frame


def exclusion_reasons(frame: pd.DataFrame, schema: FeatureSchema) -> pd.Series:
    """One reason per row to exclude (missing = keep). Rules apply in documented order."""
    reasons = pd.Series(pd.NA, index=frame.index, dtype="object")
    if "interview_result" in frame:
        reasons = reasons.mask(
            frame["interview_result"] != INTERVIEW_COMPLETE, "interview_incomplete"
        )
    target = frame[schema.target.name]
    for code, reason in schema.target.exclude_codes.items():
        reasons = reasons.mask(reasons.isna() & (target == code), reason)
    reasons = reasons.mask(reasons.isna() & target.isna(), "target_missing")
    labels = {float(schema.target.positive), float(schema.target.negative)}
    unknown = reasons.isna() & ~target.isin(labels)
    if unknown.any():
        raise DataValidationError(f"{int(unknown.sum())} rows have an undocumented target code")
    return reasons


def _guard_exclusions(counts: Counter[str], total: int, schema: FeatureSchema) -> None:
    for reason, count in counts.items():
        if (
            total
            and count / total > EXCLUSION_LIMIT
            and reason not in schema.acknowledged_exclusions
        ):
            raise ExcessiveExclusionError(
                f"rule '{reason}' removes {count} of {total} rows ({count / total:.1%} > "
                f"{EXCLUSION_LIMIT:.0%}); review it and, if accepted, add it to "
                f"acknowledged_exclusions in configs/feature_schema.yaml"
            )


def _read_extract(
    settings: Settings, sources: DatasetSourcesConfig, source_id: str
) -> tuple[pd.DataFrame, ExtractManifest]:
    source = sources.get(source_id)
    manifest = ingestion.read_extract_manifest(settings, source)
    path = ingestion.interim_dir(settings) / manifest.output_file
    if not path.is_file() or ingestion.sha256_file(path) != manifest.output_sha256:
        raise ProvenanceError(
            f"{source_id}: interim extract is missing or changed since extraction"
        )
    return pd.read_parquet(path), manifest


def build_model_frame(
    settings: Settings, sources: DatasetSourcesConfig, schema: FeatureSchema
) -> CleaningManifest:
    """Clean, link, harmonize and validate every respondent file into one model frame.

    Writes ``data/processed/model_frame.parquet`` (retained rows), ``exclusions.parquet``
    (record key, file, reason) and ``cleaning_manifest.json``.
    """
    linked_ids = {link.source for link in schema.links}
    respondent_ids = [s.id for s in sources.sources if s.id not in linked_ids]
    log: ValueLog = Counter()
    input_sha: dict[str, str] = {}
    input_rows: dict[str, int] = {}
    cleaned: dict[str, pd.DataFrame] = {}

    for source_id in respondent_ids:
        frame, manifest = _read_extract(settings, sources, source_id)
        if manifest.feature_schema_version != schema.schema_version:
            raise ProvenanceError(
                f"{source_id}: extract uses feature schema v{manifest.feature_schema_version}, "
                f"current is v{schema.schema_version}; re-run `heartguard data extract`"
            )
        validation.validate(
            frame, validation.raw_extract_schema(schema, source_id, manifest.row_count)
        )
        input_sha[source_id] = manifest.output_sha256
        input_rows[manifest.respondent_file] = len(frame)
        cleaned[source_id] = clean_values(frame, schema, source_id, log)

    links: list[LinkResult] = []
    for link in schema.links:
        target = cleaned[link.into]
        source = sources.get(link.source)
        if not ingestion.is_registered(settings, source):
            links.append(
                LinkResult(
                    source_id=link.source,
                    into=link.into,
                    status="not_available",
                    rows_in_target=len(target),
                    rows_matched=0,
                )
            )
            for name in link.fields:
                target[name] = np.nan
            continue
        frame, manifest = _read_extract(settings, sources, link.source)
        validation.validate(
            frame, validation.raw_extract_schema(schema, link.source, manifest.row_count)
        )
        input_sha[link.source] = manifest.output_sha256
        # only the roster lines of interviewed people, so cleaning counts describe them
        keys = list(link.match_on)
        frame = frame.merge(target[keys].drop_duplicates(), on=keys, how="inner")
        frame["respondent_file"] = target["respondent_file"].iloc[0]
        frame = clean_values(frame, schema, link.source, log)
        merged, matched = harmonization.link_fields(target, frame, link)
        group = str(target["respondent_file"].iloc[0])
        log[(link.fields[0], group, "unlinked")] += len(target) - matched
        cleaned[link.into] = merged
        links.append(
            LinkResult(
                source_id=link.source,
                into=link.into,
                status="linked",
                rows_in_target=len(target),
                rows_matched=matched,
            )
        )

    pooled = harmonization.add_derived(pd.concat(cleaned.values(), ignore_index=True), schema)
    total = len(pooled)
    if pooled[schema.key_field].duplicated().any():
        raise DataValidationError("duplicate record keys across files; refusing to continue")

    reasons = exclusion_reasons(pooled, schema)
    excluded = reasons.notna()
    exclusion_counts: Counter[str] = Counter(reasons[excluded].astype(str))
    _guard_exclusions(exclusion_counts, total, schema)
    by_file: dict[str, dict[str, int]] = {}
    for (group, reason), count in (
        pooled[excluded].groupby(["respondent_file", reasons[excluded]]).size().items()
    ):
        by_file.setdefault(str(group), {})[str(reason)] = int(count)

    kept = pooled[~excluded].reset_index(drop=True)
    if len(kept) + int(excluded.sum()) != total:
        raise DataValidationError("row counts do not reconcile")
    validation.validate(kept, validation.harmonized_schema(schema))
    features = [feature.name for feature in schema.model_features]
    validation.validate(kept[features], validation.model_frame_schema(schema))

    out_dir = processed_dir(settings)
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = out_dir / MODEL_FRAME_FILE
    _write_parquet_atomic(kept, model_path)
    exclusions = pooled.loc[excluded, [schema.key_field, "respondent_file"]].assign(
        reason=reasons[excluded]
    )
    _write_parquet_atomic(exclusions.reset_index(drop=True), out_dir / EXCLUSIONS_FILE)

    target = kept[schema.target.name]
    result = CleaningManifest(
        feature_schema_version=schema.schema_version,
        input_sha256=input_sha,
        input_rows=input_rows,
        exclusions=dict(sorted(exclusion_counts.items())),
        exclusions_by_file=by_file,
        retained_rows=len(kept),
        retained_by_file={
            str(k): int(v) for k, v in kept["respondent_file"].value_counts().sort_index().items()
        },
        target_counts={
            "positive": int((target == schema.target.positive).sum()),
            "negative": int((target == schema.target.negative).sum()),
        },
        value_cleaning=tuple(
            ValueCleaningCount(field=f, respondent_file=g, reason=r, count=c)
            for (f, g, r), c in sorted(log.items())
        ),
        links=tuple(links),
        model_features=tuple(features),
        output_file=MODEL_FRAME_FILE,
        output_sha256=ingestion.sha256_file(model_path),
        exclusions_file=EXCLUSIONS_FILE,
        created_at=datetime.now(UTC),
    )
    ingestion._write_json_atomic(out_dir / CLEANING_MANIFEST_FILE, result)
    logger.info("model frame: %d of %d rows retained, %s", len(kept), total, dict(exclusion_counts))
    return result


def read_cleaning_manifest(settings: Settings) -> CleaningManifest:
    path = processed_dir(settings) / CLEANING_MANIFEST_FILE
    if not path.is_file():
        raise ProvenanceError(f"No cleaning manifest ({path}); run `heartguard data clean` first")
    return CleaningManifest.model_validate_json(path.read_text(encoding="utf-8"))


def read_model_frame(settings: Settings) -> pd.DataFrame:
    """The retained, cleaned frame, after checking it is the one the manifest describes."""
    manifest = read_cleaning_manifest(settings)
    path = processed_dir(settings) / manifest.output_file
    if not path.is_file() or ingestion.sha256_file(path) != manifest.output_sha256:
        raise ProvenanceError(
            "model frame is missing or changed since cleaning; re-run `heartguard data clean`"
        )
    return pd.read_parquet(path)


def _write_parquet_atomic(frame: pd.DataFrame, path: Path) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    frame.to_parquet(tmp, index=False)
    os.replace(tmp, path)
