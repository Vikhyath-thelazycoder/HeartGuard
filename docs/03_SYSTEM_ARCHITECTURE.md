# 03 · System Architecture

> **Authority:** components, responsibilities, contracts, data flows, error handling, trust boundaries and technology stack. Module paths match [13_REPOSITORY_STRUCTURE.md](13_REPOSITORY_STRUCTURE.md). Decisions: [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).

---

## 1. Architecture principles

1. **Two worlds, one contract.** Offline pipelines (ingest → train → evaluate) produce versioned artifacts; the online system — a local FastAPI service plus a static website — only *reads* those artifacts. It never trains, never touches raw data, and never recomputes reports.
2. **One preprocessing pipeline.** The same fitted scikit-learn `Pipeline` object is used for evaluation and for every app prediction (loaded from the model artifact).
3. **Fail closed.** If any validation, artifact or model step fails, the user sees a clear message and **no number**. A failed prediction is never replaced by a default, cached or random value.
4. **Separation of concerns.** Validation, reliability, inference, explanation, simulation and guidance are separate modules with typed inputs and outputs (Pydantic models in `heartguard.contracts`).
5. **Configuration over constants.** Column names, ranges, thresholds, paths and hyperparameters live in `configs/*.yaml`, validated at start-up.
6. **Privacy by default.** User inputs exist only in browser memory and in the API request being processed; nothing is stored; logs contain metadata only.
7. **Simplest thing that satisfies the requirements.** No database and no external services in v1 (D-08, D-09). The only web API is a localhost FastAPI service required by the 3D website (D-25).

## 2. Logical layers

| # | Layer | Module(s) | Responsibilities | Must NOT |
|---|---|---|---|---|
| 1 | Presentation | `frontend/` (Vite website: Home with 3D heart, Model & Data page) | Render sections, 3D/anatomy, collect input, call the API, display results, warnings and caveats | Train, preprocess, compute metrics, hold business rules, store or log inputs, insert user text as HTML |
| 1b | HTTP API | `heartguard.api` (FastAPI) | Thin endpoints mapping JSON ↔ Pydantic contracts and calling services; localhost only | Contain business logic; log request bodies; accept unvalidated fields |
| 2 | Application services | `heartguard.services` | Orchestrate use cases: `AssessmentService`, `ScenarioService`, `ReportService` | Contain UI code; bypass validation |
| 3 | Input validation | `heartguard.reliability.input_validation`, `heartguard.contracts.inputs` | Type, range, category, required-field and cross-field checks | Guess or fill values silently |
| 4 | Data ingestion | `heartguard.data.ingestion` | Register/download sources, verify checksums, extract columns to interim Parquet | Modify raw files; select features ad hoc |
| 5 | Data quality | `heartguard.data.validation`, `.profiling`, `.leakage_audit` | Pandera schemas, profiling, leakage checks, report data | Silently drop rows |
| 6 | Preprocessing | `heartguard.features.preprocessing`, `heartguard.data.cleaning`, `.harmonization`, `.splitting` | Code maps, missing codes, split assignment, sklearn preprocessor construction | Fit on anything but train |
| 7 | Model training | `heartguard.models.train` | Fit candidates, tuning, experiment logs | Read test split |
| 8 | Model inference | `heartguard.models.inference`, `heartguard.models.registry` | Load verified artifacts, predict probability | Invent features; continue on schema mismatch |
| 9 | Calibration & threshold | `heartguard.models.calibration`, `.thresholds` | Fit/choose calibrator (calibration split), choose reported thresholds (validation) | Use test split |
| 9b | Future risk engine | `heartguard.risk.who_cvd` | WHO 2019 South-Asia 10-year risk, heart age, contributions, What-If ([25](25_FUTURE_RISK_ENGINE.md)) | Train on anything; output certainties, life expectancy or medicine advice |
| 10 | Reliability assessment | `heartguard.reliability.plausibility`, `.distribution` (`.anomaly` optional) | Plausibility warnings, support/OOD checks | Produce a single "confidence %"; block valid-but-unusual inputs |
| 11 | Explainability | `heartguard.explainability.shap_analysis` | Global and local SHAP explanations, plain-language text | Use causal language |
| 12 | What-If simulation | `heartguard.simulation.what_if` | Build/validate scenarios, compare outputs via inference service | Mutate the original input; change model version mid-comparison |
| 13 | Health guidance | `heartguard.guidance.references`, `.safety` | Serve curated references and fixed safety messages | Prescribe, diagnose, personalise treatment |
| 14 | Persistence | *None in v1* — file artifacts via `heartguard.models.registry` and `heartguard.reporting` | Read/write manifests and reports | Store user inputs |
| 15 | Configuration | `heartguard.config` | Load and validate YAML + environment settings | Hold secrets in code |
| 16 | Logging & audit | `heartguard.observability` | Structured logs, pipeline audit trail | Log raw health inputs |
| 17 | Testing | `tests/` | Unit, data, leakage, model, safety, integration tests | Depend on real survey data in unit tests (use fixtures) |

