# 01 · Product Requirements Document (PRD)

> **Authority:** product vision, personas, journeys, functional (FR) and non-functional (NFR) requirements, success metrics. Acceptance criteria are consolidated in [23_ACCEPTANCE_CRITERIA.md](23_ACCEPTANCE_CRITERIA.md) with a traceability matrix. Target and data facts: [02](02_DATASET_RESEARCH.md).

---

## 1. Product vision

Show, in one coherent and polished application, what a **responsible** machine-learning project looks like end to end: governed data, validated pipelines, honest evaluation, calibrated probabilities, separate reliability checks, explanations that do not overclaim, constrained What-If analysis and strict medical-safety wording — using a large, public, well-documented health survey.

## 2. Problem statement

Student ML health projects commonly train a classifier on a small or poorly documented "heart disease" dataset, report accuracy, and wrap it in a form that outputs "risk". This hides leakage, miscalibration, unclear targets, population mismatch and unsafe claims. HeartGuard addresses this by making each of those concerns visible, tested and documented, while remaining achievable for a small student team on a laptop.

## 3. Personas

| Persona | Goal | Needs |
|---|---|---|
| **Student demonstrator** | Present the project confidently | Reliable demo profiles, clear narrative, no crashes |
| **Faculty evaluator** | Judge methodology | Provenance, counts, split design, calibration, limitations, reproducibility |
| **Developer** | Understand and extend the code | Contracts, docs, tests, setup guide |
| **Researcher** | Inspect pipeline choices | Experiment records, model card, data-quality report |
| **Exploring user** | Try the tool | Plain language, safety guidance, privacy assurance |

## 4. Goals and non-goals

**Goals:** G1 documented, verified dataset governance; G2 leakage-resistant reproducible modelling; G3 calibration and threshold methodology; G4 separate reliability checks; G5 global + local explanations with safe wording; G6 constrained What-If; G7 curated guidance and safety; G8 polished, accessible India-localised website with a 3D heart; G9 automated tests at every layer; G10 complete documentation and academic report.

**Non-goals:** clinical diagnosis or screening; future-risk prediction (D-01); multi-user accounts; cloud deployment; databases (D-08); LLM-generated advice; real-time monitoring; mobile apps; regulatory compliance claims.

## 5. User journeys

UJ-1 … UJ-4 are specified in [09 §2](09_UI_UX_SPECIFICATION.md).

## 6. Functional requirements

Priorities: **P0** essential · **P1** complete academic demonstration · **P2** optional · **P3** future. Format per requirement: description · benefit · inputs → outputs · dependencies · validation · failure behaviour · tests. Acceptance criteria IDs (AC-…) are defined in [23](23_ACCEPTANCE_CRITERIA.md).

### 6.1 Data pipeline (offline)

**FR-DP-01 Source registration & provenance (P0).** Register each NFHS-5 data file (DHS recode files) with URL, release, retrieval date, size, SHA-256, expected record count. · Benefit: auditable origin. · Inputs: zip, `dataset_sources.yaml` → `SOURCE.json`. · Depends: — · Validation: checksum + record count must match. · Failure: stop with expected vs actual. · Tests: checksum/count mismatch, missing file. · AC-DQ-01.

**FR-DP-02 Column extraction (P0).** Chunked XPT read of schema-listed columns to interim Parquet. · Benefit: fits 16 GB RAM. · Inputs: `SOURCE.json`, schema → Parquet + benchmark record. · Depends: FR-DP-01, schema draft. · Validation: required columns present. · Failure: `SchemaMismatchError`. · Tests: missing column, row count. · AC-DQ-02.

**FR-DP-03 Validation, cleaning & harmonization (P0).** Pandera checks, missing-code mapping, target derivation, BMI scaling, per-year mapping to canonical names, exclusion log with reasons, large-exclusion guard. · Benefit: trustworthy model frame. · Inputs: interim Parquet → processed frame + exclusion log. · Depends: FR-DP-02, Gate B schema. · Failure: stop on blocking check. · Tests: [14 §3](14_TESTING_STRATEGY.md). · AC-DQ-03, AC-DQ-04.

**FR-DP-04 Leakage audit (P0).** Automated L1–L3, L6 plus manual checklist (L4, L7). · Benefit: credible evaluation. · Inputs: feature list, frames → `leakage_audit.json`. · Failure: blocking checks stop pipeline. · Tests: [14 §4](14_TESTING_STRATEGY.md). · AC-DQ-05.

