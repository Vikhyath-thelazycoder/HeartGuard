# 10 · Database Specification

> **Authority:** persistence decision (D-08, D-09) and the file-based metadata design that replaces a database in v1.

---

## 1. Decision: no database in v1

**What:** HeartGuard v1 uses no PostgreSQL (and no SQLite). Metadata lives in versioned JSON/YAML files; user inputs are not persisted at all.

**Why it matters:** a database brings credentials, migrations, backups, access control and a new place where sensitive data can leak. It should exist only if a requirement needs it.

**Requirement check**

| Candidate entity | Real v1 requirement? | v1 storage |
|---|---|---|
| DatasetVersion | Yes — provenance shown in app/report | `data/processed/DATASET_MANIFEST.json` |
| DataQualityReport | Yes | `reports/data_quality/<dataset_version>/data_quality.json` |
| ModelVersion | Yes — app must know the active model | `artifacts/models/<model_version>/manifest.json` + `artifacts/models/ACTIVE` (text file with version id) |
| EvaluationRun | Yes | `reports/experiments/<run_id>/*.json`, `reports/final_evaluation/<model_version>/evaluation.json` |
| PredictionRecord | **No** — no requirement to keep history; privacy risk | Not stored |
| ScenarioRecord | **No** | Not stored (session only) |
| GuidanceReference | Yes — curated list | `configs/guidance_references.yaml` (version-controlled, reviewed) |

**Alternatives considered:** PostgreSQL (rejected: no concurrency/sharing need, adds ops burden); SQLite (rejected for v1: files already give versioning via git/manifests; reconsider if evaluation history queries become complex).

**Limitations:** no cross-run querying beyond reading JSON; no multi-user history.

**Evidence to change:** a requirement for multi-user saved sessions, longitudinal evaluation dashboards across many runs, or a shared deployment.

## 2. File-based "schema"

Each JSON file has a top-level `schema_version` and is validated by a Pydantic model in `heartguard.contracts.manifests` when written and when read.

```mermaid
erDiagram
  DATASET_MANIFEST ||--o{ DATA_QUALITY_REPORT : "described by"
  DATASET_MANIFEST ||--o{ MODEL_MANIFEST : "trains"
  MODEL_MANIFEST ||--o{ EXPERIMENT_RECORD : "selected from"
  MODEL_MANIFEST ||--|| FINAL_EVALUATION : "evaluated once by"
  GUIDANCE_REFERENCE }o--|| GUIDANCE_FILE : "listed in"
  DATASET_MANIFEST {
    string dataset_version PK
    string schema_version
    list sources
    int raw_records
    int retained_records
    string feature_schema_version
    string config_hash
  }
  MODEL_MANIFEST {
    string model_version PK
    string dataset_version FK
    string algorithm
    string calibration_method
    json thresholds
    json artifact_hashes
    list feature_names_out
  }
  EXPERIMENT_RECORD {
    string run_id PK
    string dataset_version FK
    string split_id
    json params
    json validation_metrics
  }
  FINAL_EVALUATION {
    string model_version PK
    string run_at
    json metrics_with_ci
    json calibration_bins
  }
  GUIDANCE_REFERENCE {
    string ref_id PK
    string organisation
    string url
    string last_checked
  }
```

### 2.1 Keys and constraints (enforced in code)

| Rule | Enforcement |
|---|---|
| `dataset_version`, `model_version`, `run_id` unique and immutable | Writer refuses to overwrite an existing directory |
| Foreign references resolve | Loader checks the referenced manifest exists and its hash matches |
| `ACTIVE` points to an existing, hash-verified model | Registry check at app start |
| Final evaluation written once per model version | `ReevaluationRefused` unless explicitly overridden and logged |
| Guidance references complete | Pydantic required fields; `last_checked` ≤ 365 days old → warning in tests |

### 2.2 Versioning and "migrations"

`schema_version` per file type; readers support the current version and fail with a clear message on unknown versions. A version bump requires a migration note in [20](20_REPRODUCIBILITY_AND_MLOPS.md) and, if needed, a one-off conversion script.

### 2.3 Transactions and atomic writes

Write to a temporary file in the same directory, `fsync`, then atomic rename — prevents half-written manifests.

### 2.4 Backup and retention

Artifacts and reports are reproducible from code + raw data + configs; students back up `artifacts/` and `reports/` for the final submission (outside git). Raw data can be re-downloaded (checksums verify identity). No user data exists to retain or delete.

### 2.5 Error handling

Missing/corrupt manifest → `ArtifactError` → app disables assessments ([03 §6](03_SYSTEM_ARCHITECTURE.md)).

### 2.6 Test strategy

Unit tests write manifests into `tmp_path`, verify round-trip validation, refusal to overwrite, hash-mismatch detection and unknown schema version errors.

## 3. Extension path (if a database is later justified)

1. Add SQLAlchemy 2.x models mirroring the manifests above (DatasetVersion, ModelVersion, EvaluationRun, GuidanceReference) — **still no raw inputs**.
2. Start with SQLite file `heartguard.db` (gitignored); migrations with Alembic.
3. Move to PostgreSQL by changing `HEARTGUARD_DATABASE_URL`; credentials from environment only; least-privilege role (SELECT/INSERT on app tables, no DDL at runtime).
4. Primary keys: UUID or the existing version strings; foreign keys with `ON DELETE RESTRICT`; indexes on `dataset_version`, `model_version`, `created_at`.
5. If prediction history is ever required: store model version, timestamp, probability bucket and reliability status only — no feature values — with a documented retention period (e.g., 30 days) and a deletion job; requires a privacy review first.
6. Tests: separate test database (SQLite in-memory or a disposable Postgres container), transactions rolled back per test.