## 3. High-level architecture (diagram A)

```mermaid
flowchart TB
  subgraph Offline["Offline pipelines (CLI: heartguard ...)"]
    ING[data.ingestion] --> DQ[data.validation / profiling / leakage_audit]
    DQ --> PRE[cleaning / harmonization / splitting]
    PRE --> TRN[models.train]
    TRN --> CAL[models.calibration + thresholds]
    CAL --> EVA[models.evaluate]
    EVA --> RPT[reporting: data quality, evaluation, model card]
  end
  subgraph Store["Local files (gitignored)"]
    RAW[(data/raw)] --- PROC[(data/processed)]
    ART[(artifacts/models/&lt;version&gt;)]
    REP[(reports/)]
  end
  subgraph Online["Website + local API (read-only)"]
    UI[frontend: Home + Model & Data] -->|JSON over localhost| API[heartguard.api FastAPI]
    API --> SVC[services]
    SVC --> IV[input_validation]
    SVC --> REL[reliability]
    SVC --> INF[models.inference]
    SVC --> XAI[explainability]
    SVC --> WIF[simulation.what_if]
    SVC --> GUI[guidance]
    SVC --> RS[ReportService]
  end
  ING --> RAW
  PRE --> PROC
  CAL --> ART
  RPT --> REP
  INF -->|verified load| ART
  XAI -->|background sample| ART
  REL -->|reference distribution| ART
  RS -->|read JSON| REP
  CFG[configs/*.yaml] -.-> Offline
  CFG -.-> Online
```

## 4. Data flows

### 4.1 Training flow (diagram C)

```mermaid
flowchart LR
  A[Source files] --> B[Provenance checks<br/>checksum, counts]
  B --> C[Schema validation<br/>RawExtractSchema]
  C --> D[Profiling]
  D --> E[Cleaning + harmonization]
  E --> F[Leakage review<br/>auto + manual]
  F --> G[Split assignment<br/>70/10/10/10]
  G --> H[Fit preprocessing<br/>train only]
  H --> I[Train candidates]
  I --> J[Select on validation]
  J --> K[Calibration assessment<br/>fit on calibration split]
  K --> L[Threshold selection<br/>validation]
  L --> M[Freeze config]
  M --> N[Final test evaluation<br/>once]
  N --> O[Artifacts + manifest]
  O --> P[Model card + reports]
```

| Step fails | Behaviour |
|---|---|
| Provenance (checksum/count mismatch) | Stop; report expected vs actual; no interim files written |
| Schema validation | Stop; Pandera failure cases summarised (no row dumps of health data beyond codes) |
| Large exclusion (> 5 % by one rule) | Stop unless acknowledged in config |
| Leakage blocking check | Stop; list offending features |
| Training/tuning error | Stop that candidate; others continue; run marked incomplete |
| Calibration/threshold error | Stop; no artifact promoted |
| Final evaluation re-run | Refused unless explicitly allowed and logged |

### 4.2 Prediction request lifecycle (diagram D)