### 6.2 Overview

**FR-OV-01 Project explanation (P0).** Show what HeartGuard is and the exact target sentence. · Depends: OQ-01. · Failure: n/a (static). · Tests: frontend render test. · AC-UI-01.

**FR-OV-02 Can/cannot and not-diagnostic statement (P0).** Two-column list + disclaimer. · Tests: safety + frontend render test. · AC-SF-03.

**FR-OV-03 System status (P0).** Dataset version, model version, calibration assessed, final evaluation date from manifests. · Failure: "Not available" + instruction; never invented. · Tests: integration with/without manifests. · AC-UI-01.

**FR-OV-04 Data and model scope notice (P0).** Risk engine: WHO 2019, South Asia calibration, ages 40–74; ML: NFHS-5 India respondents aged 15–54 (D-28). · Tests: frontend render test. · AC-UI-01.

### 6.3 Data Quality Center

**FR-DQ-01 Data-quality report generation (P0).** Offline JSON + Markdown report ([04 §9](04_DATA_ARCHITECTURE.md)). · Failure: stop if inputs missing. · Tests: report schema validation; counts reconcile. · AC-DQ-06.

**FR-DQ-02 Provenance display (P0).** Sources, checksums, expected vs actual counts. · AC-UI-02.

**FR-DQ-03 Counts and exclusions (P0).** Raw → target-missing → exclusions by reason → retained → splits. · Validation: sums reconcile. · AC-UI-02.

**FR-DQ-04 Profiling views (P1).** Missingness, unexpected codes, distributions, year comparison, weighted/unweighted target. · AC-UI-02.

**FR-DQ-05 Leakage audit and cleaning decisions (P1).** Audit results and rationale table, outlier policy text. · AC-UI-02.

### 6.4 Model Laboratory and training

**FR-ML-01 Reproducible split (P0).** Stratified 70/10/10/10, saved assignments, `split_id`. · Tests: determinism, disjointness, stratification. · AC-ML-01.

**FR-ML-02 Candidate training (P0).** LR, RF, XGBoost + dummy baselines on identical splits and preprocessing contract; tuning per [05 §8](05_ML_METHODOLOGY.md). · Failure: failed candidate marked, others continue. · Tests: smoke fit, determinism. · AC-ML-02.

**FR-ML-03 Experiment records (P0).** Config, features, data version, split, seed, hyperparameters, metrics, duration, calibration config, threshold method, artifact version. · AC-ML-03.

**FR-ML-04 Comparison display (P1).** Table + ROC/PR curves; accuracy beside majority baseline. · AC-UI-03.

**FR-ML-05 Calibration (P0).** Curves before/after; calibrator chosen on validation, fitted on calibration split. · Tests: split usage. · AC-ML-04.

**FR-ML-06 Thresholds (P1).** T_youden, T_sens80, 0.5 on validation with confusion matrices; experimental caveat. · Tests: no test-set access. · AC-ML-05.

**FR-ML-07 Final evaluation (P0; subgroups P1).** Once-only test evaluation with bootstrap CIs, calibration, confusion matrices, subgroup metrics with suppression rule. · Failure: re-run refused. · AC-ML-06.

**FR-ML-08 Held-out-states check, model versions & descriptive data shift (P1).** Evaluation on states withheld from training; registry listing with hash status; women vs men and region distribution comparison; "no live monitoring" statement. · AC-ML-07.

### 6.5 Outcome Assessment

**FR-AS-01 Schema-driven form (P0).** Fields generated from/checked against `feature_schema.yaml`; optional fields with "Prefer not to say". · Tests: schema ↔ contract equality. · AC-AS-01.

**FR-AS-02 Input validation (P0).** Types, ranges, categories, required, cross-field rules ([06 §2](06_RELIABILITY_AND_UNCERTAINTY.md)). · Failure: field errors, no prediction. · AC-AS-02.

**FR-AS-03 Inference via verified artifact (P0).** Registry hash check, same pipeline as evaluation. · Failure: model-unavailable state. · AC-AS-03.

**FR-AS-04 Result presentation (P0).** Probability (model output), base rate, calibration context, reliability checklist, explanation, caveats; no binary label. · AC-AS-04, AC-SF-02.

**FR-AS-05 Demo profiles (P1).** Three fictional profiles valid under the schema. · AC-AS-05.

