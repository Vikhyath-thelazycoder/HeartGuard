"""Split assignment (T-4.1, docs/05 §3, AC-ML-01).

Every retained record gets exactly one split label (train / validation / calibration / test),
stratified by respondent file x target and fixed by the config seed, so every experiment uses
the same partitions. About 20 % of states (spread across regions) are also *marked* for the
geography check; their rows stay in the main split (D-045, D-046).

Writes ``data/processed/split_assignments.parquet`` (record key, split, heldout_state) and
``split_manifest.json`` (seed, counts, prevalence per split, ``split_id``).
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from heartguard.config.datasets import FeatureSchema
from heartguard.config.model_config import SPLITS, ModelConfig
from heartguard.config.settings import Settings
from heartguard.contracts.ml import SplitCount, SplitManifest
from heartguard.data import cleaning, ingestion
from heartguard.errors import ProvenanceError, SplitError

SPLIT_FILE = "split_assignments.parquet"
SPLIT_MANIFEST_FILE = "split_manifest.json"
PREVALENCE_TOLERANCE_PP = 0.5


def assign_splits(frame: pd.DataFrame, schema: FeatureSchema, config: ModelConfig) -> pd.Series:
    """Split label per row: shuffle each stratum with the seed and cut it by the fractions."""
    split = config.split
    columns = [schema.target.name if c == "target" else c for c in split.stratify_by]
    labels = pd.Series(index=frame.index, dtype="object")
    rng = np.random.default_rng(split.seed)
    bounds = np.cumsum([split.fractions[name] for name in SPLITS])
    # strata and their members in a fixed (key-sorted) order, so the result depends on the seed only
    ordered = frame.sort_values(schema.key_field)
    for _, members in ordered.groupby(columns, sort=True):
        index = members.index.to_numpy()[rng.permutation(len(members))]
        cuts = np.rint(bounds * len(index)).astype(int)
        for name, start, stop in zip(SPLITS, np.r_[0, cuts[:-1]], cuts, strict=True):
            labels.loc[index[start:stop]] = name
    if labels.isna().any():
        raise SplitError("some rows received no split label")
    return labels


def heldout_states(frame: pd.DataFrame, config: ModelConfig) -> tuple[int, ...]:
    """About ``fraction`` of the states in each region, chosen with the config seed."""
    held = config.heldout_states
    rng = np.random.default_rng(held.seed)
    present = set(frame["state"].dropna().astype(int))
    chosen: list[int] = []
    for region in sorted(held.regions):
        states = sorted(code for code in held.regions[region] if code in present)
        take = max(1, round(held.fraction * len(states))) if states else 0
        chosen += [int(code) for code in rng.choice(states, size=take, replace=False)]
    unmapped = present - {code for states in held.regions.values() for code in states}
    if unmapped:
        raise SplitError(f"state codes without a region in model_config.yaml: {sorted(unmapped)}")
    if present and set(chosen) >= present:
        raise SplitError(
            "every state would be held out; the geography check needs at least one state "
            "left to train on"
        )
    return tuple(sorted(chosen))


def split_id(assignments: pd.DataFrame) -> str:
    """Short content hash of the assignment table (identical splits -> identical id)."""
    digest = hashlib.sha256()
    for column in assignments.columns:
        digest.update(assignments[column].astype(str).str.cat(sep="\n").encode())
    return digest.hexdigest()[:16]


def build_splits(settings: Settings, schema: FeatureSchema, config: ModelConfig) -> SplitManifest:
    """Assign, check and write the split table for the current model frame."""
    cleaning_manifest = cleaning.read_cleaning_manifest(settings)
    frame = cleaning.read_model_frame(settings)
    target = schema.target.name
    labels = assign_splits(frame, schema, config)
    held = heldout_states(frame, config)
    assignments = pd.DataFrame(
        {
            schema.key_field: frame[schema.key_field].astype(str),
            "split": labels.astype(str),
            "heldout_state": frame["state"].astype(int).isin(held),
        }
    )

    overall = float(frame[target].mean())
    counts: list[SplitCount] = []
    for name in SPLITS:
        part = frame[labels == name]
        for group, rows in [("all", part), *part.groupby("respondent_file")]:
            positives = int(rows[target].sum())
            counts.append(
                SplitCount(
                    split=name,
                    group=str(group),
                    rows=len(rows),
                    positives=positives,
                    prevalence_pct=round(100 * positives / len(rows), 4) if len(rows) else 0.0,
                )
            )
        gap = abs(100 * float(part[target].mean()) - 100 * overall)
        if gap > PREVALENCE_TOLERANCE_PP:
            raise SplitError(f"{name} prevalence differs from overall by {gap:.2f} pp")
    smallest = min(c.positives for c in counts if c.group == "all")

    out = cleaning.processed_dir(settings)
    path = out / SPLIT_FILE
    tmp = path.with_name(f".{path.name}.tmp")
    assignments.to_parquet(tmp, index=False)
    tmp.replace(path)
    manifest = SplitManifest(
        split_id=split_id(assignments),
        seed=config.split.seed,
        fractions=config.split.fractions,
        stratify_by=config.split.stratify_by,
        model_frame_sha256=cleaning_manifest.output_sha256,
        rows=len(frame),
        overall_prevalence_pct=round(100 * overall, 4),
        counts=tuple(counts),
        smallest_split_positives=smallest,
        selection_method="cv_train_validation"
        if smallest < config.split.min_positives_per_split
        else "validation_split",
        heldout_states=held,
        heldout_state_rows=int(assignments["heldout_state"].sum()),
        output_file=SPLIT_FILE,
        output_sha256=ingestion.sha256_file(path),
        created_at=datetime.now(UTC),
    )
    ingestion._write_json_atomic(out / SPLIT_MANIFEST_FILE, manifest)
    return manifest


def read_split_manifest(settings: Settings) -> SplitManifest:
    path = cleaning.processed_dir(settings) / SPLIT_MANIFEST_FILE
    if not path.is_file():
        raise ProvenanceError(f"No split manifest ({path}); run `heartguard data split` first")
    return SplitManifest.model_validate_json(path.read_text(encoding="utf-8"))


def load_split_frame(
    settings: Settings, schema: FeatureSchema
) -> tuple[pd.DataFrame, SplitManifest]:
    """The model frame with ``split`` and ``heldout_state`` columns, after verifying both files."""
    manifest = read_split_manifest(settings)
    cleaning_manifest = cleaning.read_cleaning_manifest(settings)
    if manifest.model_frame_sha256 != cleaning_manifest.output_sha256:
        raise ProvenanceError(
            "splits were made for a different model frame; re-run `heartguard data split`"
        )
    path = cleaning.processed_dir(settings) / manifest.output_file
    if not path.is_file() or ingestion.sha256_file(path) != manifest.output_sha256:
        raise ProvenanceError(
            "split assignments are missing or changed; re-run `heartguard data split`"
        )
    frame = cleaning.read_model_frame(settings)
    frame[schema.key_field] = frame[schema.key_field].astype(str)
    assignments = pd.read_parquet(path)
    merged = frame.merge(assignments, on=schema.key_field, how="left", validate="one_to_one")
    if merged["split"].isna().any():
        raise SplitError("some model-frame rows have no split label")
    return merged, manifest