```mermaid
sequenceDiagram
  actor U as User
  participant P as Home page · check section
  participant A as FastAPI /api/assess
  participant S as AssessmentService
  participant V as input_validation
  participant R as reliability
  participant M as inference
  participant X as explainability
  U->>P: fill form, submit
  P->>A: POST JSON (not stored)
  A->>S: AssessmentInput
  S->>V: validate(types, ranges, categories, cross-field)
  alt invalid
    V-->>P: ValidationReport(errors) — no prediction
  else valid
    S->>R: plausibility + distribution checks
    R-->>S: ReliabilityReport(warnings, support status)
    alt outside supported conditions (blocking OOD rule)
      S-->>P: result withheld + explanation
    else supported
      S->>M: predict(validated frame)
      M-->>S: raw score, calibrated probability, model_version
      S->>X: explain(validated frame)
      X-->>S: LocalExplanation or ExplanationUnavailable
      S-->>P: AssessmentResult
      P-->>U: probability + context + reliability panel + explanation + caveats
    end
  end
```

### 4.3 What-If lifecycle (diagram E)

```mermaid
sequenceDiagram
  actor U as User
  participant W as Home page · What-If section
  participant SS as ScenarioService
  participant WI as simulation.what_if
  participant AS as AssessmentService
  U->>W: choose base profile (from current session assessment)
  U->>W: change supported feature(s)
  W->>SS: ScenarioRequest(base_input_ref, changes, mode)
  SS->>WI: build_scenario (deep copy; base unchanged)
  WI->>WI: check feature supported & mode allowed & value permitted
  WI->>AS: assess(base) and assess(modified) with same model_version
  AS-->>WI: two AssessmentResults
  WI->>WI: verify identical model_version & pipeline hash
  WI-->>W: ScenarioResult(Δ percentage points, notes)
  W-->>U: side-by-side comparison + causal disclaimer
```

### 4.4 Error handling (diagram G)

```mermaid
flowchart TB
  E[Exception raised] --> T{HeartGuardError subtype?}
  T -->|InputValidationError| UI1[Show field-level messages<br/>no prediction]
  T -->|ReliabilityWithheld| UI2[Explain unsupported conditions<br/>no probability]
  T -->|ArtifactError / SchemaMismatchError| UI3[Model unavailable banner<br/>no prediction]
  T -->|ExplanationError| UI4[Show prediction<br/>'explanation unavailable']
  T -->|ConfigError| UI5[App refuses to start<br/>developer diagnostic]
  T -->|Unexpected| UI6[Generic error, no prediction<br/>log stack trace without inputs]
```

### 4.5 Security and trust boundaries (diagram H)

```mermaid
flowchart LR
  subgraph Untrusted
    USER[Browser user input]
    NET[DHS Program download]
  end
  subgraph Local["Local machine (trusted after verification)"]
    APP[FastAPI on 127.0.0.1 + static site]
    VAL[Validation boundary]
    ART[(artifacts/ — SHA-256 verified)]
    DATA[(data/ — checksummed)]
    LOG[(logs — metadata only)]
  end
  USER -->|form values| VAL --> APP
  NET -->|zip + checksum record| DATA
  APP -->|load only listed files| ART
  APP --> LOG
  APP -. no outbound calls with user data .-> X[(External services)]
```

Data persistence diagram (F) is intentionally omitted: v1 persists no user data (D-08, D-09). File artifacts are shown in diagram A.

## 5. Component contracts

All public functions use Pydantic models or typed pandas frames validated by Pandera. Exceptions derive from `heartguard.errors.HeartGuardError`.