**FR-AS-06 Session-only handling (P0).** Inputs never persisted/logged; "Clear inputs" with confirmation. · Tests: log capture, file-system write check. · AC-SEC-02.

### 6.6 Reliability

**FR-RL-01 Separate reliability report (P0).** Validity, plausibility, support status, uncertainty-not-available; no composite score. · AC-RL-01.

**FR-RL-02 Plausibility warnings (P1).** Rules from `plausibility_rules.yaml`; never block. · AC-RL-02.

**FR-RL-03 Distribution support and withholding (P0).** Numeric/category/joint support from `reference_profile.json`; `outside_support` withholds. · Failure: missing reference → assessments disabled. · AC-RL-03.

**FR-RL-04 Calibration context (P1).** Observed rate and n for the probability's calibration bin. · AC-RL-04.

**FR-RL-05 Anomaly detector (P2).** Isolation Forest as additional sparse-support reason; firing rate on test reported. · AC-RL-05.

**FR-RL-06 Bootstrap uncertainty (P2).** Ensemble spread with explicit scope statement. · AC-RL-06.

### 6.7 Explainability

**FR-XP-01 Global explanations (P1).** Mean |SHAP| on validation sample; LR vs tree comparison. · AC-XP-01.

**FR-XP-02 Local explanations (P0).** Top-5 aggregated contributions + "others", additivity check, scale note, model version. · Failure: prediction shown with "explanation unavailable". · AC-XP-02.

**FR-XP-03 Explanation wording safety (P0).** Template-only, non-causal. · AC-XP-03.

### 6.8 What-If

**FR-WI-01 Scenario creation with immutable base (P0).** · AC-WI-01.
**FR-WI-02 Intervention mode with achievable directions only (P0).** · AC-WI-02.
**FR-WI-03 Sensitivity mode, visually separate (P1).** · AC-WI-03.
**FR-WI-04 Same model version and pipeline enforced (P0).** · AC-WI-04.
**FR-WI-05 Δ in percentage points with correct formatting (P0).** · AC-WI-05.
**FR-WI-06 Five mandatory disclaimers (P0).** · AC-WI-06.
**FR-WI-07 Technical details: relative change when base ≥ 0.01, pipeline hash (P2).** · AC-WI-07.

Inputs: base `AssessmentInput` (session), changes, mode → `ScenarioResult`. Failure: `ScenarioValidationError` message; no comparison shown. Tests: [14 §8](14_TESTING_STRATEGY.md).

### 6.9 Health guidance and safety

**FR-HG-01 Curated reference store (P0).** Validated YAML with required fields. · AC-HG-01.
**FR-HG-02 Topic cards (P1).** Summaries with organisation, link, dates. · AC-HG-02.
**FR-HG-03 Emergency panel (P0).** Static, configured number, shown regardless of model state. · AC-HG-03.
**FR-HG-04 Guidance independent of model output (P0).** · AC-HG-04.
**FR-HG-05 Reference staleness check (P1).** Test warning when last check > 12 months. · AC-HG-05.
**FR-SF-01 Banned-phrase enforcement (P0).** · AC-SF-01.
**FR-SF-02 No binary verdict / no risk colours (P0).** · AC-SF-02.
**FR-SF-03 Persistent footer disclaimer and attribution (P0).** · AC-SF-03.
**FR-SF-04 Fail-closed behaviour (P0).** No number after any critical failure. · AC-SF-04.

### 6.9a Future-risk engine (D-28, D-29) — see [25](25_FUTURE_RISK_ENGINE.md)

**FR-RK-01 10-year risk (P0).** Compute WHO 2019 South-Asia 10-year risk of MI/stroke from age, sex, smoking, SBP, diabetes, total cholesterol (lab) or BMI (non-lab). · Failure: outside applicability → no number + explanation. · Tests: chart reproduction, monotonicity, units. · AC-RK-01, AC-RK-02.
**FR-RK-02 Heart age (P0).** Age with equal risk on the documented reference profile. · Tests: inverse consistency. · AC-RK-03.
**FR-RK-03 Factor contributions (P0).** Ranked contributions of each factor with the user's values; non-causal-overclaim wording. · AC-RK-04.
**FR-RK-04 What-If in numbers (P0).** Risk before/after (percentage points) and heart age before/after (years) for achievable changes (quit smoking, lower SBP, lower cholesterol, weight). · AC-RK-05.
**FR-RK-05 Coefficient provenance (P0).** Coefficients in config with table/page references, double transcription, checksum test. · AC-RK-01.

