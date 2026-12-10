# 13 · Repository Structure

> **Authority:** directory tree, module responsibilities and dependency rules. Revised from the brief's starting point to match the selected dataset and architecture ([03](03_SYSTEM_ARCHITECTURE.md)). Updated at T-10.4 (2026-10-18) to the tree as implemented.

---

## 1. Tree (as implemented)

```text
mini project/  (repository root, package name: heartguard)
├── frontend/                         # Website (P9, D-25) — Vite, ES modules
│   ├── index.html  model.html        # Home (hero video, 3D anatomy journey, check, results) · Model & Data
│   ├── ASSETS.md                     # licences and attribution
│   ├── public/assets/                # heart.glb, skeleton.glb, hero.mp4/.webm, poster, static fallback
│   ├── scripts/check-bundle.mjs      # built bundle loads nothing from other origins
│   ├── src/
│   │   ├── api/client.js             # fetch wrapper for /api/* (JSON only)
│   │   ├── lib/dom.js                # textContent-only DOM helpers
│   │   ├── three/                    # anatomyScene.js, heartMath.js
│   │   ├── scroll/                   # smoothScroll.js (Lenis + ScrollTrigger), timeline.js
│   │   ├── sections/                 # checkForm, result, whatIf, mlCard, guidance, journey, heartSound
│   │   ├── model-page/               # main.js, render.js (Model & Data)
│   │   ├── content/anatomy.json      # part names, one-line functions, source
│   │   └── styles/                   # tokens.css, base.css, home.css, model.css
│   └── tests/                        # Vitest suites + JSON fixtures
├── src/heartguard/
│   ├── cli.py                        # `heartguard` data / train / model / evaluate / report / serve
│   ├── errors.py                     # HeartGuardError hierarchy
│   ├── api/app.py                    # FastAPI: health, schema, risk, scenario, assess, assess/scenario, guidance, reports, static site
│   ├── config/                       # settings.py, datasets.py (sources + feature schema), model_config.py
│   ├── contracts/                    # manifests.py, data_quality.py, ml.py, assessment.py (Pydantic)
│   ├── data/                         # ingestion, validation (pandera), profiling, cleaning, harmonization, leakage_audit, splitting
│   ├── features/preprocessing.py     # ColumnTransformer builder (unfitted)
│   ├── models/                       # metrics, candidates, train, calibration (+ thresholds), build, registry, evaluate
│   ├── reliability/checks.py         # model row, plausibility, support (outside / sparse)
│   ├── explainability/shap_explainer.py
│   ├── simulation/ml_whatif.py       # intervention + sensitivity modes
│   ├── risk/who_cvd.py               # WHO 2019 South Asia 10-year risk, heart age, What-If
│   ├── guidance/                     # references.py, safety.py
│   ├── services/                     # risk_service.py, assessment_service.py, reports.py
│   ├── reporting/                    # data_quality_report.py, model_card.py
│   └── observability/logging_config.py
├── configs/                          # app_config, dataset_sources, feature_schema, model_config, safety,
│                                     # guidance_references, who_cvd_coefficients (.yaml), who_cvd_south_asia_charts.json
├── tools/                            # anatomy_model/ heart_model/ (Blender asset builds), who_cvd/,
│                                     # benchmarks/benchmark.py, reproducibility/check.py
├── data/            (gitignored except README.md)  raw/ interim/ processed/
├── artifacts/       (gitignored)  models/<model_version>/ , models/ACTIVE
├── reports/         data_quality/ experiments/ final_evaluation/ benchmarks/ reproducibility/ uat/
│                    academic_report.md   (JSON gitignored; Markdown summaries committed)
├── logs/            (gitignored)
├── tests/           unit/ data/ models/ assessment/ risk/ safety/ api/ security/ integration/
├── docs/                             # this documentation package
├── .agylite/                         # AgyLite project state (plan index, decisions)
├── GATES.md  .env.example  .gitignore  .pre-commit-config.yaml  pyproject.toml  requirements*.txt  README.md
```

Differences from the original proposal: `models/inference.py`, `thresholds.py`, `scenario_service.py` and the split reliability modules were folded into `services/assessment_service.py`, `models/calibration.py` and `reliability/checks.py` (fewer, cohesive modules); `risk/` was added for the WHO engine (D-28); `reliability/anomaly.py` (optional) was not built.