| Component | Responsibility | Inputs | Outputs | Exceptions | Logging | Tests | Forbidden |
|---|---|---|---|---|---|---|---|
| `data.ingestion.register_source` | Record source metadata + checksum | path, source config | `SourceRecord` | `ProvenanceError` | file name, size, hash | checksum mismatch, missing file | editing raw files |
| `data.ingestion.extract_columns` | Chunked XPT → Parquet with selected columns | `SourceRecord`, schema | interim Parquet path, row count | `SchemaMismatchError` | rows read, duration, peak memory | missing column, count mismatch | keeping unlisted columns |
| `data.validation.validate_*` | Pandera validation | DataFrame | validated DataFrame / `ValidationSummary` | `DataValidationError` | counts of failures by check | each check positive + negative | dropping rows |
| `data.cleaning.clean` | Apply code maps, missing codes, exclusions with reasons | interim frame, schema | harmonized frame, `ExclusionLog` | `ExcessiveExclusionError` | exclusions by reason | each rule, guard | statistical outlier removal |
| `data.leakage_audit.run` | L1–L3, L6 checks | feature list, frames | `LeakageReport` | `LeakageError` (blocking) | flagged features | each check | auto-approving manual items |
| `data.splitting.assign_splits` | Stratified split | harmonized frame, seed | split assignment frame | `SplitError` | counts per split × respondent file × target | determinism, stratification, disjointness | re-splitting per experiment |
| `features.preprocessing.build_preprocessor` | Construct unfitted ColumnTransformer from schema | feature schema | sklearn transformer | `ConfigError` | — | feature names, unknown handling | fitting itself |
| `models.train.train_candidates` | Fit candidates with tuning | train frame, config | fitted pipelines + `ExperimentRecord` | `TrainingError` | params, durations | deterministic seed, smoke fit | reading validation/test for fitting (except early stopping on validation) |
| `models.calibration.fit_calibrators` | Fit and choose calibrator | model, calibration + validation frames | calibrated model, `CalibrationReport` | `CalibrationError` | method chosen, metrics | split usage, compatibility | touching test |
| `models.thresholds.select` | Compute reported thresholds | validation probs/labels | `ThresholdReport` | — | thresholds | Youden correctness | touching test |
| `models.evaluate.final_evaluation` | One-time test evaluation | frozen artifact, test frame | `EvaluationReport` | `ReevaluationRefused` | run id | refuses re-run | tuning anything |
| `models.registry.load` | Verify manifest + hashes, load pipeline | model version | `LoadedModel` | `ArtifactError`, `SchemaMismatchError` | version, hash ok | tampered file, missing file, schema drift | loading paths outside `artifacts/` |
| `models.inference.predict` | Probability for validated rows | `LoadedModel`, validated frame | `Prediction(raw_score, probability, model_version)` | `InferenceError` | latency, version (no inputs) | output range, feature order | defaulting values |
| `reliability.input_validation.validate` | Field and cross-field rules | raw form dict | `AssessmentInput` or `ValidationReport` | — (returns report) | count of errors by field name | each rule | coercing invalid values |
| `reliability.plausibility.check` | Soft rules (e.g., extreme BMI) | `AssessmentInput` | list of `ReliabilityFinding` | — | finding codes | each rule | blocking valid input |
| `reliability.distribution.check` | Support/OOD check vs training reference | `AssessmentInput`, reference profile | `DistributionReport` | `ReferenceMissingError` | status code | rare combo, out-of-range | claiming medical invalidity |
| `explainability.shap_analysis.explain_local` | SHAP values for one row | `LoadedModel`, validated frame | `LocalExplanation` | `ExplanationError` | duration | feature-name consistency, additivity | causal wording |
| `simulation.what_if.run_scenario` | Compare base vs modified | base input, changes, mode | `ScenarioResult` | `ScenarioValidationError` | changed feature names only | immutability, Δ maths, same version | mutating base |
| `guidance.references.load` | Load and validate curated references | YAML | list of `GuidanceReference` | `ConfigError` | count, stale refs | missing fields, stale date | generating text |
| `guidance.safety.messages` | Fixed safety copy | context key | `SafetyMessage` | — | — | banned-phrase tests | conditioning on probability for reassurance |

### 5.1 Key data contracts (Pydantic)

- `AssessmentInput`: one field per feature in `feature_schema.yaml` (generated or hand-written to match; a unit test asserts the match), with `Literal` categories, numeric bounds, and `None` allowed only for optional fields ("Prefer not to say").
- `AssessmentResult`: `model_version`, `probability` (calibrated, 0–1), `raw_score` (log-odds), `base_rate` (training prevalence), `calibration_summary` (bin containing the probability with observed rate and n), `reliability: ReliabilityReport`, `explanation: LocalExplanation | ExplanationUnavailable`, `caveats: list[str]`.
- `ReliabilityReport`: `validity` (always "passed" if a result exists), `plausibility_findings`, `distribution_status` ∈ {`supported`, `sparse_support`, `outside_support`}, `uncertainty` ("not available in this version" in v1).
- `ScenarioResult`: `scenario_id` (UUID4), `model_version`, `mode` ∈ {`intervention`, `sensitivity`}, `changed_features`, `base_probability`, `modified_probability`, `delta_pp` (percentage points), `relative_change` (only if base ≥ 0.01, else `None`), `notes`.
- `ModelManifest`: see [20 §3](20_REPRODUCIBILITY_AND_MLOPS.md).

