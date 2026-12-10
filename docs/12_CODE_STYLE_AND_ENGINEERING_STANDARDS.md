# 12 · Code Style and Engineering Standards

> **Authority:** Python conventions, naming, typing, tooling, exceptions, logging, configuration, dependencies and review rules.

---

## 1. General principles

Clear names; small focused functions (guideline ≤ 40 lines; files ≤ 400 lines); explicit interfaces (Pydantic/Pandera contracts at module boundaries); type hints on all public functions; docstrings (Google style) on public modules, classes and functions; centralised configuration; deterministic processing with explicit seeds; no hidden global state (except a cached, read-only loaded model in the API process); no business logic in API route functions or frontend code; frontend: ES modules, ESLint + Prettier, no `innerHTML` with dynamic values; no silent `except:`.

Avoid: giant files/functions, duplicated logic, magic numbers (put them in config with a name), unexplained abbreviations, speculative abstractions, circular imports, repeatedly reading large files, hard-coded column names outside `feature_schema.yaml`, unverified assumptions encoded as rules.

## 2. Tooling

| Tool | Status | Configuration |
|---|---|---|
| Ruff (lint + format) | **Mandatory** | `pyproject.toml`: line length 100; rules `E,F,W,I,B,UP,SIM,N,S` (bandit-style security rules; tests may ignore `S101`) |
| pytest | **Mandatory** | `pyproject.toml` markers: `unit`, `data`, `leakage`, `model`, `calibration`, `reliability`, `explain`, `whatif`, `safety`, `integration`, `slow`, `requires_data` |
| pytest-cov | Recommended | Coverage reported for `src/heartguard`; target ≥ 80 % line coverage on `reliability`, `simulation`, `guidance`, `models.registry`, `models.inference` |
| mypy | Optional (recommended) | `--strict` on `heartguard.contracts`, `heartguard.reliability`, `heartguard.simulation`; lenient elsewhere |
| pre-commit | Optional | ruff, ruff-format, end-of-file-fixer, check-added-large-files (blocks > 1 MB, protects against committing data) |
| pip-audit | **Mandatory before release** | `pip-audit -r requirements.txt` |
| Git | **Mandatory** | Branch per task (`t-5.2-xgboost-training`), small commits, PR/merge checklist (§8) |

## 3. Naming

| Item | Convention | Example |
|---|---|---|
| Packages/modules | `snake_case`, nouns | `heartguard.reliability.plausibility` |
| Functions | `snake_case`, verbs | `assign_splits`, `explain_local` |
| Classes | `PascalCase` | `AssessmentInput`, `ModelManifest` |
| Exceptions | `PascalCase` + `Error` | `SchemaMismatchError` |
| Constants | `UPPER_SNAKE_CASE`, only for true constants | `PERCENT = 100` |
| Variables | descriptive `snake_case`; arrays `y_true`, `y_prob` | — |
| Config keys | `snake_case`, nested by component | `model.xgboost.search.n_iter` |
| Canonical feature names | `snake_case`, defined only in `feature_schema.yaml` | `physical_activity_any` |
| Test files | `test_<module>.py`; test names `test_<behaviour>_<condition>` | `test_scenario_rejects_age_in_intervention_mode` |
| Model versions | `<algorithm>-<dataset_version>-<yyyymmddThhmm>` | `xgb-nfhs5v1-20261201T1015` |
| Experiment runs | `run-<yyyymmddThhmmss>-<short hash>` | — |
| Reports | `<report_type>.json` + `.md` in versioned directories | `reports/final_evaluation/<model_version>/evaluation.json` |

## 4. Typing and contracts

- Public functions fully annotated; `from __future__ import annotations`.
- DataFrames crossing module boundaries are validated with Pandera schemas (`heartguard.data.validation`); single records with Pydantic models (`heartguard.contracts`).
- No `Any` in public signatures of `contracts`, `services`, `reliability`, `simulation`.

## 5. Exceptions

- Base `HeartGuardError`; subclasses per failure family (`ConfigError`, `ProvenanceError`, `IngestionError` (archive/resource limits), `DataValidationError`, `ExcessiveExclusionError`, `LeakageError`, `SplitError`, `TrainingError`, `CalibrationError`, `ArtifactError`, `SchemaMismatchError`, `InferenceError`, `ExplanationError`, `ScenarioValidationError`, `ReevaluationRefused`).
- Raise early with a message that helps the developer and **contains no health values**.
- Catch only where you can handle; services translate exceptions into result objects for the UI ([03 §4.4](03_SYSTEM_ARCHITECTURE.md)).
- **A failed prediction stays failed**: never return defaults, cached values from another input, or random numbers.

## 6. Logging

- Standard library `logging`, configured once in `heartguard.observability.logging_config` (JSON-lines formatter optional).
- Module-level `logger = logging.getLogger(__name__)`.
- Levels: DEBUG (dev only, still no input values), INFO (pipeline milestones, counts), WARNING (recoverable issues), ERROR (failed operations).
- Logging policy and redaction filter: [11 §6](11_SECURITY_AND_PRIVACY.md).

## 7. Configuration

- All tunables in `configs/*.yaml`, loaded into Pydantic models in `heartguard.config.settings`; validated at start-up; one `Settings` object passed explicitly (no module-level singletons except a cached loader).
- Environment variables (prefix `HEARTGUARD_`) override paths and log level only.
- Paths resolved relative to the project root; no hard-coded absolute paths.

## 8. Dependency management

- `pyproject.toml` declares the package and loose compatible ranges; `requirements.txt` is the **pinned lock** for reproducible installs; `requirements-dev.txt` pins dev tools.
- Optional groups (`[project.optional-dependencies]`): `dev`, `anomaly` (if Isolation Forest stays in sklearn, no extra needed), `tracking` (MLflow, P3).
- Add a dependency only with: purpose, component, alternative considered, licence — recorded in the PR and in [03 §9](03_SYSTEM_ARCHITECTURE.md) if mandatory.
- Remove unused dependencies (checked at Gate J).

## 9. Code review checklist (every merge)

- [ ] Correctness: behaviour matches the task's acceptance criteria in [17](17_TASK_BACKLOG.md).
- [ ] Tests: new behaviour has tests that fail before and pass after; negative cases included.
- [ ] Leakage: no test-set access outside `final_evaluation`; transformers fitted inside the pipeline on train only.
- [ ] Input validation: no unvalidated value reaches preprocessing.
- [ ] Security: no secrets, no `unsafe_allow_html` with dynamic content, artifact loading via registry only.
- [ ] Medical safety: wording follows [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md); safety tests pass.
- [ ] Performance: no repeated large-file reads; benchmarks updated if relevant.
- [ ] Documentation: affected docs and configs updated; decisions recorded (D-xx).
- [ ] Dataset compatibility: column names come from the schema; no invented fields.
- [ ] Reproducibility: seeds/config hashes recorded; manifests updated.