### 6.10 Future (P3)

FR-FU-01 NHIS external validation; FR-FU-02 Task B time-to-event study — now delivered as the simulated Indian cohort study (FR-FU-07); FR-FU-03 database-backed evaluation history; FR-FU-04 MLflow tracking and Docker packaging; FR-FU-05 enriched BRFSS 2023 model (P2 if OQ-08 approves); FR-FU-06 LASI Wave 1 (Indian adults 45+) comparison study (P3; a true future-risk model once LASI Wave 2 is released and linked). **FR-FU-07 (P1, D-048):** simulated cohort of 10 lakh Indian adults, visits at years 0/1/5/10, first MI/stroke with competing death and dropout, parameters from published studies ([26](26_SIMULATED_COHORT_RESEARCH.md)); 10-year prediction models (Cox, discrete-time logistic, XGBoost survival) evaluated once with truth recovery and a WHO-engine comparison; one-line simulated-cohort label wherever shown.

## 7. Non-functional requirements

Targets marked **[benchmark]** are set from measurements on the reference machine (Apple Silicon, ~16 GB RAM) and recorded in the plan evidence; they are not guarantees.

| ID | Category | Requirement | Verification |
|---|---|---|---|
| NFR-PERF-01 | Performance | Data build and full training pipeline complete on the reference machine; durations recorded per stage **[benchmark]** | `timing.json` |
| NFR-PERF-02 | Performance | Assessment (validation + inference) and local explanation latency measured over 100 demo requests; target set after first measurement (provisional goal: median ≤ 2 s, excluding first model load) **[benchmark]** | benchmark script |
| NFR-RES-01 | Resources | Peak memory during ingestion and training recorded; must stay below ~12 GB to leave headroom on 16 GB **[benchmark]** | peak RSS logs |
| NFR-REL-01 | Reliability | Any critical failure yields an explicit error state and no probability (fail-closed) | FR-SF-04 tests |
| NFR-REL-02 | Reliability | App starts with missing artifacts/reports and shows correct empty states | UI integration tests |
| NFR-MNT-01 | Maintainability | Ruff clean; functions/files within guideline sizes or justified; no circular imports | ruff + review |
| NFR-MNT-02 | Maintainability | Column names, thresholds, paths only in configs | grep-based test for hard-coded feature names outside schema |
| NFR-REP-01 | Reproducibility | Re-running the pipeline from the same raw files, commit and lock reproduces dataset hash and split IDs exactly and metrics within 1e-6 | reproducibility check task |
| NFR-USE-01 | Usability | UAT-1…UAT-7 pass with ≥ 2 evaluators | UAT report |
| NFR-A11Y-01 | Accessibility | Token contrast ≥ 4.5 : 1 for text, ≥ 3 : 1 for meaning-bearing UI; no colour-only meaning; chart text alternatives | token test + review |
| NFR-SEC-01 | Security | No secrets in repo; artifact hash verification before load; no dynamic unsafe HTML | tests + review |
| NFR-PRV-01 | Privacy | No user input written to disk, logs or network | log capture + fs spy tests |
| NFR-XAI-01 | Explainability | Every displayed probability has an explanation or an explicit "unavailable" state | API + frontend tests |
| NFR-OBS-01 | Observability | Pipelines log stage, counts, durations; app logs events without values | log tests |
| NFR-TST-01 | Testability | Fast suite runs without real data; coverage ≥ 80 % on safety-critical modules | pytest-cov |
| NFR-PORT-01 | Portability | Runs on macOS Apple Silicon (reference); Linux expected but not required; Windows not targeted | setup guide |
| NFR-DOC-01 | Documentation | Docs index links all docs; each decision has one authoritative location; handoff understandable without the conversation | consistency review (T-10.4) |

## 8. Success metrics (not accuracy targets)

1. All Gates A–J passed with recorded evidence.
2. Data-quality report reconciles every record from raw to retained.
3. Final evaluation reports log loss, Brier, ROC-AUC, PR-AUC with CIs and a calibration curve; selection criterion followed as documented.
4. Zero banned-phrase violations; all safety tests pass.
5. UAT tasks completed by evaluators.
6. Reproducibility check succeeds.

## 9. Limitations

See [02 §10](02_DATASET_RESEARCH.md) (data) and [05 §13](05_ML_METHODOLOGY.md) (model).