### 5.2 Local HTTP API (D-25)

FastAPI app in `heartguard.api`, started with `heartguard serve`, bound to `127.0.0.1`. JSON only; request and response bodies are the Pydantic contracts above; bodies are never logged.

| Method & path | Purpose | Request → Response | Errors |
|---|---|---|---|
| `GET /api/health` | Liveness + whether a verified model is loaded | — → `{status, model_version \| null}` | — |
| `GET /api/schema` | Form definition generated from `feature_schema.yaml` (labels, units, options, ranges, optional flags) | — → `FormSchema` | 503 if schema invalid |
| `POST /api/risk` | WHO engine: 10-year risk, heart age, contributions | `RiskInput` → `RiskResult` | 422 invalid; 409 outside applicability (age/range) |
| `POST /api/assess` | NFHS-5 ML: validation → reliability → inference → explanation | `AssessmentInput` → `AssessmentResult` | 422 field errors (no prediction); 409 withheld (outside support); 503 model unavailable |
| `POST /api/scenario` | What-If comparison | `ScenarioRequest` (base input + changes + mode) → `ScenarioResult` | 422 disallowed change; 409 version mismatch |
| `GET /api/guidance` | Curated references, emergency message (112), next-steps copy | — → `GuidanceBundle` | fallback emergency text if YAML invalid |
| `GET /api/reports/{name}` | Data-quality, experiments, calibration, final evaluation, model card summary for the Model & Data page; `name` from a fixed allow-list | — → report JSON | 404 when not generated |

The API is stateless: the What-If request carries the base input again rather than referencing a stored one (D-09).

## 6. Error catalogue (failure modes)

| Failure | Detection | User message | Developer diagnostic | Stop? | Recoverable? | Test |
|---|---|---|---|---|---|---|
| Dataset file not found | path check | — (CLI) "Source file missing: see data/README.md" | expected path | Yes | Yes (download) | unit |
| Source unavailable (download) | HTTP error | CLI message | status code, URL | Yes | Retry later | unit (mocked) |
| Unsupported file format | extension + magic bytes | CLI message | detected type | Yes | Yes | unit |
| Schema mismatch | Pandera | CLI message | failing columns/checks | Yes | Fix config | data test |
| Target column missing | schema | CLI | column name | Yes | No (wrong file) | data test |
| Invalid feature type / category | schema / Pydantic | Form field message | field, rule | Yes (for that input) | Yes | unit |
| Empty dataset | row count = 0 | CLI | stage | Yes | No | data test |
| Excessive missingness | threshold | CLI | feature, % | Yes | Config decision | data test |
| Duplicate record keys | uniqueness check | CLI | count, sample keys | Yes | Investigate | data test |
| Suspected leakage | leakage audit | CLI | features flagged | Yes (blocking checks) | Review | leakage test |
| Incompatible sources | harmonization map missing feature | CLI | feature/year | Yes | Drop feature | data test |
| Model artifact missing | registry | "The model is not available. Assessments are disabled." | path | Yes | Retrain/restore | unit |
| Artifact incompatible / hash mismatch | manifest check | same as above | expected vs actual hash/version | Yes | Restore | unit |
| Preprocessing mismatch (feature names) | manifest vs schema | same | diff of names | Yes | Retrain | unit |
| Calibration artifact missing | registry | same | path | Yes | Retrain | unit |
| Invalid inference input | validation | field messages | — | Yes | Yes | unit |
| Out-of-distribution | distribution check | warning or withheld result | status, reason codes | Depends on rule | — | reliability test |
| SHAP failure | exception in explainer | "Explanation unavailable for this result." | exception type | No (prediction still shown) | — | explainability test |
| Database unavailable | n/a in v1 | — | — | — | — | — |
| Invalid environment config | start-up validation | "Configuration error — see logs" | field errors | Yes | Fix config | unit |
| Missing guidance references | loader | Guidance section shows "content unavailable"; safety banner still shown (hard-coded fallback) | missing keys | No | Fix YAML | unit |
| Insufficient evaluation samples | count check | Lab shows "insufficient data" | subgroup, n | No | — | unit |

## 7. Architectural decisions summary

