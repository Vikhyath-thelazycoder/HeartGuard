"""Model registry (T-6.3, docs/11 §2, docs/20 §3, AC-SEC-03).

``artifacts/models/<version>/`` holds ``model.joblib``, ``reference_profile.json`` and
``manifest.json`` (with a SHA-256 per artifact). Loading verifies every hash *before*
``joblib.load`` (a joblib file can run code), only from inside ``artifacts/models/``, only for a
version name matching ``VERSION_PATTERN``. ``ACTIVE`` names the model the app uses; it is written
after the final evaluation.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import joblib

from heartguard.config.settings import Settings
from heartguard.contracts.ml import ModelManifest
from heartguard.data import ingestion
from heartguard.errors import ArtifactError

VERSION_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
MODEL_FILE = "model.joblib"
PROFILE_FILE = "reference_profile.json"
MANIFEST_FILE = "manifest.json"
ACTIVE_FILE = "ACTIVE"


def models_dir(settings: Settings) -> Path:
    return settings.artifact_dir / "models"


def model_dir(settings: Settings, version: str) -> Path:
    """The directory of ``version``; refuses names that could escape ``artifacts/models``."""
    if not VERSION_PATTERN.fullmatch(version):
        raise ArtifactError(f"invalid model version name: {version!r}")
    root = models_dir(settings).resolve()
    path = (root / version).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ArtifactError("model version resolves outside artifacts/models")
    return path


def write_model(
    settings: Settings,
    version: str,
    model: Any,
    reference_profile: dict[str, Any],
    manifest_fields: dict[str, Any],
    extra_files: dict[str, bytes] | None = None,
) -> ModelManifest:
    """Write the artifacts, hash them and write the manifest (refuses to overwrite a version)."""
    folder = model_dir(settings, version)
    if folder.exists():
        raise ArtifactError(f"model version {version} already exists")
    folder.mkdir(parents=True)
    joblib.dump(model, folder / MODEL_FILE)
    (folder / PROFILE_FILE).write_text(
        json.dumps(reference_profile, indent=2) + "\n", encoding="utf-8"
    )
    for name, content in (extra_files or {}).items():
        if "/" in name or name.startswith("."):
            raise ArtifactError(f"invalid artifact file name {name!r}")
        (folder / name).write_bytes(content)
    names = (MODEL_FILE, PROFILE_FILE, *(extra_files or {}))
    hashes = {name: ingestion.sha256_file(folder / name) for name in names}
    manifest = ModelManifest(
        model_version=version,
        artifact_hashes=hashes,
        reference_profile_hash=hashes[PROFILE_FILE],
        **manifest_fields,
    )
    ingestion._write_json_atomic(folder / MANIFEST_FILE, manifest)
    return manifest


def read_manifest(settings: Settings, version: str) -> ModelManifest:
    path = model_dir(settings, version) / MANIFEST_FILE
    if not path.is_file():
        raise ArtifactError(f"model {version} has no manifest")
    return ModelManifest.model_validate_json(path.read_text(encoding="utf-8"))


def update_manifest(settings: Settings, manifest: ModelManifest) -> None:
    ingestion._write_json_atomic(
        model_dir(settings, manifest.model_version) / MANIFEST_FILE, manifest
    )


def verify(settings: Settings, version: str) -> ModelManifest:
    """Check every artifact against the manifest hash; raises ``ArtifactError`` on any mismatch."""
    manifest = read_manifest(settings, version)
    folder = model_dir(settings, version)
    for name, expected in manifest.artifact_hashes.items():
        path = folder / name
        if not path.is_file() or ingestion.sha256_file(path) != expected:
            raise ArtifactError(f"model {version}: {name} is missing or does not match its hash")
    return manifest


def active_version(settings: Settings) -> str | None:
    path = models_dir(settings) / ACTIVE_FILE
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").strip() or None


def activate(settings: Settings, version: str) -> None:
    verify(settings, version)
    path = models_dir(settings) / ACTIVE_FILE
    tmp = path.with_name(f".{ACTIVE_FILE}.tmp")
    tmp.write_text(version + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load(
    settings: Settings, version: str | None = None
) -> tuple[Any, ModelManifest, dict[str, Any]]:
    """(model, manifest, reference profile) for ``version`` or the ACTIVE one, hash-verified."""
    version = version or active_version(settings)
    if version is None:
        raise ArtifactError("no active model")
    manifest = verify(settings, version)
    folder = model_dir(settings, version)
    model = joblib.load(folder / MODEL_FILE)  # only after verify() matched the hash
    profile = json.loads((folder / PROFILE_FILE).read_text(encoding="utf-8"))
    return model, manifest, profile


def read_artifact(settings: Settings, version: str, name: str) -> bytes:
    """One artifact file's bytes, after checking it against the manifest hash."""
    manifest = read_manifest(settings, version)
    expected = manifest.artifact_hashes.get(name)
    path = model_dir(settings, version) / name
    if expected is None or not path.is_file() or ingestion.sha256_file(path) != expected:
        raise ArtifactError(f"model {version}: {name} is missing or does not match its hash")
    return path.read_bytes()


def versions(settings: Settings) -> list[dict[str, Any]]:
    """Registered versions for the Model & Data page (``versions`` report)."""
    root = models_dir(settings)
    if not root.is_dir():
        return []
    active = active_version(settings)
    out = []
    for folder in sorted(
        p for p in root.iterdir() if p.is_dir() and VERSION_PATTERN.fullmatch(p.name)
    ):
        try:
            manifest = read_manifest(settings, folder.name)
        except (ArtifactError, ValueError):
            continue
        out.append(
            {
                "version": manifest.model_version,
                "sha256": manifest.artifact_hashes[MODEL_FILE],
                "active": manifest.model_version == active,
                "algorithm": manifest.algorithm,
                "created_at": manifest.created_at.isoformat(),
                "final_evaluation": manifest.final_evaluation_ref,
            }
        )
    return out
