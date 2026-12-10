"""Write and read generated cohorts under ``data/simulated/<name>/`` with a manifest (T-14.2).

Files are Parquet; the manifest pins the config, the evidence tables and every output file by
SHA-256, so a cohort can be traced to exactly the parameters that produced it.
"""

from __future__ import annotations

import hashlib
import json
import resource
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from heartguard.cohort.contracts import LABEL, CohortFile, CohortManifest, validate_cohort
from heartguard.cohort.generate import generate
from heartguard.config.cohort_config import COHORT_CONFIG_FILE, CohortConfig
from heartguard.config.settings import Settings
from heartguard.errors import DataValidationError

SIMULATED_DIR = "simulated"
FILES = {"visits": "visits.parquet", "outcomes": "outcomes.parquet"}
MANIFEST = "manifest.json"


def cohort_dir(settings: Settings, name: str) -> Path:
    return settings.data_dir / SIMULATED_DIR / name


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _peak_rss() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)  # macOS bytes, Linux KiB


def generate_and_write(
    settings: Settings,
    config: CohortConfig,
    name: str = "main",
    *,
    n_people: int | None = None,
    corr_scale: float = 1.0,
    mi_share_shift: float = 0.0,
) -> CohortManifest:
    """Generate, validate and write a cohort; returns its manifest."""
    started = time.monotonic()
    cohort = generate(
        settings, config, n_people=n_people, corr_scale=corr_scale, mi_share_shift=mi_share_shift
    )
    visits, outcomes = validate_cohort(cohort.visits, cohort.outcomes, config)
    out = cohort_dir(settings, name)
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for key, frame in (("visits", visits), ("outcomes", outcomes)):
        path = out / FILES[key]
        frame.to_parquet(path, index=False)
        files[key] = CohortFile(rows=len(frame), sha256=_sha256(path))
    people = len(outcomes)
    manifest = CohortManifest(
        name=name,
        label=LABEL.format(people=people),
        dataset_source=config.cohort.dataset_source,
        sample=n_people is not None,
        people=people,
        seed=config.cohort.seed.value,
        config_sha256=_sha256(settings.project_root / COHORT_CONFIG_FILE),
        evidence_sha256={name: spec.sha256 for name, spec in config.tables.items()},
        corr_scale=corr_scale,
        mi_share_shift=mi_share_shift,
        hazard_levels=cohort.k,
        lipid_cuts=cohort.lipid_cuts,
        outcome_counts={str(k): int(v) for k, v in outcomes.outcome.value_counts().items()},
        files=files,
        generated_at=datetime.now(UTC),
        elapsed_seconds=round(time.monotonic() - started, 1),
        peak_rss_bytes=_peak_rss(),
    )
    (out / MANIFEST).write_text(manifest.model_dump_json(indent=1) + "\n", "utf-8")
    return manifest


@dataclass(frozen=True)
class StoredCohort:
    manifest: CohortManifest
    visits: pd.DataFrame
    outcomes: pd.DataFrame


def read_cohort(settings: Settings, name: str = "main") -> StoredCohort:
    """Read a written cohort after checking every file against its manifest.

    Raises:
        DataValidationError: if the cohort is missing or a file changed after it was written.
    """
    out = cohort_dir(settings, name)
    try:
        manifest = CohortManifest.model_validate(json.loads((out / MANIFEST).read_text("utf-8")))
    except FileNotFoundError:
        raise DataValidationError(
            f"no cohort '{name}'; run `heartguard cohort generate` first"
        ) from None
    for key, record in manifest.files.items():
        if _sha256(out / FILES[key]) != record.sha256:
            raise DataValidationError(f"cohort file {FILES[key]} changed since it was written")
    return StoredCohort(
        manifest,
        pd.read_parquet(out / FILES["visits"]),
        pd.read_parquet(out / FILES["outcomes"]),
    )