Changes from the brief's draft and why:
- `src/heartguard/` package (src layout) instead of `src/data`, `src/models`… — avoids import collisions with generic names and makes the package installable.
- `observability/` instead of `logging/` — a package named `logging` shadows the standard library.
- `database/` removed (D-08); `contracts/`, `errors.py`, `registry.py`, `splitting.py`, `reporting/` added for explicit contracts.
- `drift_detection.py`/`uncertainty.py` replaced by `distribution.py`; per-prediction uncertainty is not in v1 (D-15).
- `guidance/rules.py` removed — guidance is static content, not rule-generated (D-18).
- Streamlit `app/` replaced by `frontend/` website + `heartguard.api` FastAPI layer (D-25, owner request for a scroll-driven 3D heart).

## 2. Responsibilities and boundaries

| Path | Purpose | Inputs | Outputs | Depends on | Must not contain |
|---|---|---|---|---|---|
| `frontend/` | Website UI only | JSON from `/api/*` | rendered sections, 3D scene | npm packages, API | business rules, model logic, storage of inputs (no localStorage of answers), `innerHTML` with dynamic data, runtime CDN calls |
| `heartguard.api` | Thin HTTP layer | JSON | JSON | services, contracts | business logic, request-body logging |
| `heartguard.services` | Use-case orchestration | contracts | contracts | reliability, models.registry, explainability, simulation, risk, guidance, reporting | FastAPI/HTTP imports |
| `heartguard.contracts` | Typed data contracts | — | Pydantic models | config (for schema-driven enums) | I/O |
| `heartguard.data` | Offline data pipeline | raw files, configs | interim/processed Parquet, reports data | config, contracts | model code, web code |
| `heartguard.features` | Preprocessor construction | feature schema | unfitted transformer | config | fitting logic tied to data splits |
| `heartguard.models` | Training, calibration, evaluation, registry, inference | processed data, configs | artifacts, reports | features, contracts | web code, raw data access |
| `heartguard.reliability` | Validity, plausibility, support | AssessmentInput, reference profile | reports | contracts, config | model fitting |
| `heartguard.explainability` | SHAP | LoadedModel, frames | explanations | models.registry | causal wording |
| `heartguard.simulation` | Scenario engine | base input, changes | ScenarioResult | services.assessment_service (via interface), contracts | state mutation of base |
| `heartguard.guidance` | Curated content + safety copy | YAML | references/messages | config | generated advice |
| `heartguard.reporting` | Build JSON/MD reports & model card | pipeline outputs | reports | contracts | recomputation in UI |
| `configs/` | All tunables and copy that may change | — | — | — | secrets |
| `tests/` | All tests | fixtures | results | package | real survey extracts (except `requires_data` tests reading local `data/`) |

## 3. Dependency rules (enforced by review; optional `import-linter` in P2)

```mermaid
flowchart TB
  frontend -->|HTTP JSON| api --> services
  services --> reliability & models_registry & explainability & simulation & risk & guidance & reporting
  simulation --> services_assessment[services.assessment_service interface]
  models_registry[models.registry] --> models
  explainability --> models_registry
  reliability --> contracts
  models --> features --> config
  data --> config
  contracts --> config
```

- Lower layers never import `app` or `services`.
- Only `models.registry` calls `joblib.load`.
- Only `models.evaluate.final_evaluation` reads test-split rows.

## 4. Artifact locations

| Artifact | Path |
|---|---|
| Fitted pipeline + calibrator (one `CalibratedModel`) | `artifacts/models/<v>/model.joblib` |
| Manifest | `artifacts/models/<v>/manifest.json` |
| Reference profile (reliability) | `artifacts/models/<v>/reference_profile.json` |
| SHAP background + global summary | `artifacts/models/<v>/shap_background.npy`, `shap_global.json` |
| Active pointer | `artifacts/models/ACTIVE` |

## 5. Optional components

`reliability/anomaly.py` (P2), bootstrap uncertainty (P2), dark theme (P2), MLflow tracking (P3), Docker (P3), NHIS external validation (P3), Task B research notebook/module (P3). None are on the essential execution path.