D-08 (no database), D-09 (no input storage), D-13 (no binary verdict), D-14 (no composite confidence), D-21 (artifact trust), D-25 (website + local API), D-26 (next-steps nudge). Rationale in [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).

## 8. Scaling and extension paths (not in v1)

- Persistence of evaluation history: SQLite via SQLAlchemy, then PostgreSQL ([10](10_DATABASE_SPECIFICATION.md)).
- Experiment tracking: MLflow local file store ([20](20_REPRODUCIBILITY_AND_MLOPS.md)).
- Containerised demo: Docker image (optional, P3).

## 9. Technology stack (D-20)

| Technology | Why needed | Used by | Mandatory? | Complexity | Overlap check | How tested | Apple Silicon |
|---|---|---|---|---|---|---|---|
| Python 3.11 | Language | all | Yes | — | — | CI-local test run | Native arm64 |
| pandas | Tabular processing, XPT reading (`read_sas`) | data, services | Yes | Low | — | unit tests | Yes |
| numpy | Numerics | all | Yes (pandas dep.) | Low | — | — | Yes |
| pyarrow | Parquet read/write for interim/processed data | data | Yes | Low | Replaces CSV (faster, typed) | round-trip test | Yes (wheels) |
| scikit-learn | Pipelines, LR, RF, CV, calibration, metrics | features, models | Yes | Medium | — | model tests | Yes |
| xgboost | Gradient-boosted trees candidate | models | Yes (candidate per brief) | Medium | sklearn HistGradientBoosting overlaps; kept per brief | smoke fit test | Wheels available; **OpenMP runtime requirement on macOS to be verified at T-1.1** (may need `libomp`) |
| shap | Explanations | explainability | Yes | Medium | — | explainability tests | Verify wheel at T-1.1 |
| pandera | DataFrame schemas | data | Yes | Low | Pydantic covers single records, not frames | data tests | Pure Python |
| pydantic (v2) | Config + input/result contracts | contracts, config | Yes | Low | — | unit tests | Yes |
| PyYAML | Load YAML configs | config | Yes | Low | — | unit | Yes |
| FastAPI + Uvicorn | Local HTTP API for the website | api | Yes (D-25) | Low–Medium | Reuses Pydantic contracts | `TestClient` API tests | Yes |
| Node.js LTS + Vite | Build/dev server for the website | frontend | Yes (D-25) | Medium | — | `vite build` in CI-local | Yes (arm64) |
| three.js | 3D heart rendering, GLB loading | frontend | Yes | Medium | — | Vitest unit tests for scene setup helpers; manual UAT | WebGL in Safari/Chrome |
| GSAP + ScrollTrigger | Scroll-linked animation | frontend | Yes | Low | — | Vitest for timeline config | Yes |
| Lenis | Smooth scrolling | frontend | Yes | Low | — | disabled under reduced motion (test) | Yes |
| Chart.js | Charts on Model & Data page | frontend | Yes | Low | — | render smoke tests | Yes |
| Vitest | Frontend unit tests | frontend dev | Yes (dev) | Low | — | — | Yes |
| joblib | Serialize fitted pipelines | models.registry | Yes | Low | pickle (joblib preferred for numpy arrays) | load test + hash check | Yes |
| pytest | Tests | tests | Yes (dev) | Low | — | — | Yes |
| ruff | Lint + format | dev | Yes (dev) | Low | replaces black/flake8/isort | CI-local | Yes |
| mypy | Static typing | dev | Optional (recommended on `src/`) | Low | — | — | Yes |
| pre-commit | Hook runner | dev | Optional | Low | — | — | Yes |
| pip-audit | Dependency vulnerability check | dev | Yes (dev) | Low | — | run in release check | Yes |
| PostgreSQL / SQLAlchemy | Persistence | — | **No (v1)** | High | File manifests suffice | — | — |
| imbalanced-learn | Resampling | — | **No** (D: no resampling) | — | — | — | — |
| MLflow | Experiment tracking | — | Optional P3 | Medium | JSON run records suffice | — | — |
| Docker | Packaging | — | Optional P3 | Medium | venv suffices | — | — |

Exact versions are pinned in T-1.1 after checking compatibility on the reference machine; the chosen versions are recorded in [19_CONFIGURATION_AND_SETUP.md](19_CONFIGURATION_AND_SETUP.md).
