# 17 · Task Backlog

> Detailed specification of every task in [16_IMPLEMENTATION_PLAN.md](16_IMPLEMENTATION_PLAN.md). **No status column here** — status lives only in the plan (D-22). Dependencies are repeated for convenience; if they ever differ, the plan wins.
> Priority: P0 essential · P1 complete demo · P2 optional · P3 future. Complexity: S (≤ ½ day), M (1–2 days), L (3–5 days) for one student — rough, for ordering only.

---

## P0 · Project definition and documentation

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-0.1 | P0 | — | Run AgyLite doctor, init project state, route request, record product goal | `.agylite/` | — | `agylite project status` shows project; route JSON recorded | — | S |
| T-0.2 | P0 | T-0.1 | Research candidate datasets from official sources; verify counts/targets; recommend strategy | `docs/02_DATASET_RESEARCH.md` | — | Every candidate has verified/secondary/not-verified labels; 500k evaluated honestly | Missed candidate | M |
| T-0.3 | P0 | T-0.2 | Write PRD, master spec, architecture, data, ML, reliability, XAI/What-If, design, UI/UX, DB, security, code standards, repo structure | `docs/00–13` | — | Each doc covers spec §25 items; decisions referenced by ID | Scope creep | L |
| T-0.4 | P0 | T-0.3 | Write testing, safety, plan, backlog, risks, setup, MLOps, model card, decisions, acceptance, handoff | `docs/14–24` | — | Plan dependency-aware; traceability matrix complete | — | L |
| T-0.5 | P0 | T-0.4 | Cross-check all docs for contradictions, unsupported claims, duplicates, broken links | `docs/24_FINAL_HANDOFF.md §consistency` | link check | Findings fixed or listed | Missed inconsistency | S |
| T-0.6 | P0 | T-0.5 | Owner/supervisor review; decide OQ-01, OQ-02; explicit authorisation to implement | evidence note | — | Written approval stored as evidence | Delay | S |

## P1 · Environment and repository foundation

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-1.1 | P0 | T-0.6 | Create venv with Python 3.11; install candidate versions; verify imports of xgboost, shap, fastapi, pyarrow on Apple Silicon; check Node.js LTS + npm; resolve OpenMP need; check licences; pin | `requirements.txt`, `requirements-dev.txt`, `docs/19 §8` | import smoke script | All mandatory libs import; versions + licences recorded | Wheel incompatibility → choose other versions | S |
| T-1.2 | P0 | T-1.1 | `git init`; `pyproject.toml` (package `heartwise`, ruff/pytest config, CLI entry point); `.gitignore` (data, artifacts, logs, .env, mlruns); `.env.example`; `data/README.md` | root files | `ruff check` | `pip install -e .` works; ignored paths verified with `git check-ignore` | Accidental data commit | S |
| T-1.3 | P0 | T-1.2 | `heartwise.config.settings` (Pydantic + YAML), `heartwise.errors`, `heartwise.observability.logging_config` with redaction filter | `src/heartwise/config/`, `errors.py`, `observability/` | unit: invalid config, env override; privacy: dict payload redacted | Clear failure messages; redaction test passes | Over-engineering settings | M |
| T-1.4 | P0 | T-1.2 | pytest markers, `conftest.py` synthetic fixture generator (schema-shaped, labelled synthetic), coverage config, optional pre-commit | `tests/conftest.py`, `pyproject.toml` | meta: fixtures validate against draft schema | Fast suite runs green | Fixture drift from real schema (mitigated by schema-driven fixtures) | S |

## P2 · Data acquisition and provenance — NFHS-5 India (Gate A)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-2.0 | P0 | T-0.6 | **Owner action:** create a DHS Program account, describe the academic project, request India Standard DHS 2019–21 (NFHS-5) | evidence (approval email) | — | Approval received | Delay/refusal (R-26) | S |
| T-2.1 | P0 | T-2.0 | Record DHS terms (no redistribution, citation, no re-identification) and citation text | `configs/dataset_sources.yaml`, provenance notes | — | Terms recorded | Restrictive terms | S |
| T-2.2 | P0 | T-2.1 | From NFHS-5 recode manuals/questionnaires: exact heart-disease item and codes; BP readings, glucose, height/weight; tobacco (smoked, smokeless); alcohol; diabetes/hypertension history; weights, clusters, strata; women vs men differences → schema v0 | `configs/feature_schema.yaml` (v0), `docs/04 §5` update | schema lint | Every candidate verified or excluded | Item missing in men's file → model separately | M |
| T-2.3 | P0 | T-1.3, T-2.2 | `data.ingestion`: register files, SHA-256, chunked Stata/SAS read of schema columns → Parquet; verify counts against report; key uniqueness; target missingness; benchmark | `src/heartwise/data/ingestion.py`, `cli.py` | provenance, extraction, `requires_data` counts | AC-DQ-01, AC-DQ-02 | Memory | M |
| T-2.4 | P0 | T-2.3 | Counts table with usable labelled count; all usable records used (D-045) | `reports/data_quality/gate_a.md` | — | Gate A record | — | S |

## P3 · Data validation, cleaning, harmonization and quality (Gate B)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-3.1 | P0 | T-2.4 | Pandera `RawExtractSchema`, `HarmonizedSchema`, `ModelFrameSchema` generated from feature schema | `data/validation.py` | data tests [14 §3](14_TESTING_STRATEGY.md) | Positive + negative test per check | Schema/config duplication | M |
| T-3.2 | P0 | T-3.1 | Cleaning (missing codes, target derivation, BMI, exclusion log, >5 % guard) and harmonization (per-year maps); finalise schema v1 after OQ-04/05/09 decisions | `data/cleaning.py`, `data/harmonization.py`, `configs/feature_schema.yaml` v1 | data tests incl. "identical rows kept" | AC-DQ-03, AC-DQ-04 | Silent row loss | M |
| T-3.3 | P0 | T-3.2 | Automated L1–L3 checks; manual L4/L7 checklist template; output JSON | `data/leakage_audit.py` | leakage tests incl. planted proxy | AC-DQ-05 | False sense of completeness | S |
| T-3.4 | P0 | T-3.2 | Profiling + report builder (JSON + MD) per [04 §9](04_DATA_ARCHITECTURE.md) | `data/profiling.py`, `reporting/data_quality_report.py` | report schema + reconciliation test | AC-DQ-06 | Report too large (summarise) | M |
| T-3.5 | P0 | T-3.3, T-3.4 | Gate B review: schema v1, rules, leakage checklist signed | evidence | `requires_data` full build | Signed checklist | Unresolved OQ-04/05 | S |

## P4 · Splitting and preprocessing (Gate C)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-4.1 | P0 | T-3.5 | Stratified 70/10/10/10 assignment by respondent file × target (+ held-out states set aside); `split_id`; counts | `data/splitting.py` | determinism, disjointness, stratification | AC-ML-01 | — | S |
| T-4.2 | P0 | T-4.1 | `build_preprocessor` from schema (one-hot with "Not reported", BMI impute + indicator ± scaling) | `features/preprocessing.py` | fit-on-train test; feature names out | Leakage tests pass | Unknown-category handling | S |
| T-4.3 | P0 | T-4.2 | Gate C: run leakage suite, record evidence | evidence | leakage suite | Green with `agylite verify` evidence | — | S |

## P5 · Model training and comparison (Gate D)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-5.1 | P0 | T-4.3 | Training framework: candidate registry, experiment record writer, dummy baselines, timing/memory capture | `models/train.py`, `reporting/` | model smoke, record schema | AC-ML-03 | — | M |
| T-5.2 | P0 | T-5.1 | LR with C grid | `models/train.py` config | determinism | Record complete | Convergence warnings (scale, max_iter) | S |
| T-5.3 | P0 | T-5.1 | RF with constrained depth/leaf/max_samples | config | smoke | Record + memory | Memory/time | S |
| T-5.4 | P0 | T-5.1 | XGBoost randomized search on train subsample + early stopping on validation | config | smoke, search record | Search space recorded | Long runtime (budget rule) | M |
| T-5.5 | P0 | T-5.2–T-5.4 | Compare on validation; select by log loss with simplicity tie-break; freeze; re-run to confirm reproducibility | `configs/model_config.yaml` | reproducibility test | AC-ML-02; Gate D | Non-determinism | S |

## P6 · Calibration, thresholds and final evaluation (Gate E)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-6.1 | P0 | T-5.5 | Reliability curves; fit none/sigmoid/isotonic on calibration split; choose on validation | `models/calibration.py` | calibration tests | AC-ML-04 | sklearn API differences (verify version) | M |
| T-6.2 | P1 | T-6.1 | T_youden, T_sens80, 0.5 on validation; confusion matrices | `models/thresholds.py` | test-access spy | AC-ML-05 | — | S |
| T-6.3 | P0 | T-6.1 | Registry: write model dir + manifest + hashes; verify before load; ACTIVE pointer; version regex | `models/registry.py`, `contracts/manifests.py` | tamper, traversal, missing file | AC-SEC-03 | — | M |
| T-6.4 | P0 | T-6.2, T-6.3 | Once-only final evaluation; bootstrap CIs; subgroups with suppression; weighted metrics; calibration bins | `models/evaluate.py`, `reporting/evaluation_report.py` | re-run refusal, metric fixtures | AC-ML-06 | Temptation to iterate after seeing test | M |
| T-6.5 | P1 | T-6.4 | Held-out-states check; descriptive women/men and regional shift | `models/evaluate.py` | unit | AC-ML-07 | — | S |
| T-6.6 | P0 | T-6.5 | Generate model card from reports; human review of ✍ sections; Gate E | `reporting/model_card.py`, `reports/final_evaluation/<v>/model_card.md` | template-fill test | Model card numbers traceable to JSON | Hand-edited numbers | S |

## P7 · Inference, reliability, explainability and What-If (Gates F, G, H)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-7.0a | P0 | T-1.3 | Transcribe WHO 2019 lab and non-lab coefficients + baseline survival (two people, diff empty); confirm India's GBD region and chart age range; choose and cite heart-age reference profile | `configs/who_cvd_coefficients.yaml` | checksum | AC-RK-01, AC-RK-03 | Transcription error (R-25) | M |
| T-7.0b | P0 | T-7.0a | `heartwise.risk.who_cvd`: compute_risk, heart_age (bisection), contributions, what_if; mg/dL→mmol/L; applicability checks; reproduce ≥ 20 South-Asia chart cells | `src/heartwise/risk/` | risk-engine tests [14 §5a](14_TESTING_STRATEGY.md) | AC-RK-02, AC-RK-04, AC-RK-05 | Chart mismatch | M |
| T-7.1 | P0 | T-3.5 | `AssessmentInput` and related contracts consistent with schema; field and cross-field validation | `contracts/inputs.py`, `reliability/input_validation.py` | schema-equality, invalid fixtures | AC-AS-01, AC-AS-02 | Schema drift | M |
| T-7.2 | P0 | T-6.3, T-7.1 | `models.inference.predict`; `AssessmentService` (validation → reliability → inference → explanation) fail-closed; privacy-safe logging | `models/inference.py`, `services/assessment_service.py` | fail-closed fixtures, log capture | AC-AS-03, AC-SF-04, AC-SEC-02 | — | M |
| T-7.3 | P0 | T-7.2 | Plausibility rules; reference profile builder (offline) and support checks; withholding; calibration context lookup | `reliability/plausibility.py`, `reliability/distribution.py`, `configs/plausibility_rules.yaml` | reliability tests | AC-RL-01…04; Gate F | Over-flagging ordinary inputs (measure flag rate on validation) | M |
| T-7.4 | P0 | T-7.2 | SHAP explainers per model type; one-hot aggregation; additivity check; global summary offline; latency benchmark | `explainability/shap_analysis.py` | explain tests | AC-XP-01…03; Gate G | SHAP/XGBoost version incompatibility | M |
| T-7.5 | P0 | T-7.3 | Scenario engine (modes, allowed directions, deep copy, version/pipeline check, Δ pp); `ScenarioService` | `simulation/what_if.py`, `services/scenario_service.py` | whatif tests | AC-WI-01…06; Gate H | — | M |
| T-7.6 | P0 | T-7.0b, T-7.4, T-7.5, T-8.3 | FastAPI app (`heartwise.api`): health, schema, risk, assess, scenario, guidance, reports (allow-listed names); 127.0.0.1 binding; CORS allow-list; 16 KB body limit; body-free logging; `heartwise serve` | `src/heartwise/api/`, `cli.py` | api tests (TestClient): status codes, CORS, size limit, log capture | AC-SEC-02, AC-SEC-06 | Logic leaking into routes | M |

## P8 · Health guidance and safety layer (Gate I)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-8.1 | P0 | T-1.4 | `configs/safety.yaml` (banned patterns, disclaimers, exemptions); scanner over UI modules/configs/templates | `configs/safety.yaml`, `tests/safety/` | safety scanner self-tests | AC-SF-01 harness | False positives | S |
| T-8.2 | P0 | T-1.2 | Select reputable pages (CDC/NHLBI/AHA/WHO/national ministry); read each; write summaries; record dates | `configs/guidance_references.yaml` | reference schema + staleness | AC-HG-01 | Paraphrase drifting from source | M |
| T-8.3 | P0 | T-8.1, T-8.2 | `guidance.references` loader, `guidance.safety` messages, emergency panel with configured number (OQ-07), hard-coded fallback | `guidance/`, `configs/app_config.yaml` | safety, unit | AC-HG-03, AC-HG-04, AC-HG-05 | Wrong emergency number | S |
| T-8.4 | P0 | T-8.3 | Gate I: safety suite green; two-person review of guidance/safety copy; supervisor sign-off | evidence | safety | Signed review | — | S |

## P9 · Website: 3D heart, check, result and Model & Data page

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-9.1 | P0 | T-1.4 | Vite project; `tokens.css` (red/white, 08 §2); base components; Lenis + GSAP ScrollTrigger wiring with reduced-motion guard; contrast test | `frontend/` | vitest, contrast | AC-UI-08 | Tooling learning curve | M |
| T-9.2 | P0 | T-9.1 | Record provenance/rights of the owner's reference image (OQ-13); find **one photorealistic, textured heart GLB** with named parts matching that look (PBR maps; candidates BodyParts3D, NIH 3D, CC Sketchfab); compress (Draco/meshopt, KTX2 textures); record licence + attribution | `frontend/public/assets/heart.glb`, `frontend/ASSETS.md` | — | Licence verified; ≤ 8 MB; named parts for all 8 steps | No realistic licensed model with parts → buy/commission or split a licensed model in Blender (record licence) | M |
| T-9.3 | P0 | T-9.2 | One pinned canvas, one heart: hero idle (beat, slow turn, glossy lighting with environment map) → GSAP ScrollTrigger scrubbed timeline opening 8 parts in order with glow + fading labels/leader lines from `content/anatomy.json` → reassembly and shrink into check section; Lenis smooth scroll; reverse on scroll-up; reduced-motion step buttons; no-WebGL reference image + static diagram | `frontend/src/three/`, `frontend/src/scroll/`, `frontend/src/content/anatomy.json` | vitest (timeline order, label sync, reduced motion), manual UAT on reference Mac | AC-UI-01, AC-UI-02, AC-UI-09 | Performance with high-res textures | L |
| T-9.4 | P0 | T-9.1, T-7.6 | Check form rendered from `/api/schema`; India notice; 112 banner; Indian-named demo profiles; error display mirrors 422 responses | `frontend/src/sections/checkForm.js` | vitest, safety | AC-UI-03, AC-UI-10, AC-AS-05 | Schema/form drift (form is generated) | M |
| T-9.5 | P0 | T-9.4, T-8.3 | Result card (neutral number, base rate, calibration sentence, check chips), explanation bars, What-If (achievable changes, Δ pp, disclaimers), next-steps + guidance with D-26 nudge | `frontend/src/sections/` | vitest, safety, whatif | AC-UI-04–06, AC-AS-04, AC-WI-06 | Overclaiming copy (safety scan) | L |
| T-9.6 | P1 | T-9.1, T-7.6, T-6.6 | Model & Data page: data counts & quality, model comparison, calibration, thresholds, final results with CIs, global SHAP, versions | `frontend/model.html`, `frontend/src/model-page/` | vitest | AC-UI-07, AC-ML-07 | Chart overload | M |
| T-9.7 | P0 | T-9.3, T-9.5, T-9.6 | Production build served by FastAPI static files; check bundle has no external URLs; keyboard/a11y pass | build config | build test | AC-SEC-05, AC-UI-08 | — | S |

## P10 · Integration, UAT, report and release (Gate J)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-10.1 | P0 | T-9.7 | End-to-end fixture pipeline → API → built-site smoke tests with/without artifacts | `tests/integration/` | integration | Suite green | Slow tests (mark `slow`) | M |
| T-10.2 | P1 | T-10.1 | Benchmarks: pipeline stages, assessment latency (100 runs), SHAP, peak memory | `reports/benchmarks/` | benchmark script | NFR-PERF-01/02, NFR-RES-01 recorded | Machine variance | S |
| T-10.3 | P0 | T-10.1 | pip-audit, secrets scan, unsafe-HTML scan, privacy tests | evidence | security | AC-SEC-01…05 | Unfixable advisory (document) | S |
| T-10.4 | P0 | T-10.1 | Update docs to match implementation; re-run consistency review and link check | `docs/` | link check | AC-DOC-01…03 | Doc drift | M |
| T-10.5 | P1 | T-10.1, T-8.4 | UAT-1…7 with ≥ 2 evaluators; whole-app safety read-through | `reports/uat/uat_results.md` | UAT | NFR-USE-01 | Evaluator availability | S |
| T-10.6 | P0 | T-6.6, T-10.5 | Academic evaluation report (methods, results with CIs, limitations, reproducibility) | `reports/academic_report.md` | — | AC-DOC-04 | Overclaiming (safety review) | L |
| T-10.7 | P0 | T-10.2, T-10.3, T-10.4, T-10.6 | Clean clone re-run from raw files; compare hashes/metrics; Gate J | evidence | `requires_data` | NFR-REP-01; Gate J | Non-determinism | M |

## P11 · Optional enhancements

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-11.1 | P3 | T-6.6 | LASI Wave 1 (45+) comparison study — request via IIPS, separate report | `reports/experiments/lasi/` | model | Separate claims | Access approval | L |
| T-11.2 | P2 | T-7.3 | Isolation Forest reason; firing rate on test | `reliability/anomaly.py` | reliability | AC-RL-05 | Over-flagging | S |
| T-11.3 | P2 | T-6.6 | Bootstrap ensemble uncertainty | `reliability/` | reliability | AC-RL-06 | Compute cost | M |
| T-11.4 | P2 | T-9.1 | Dark theme | `frontend/src/styles/tokens.css` | contrast | All tokens pass | — | S |
| T-11.5 | P3 | T-10.7 | NHIS external validation (harmonization study) | separate module/report | model | Documented harmonization | Large effort | L |
| T-11.6 | P3 | T-10.7 | Task B time-to-event study (Framingham teaching or NHANES-LMF) — superseded by P13–P16 (D-048) | separate report | model | Never merged into app claims | Methodology complexity | L |
| T-11.7 | P3 | T-10.7 | MLflow local tracking; Dockerfile | optional files | integration | JSON remains source of truth | — | M |
| T-11.8 | P3 | T-10.7 | Hindi copy for the website (reviewed translation, safety scan) | `frontend/src/content/` | safety | Scan passes on Hindi strings | Translation drift | M |

## P13 · Simulated Indian cohort — research and design (D-048)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-13.1 | P1 | — | Search published Indian / South Asian studies (ICMR-INDIAB, GATS-2, CARRS, PURE, INTERHEART, SRS, stroke reviews, treatment cascades) and record each parameter with source and evidence level | `docs/26_SIMULATED_COHORT_RESEARCH.md` | — | Every row has a source + level | Press figures differ from papers | M |
| T-13.2 | P1 | T-13.1 | Close the gaps in docs/26 §7 from primary papers (SRS nqx, ICMR-INDIAB means/SDs, INTERHEART South Asian ORs, MI:stroke split, statin use, correlations) | `docs/26` | — | No G rows for generator inputs | Paywalled full texts | M |
| T-13.3 | P1 | T-13.2 | Write the data-generating mechanism and `configs/cohort_simulation.yaml` with a `source` per value; Pydantic contract | `configs/cohort_simulation.yaml`, `src/heartwise/config/cohort.py` | unit | Config validates; sources present | Parameter inconsistency | M |
| T-13.4 | P1 | T-13.3 | Owner approves design and assumptions | `docs/22` | — | Decision recorded | — | S |

## P14 · Cohort generator and validation (Gate K)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-14.1 | P1 | T-13.4 | Vectorised, chunked, seeded generator: correlated baseline (age/sex/residence-specific), yearly transitions (BP, lipids, glucose, BMI, habits, treatment), discrete-time hazards for first MI/stroke, non-CVD death, dropout; visit rows at years 0, 1, 5, 10 | `src/heartwise/cohort/generate.py` | unit (determinism, monotone hazards, no events after death/dropout) | Same seed → same hash; peak RSS ≤ 12 GB for 10 lakh | Memory, speed | L |
| T-14.2 | P1 | T-14.1 | Pandera schemas (person-visit, person-outcome) + manifest | `src/heartwise/cohort/validation.py`, `contracts/` | data | Invalid tables rejected | — | S |
| T-14.3 | P1 | T-14.2 | CLI `heartwise cohort generate|validate`; outputs in `data/simulated/` (gitignored) | `cli.py` | unit | Sample run in tests | — | S |
| T-14.4 | P1 | T-14.3 | Validation report vs docs/26 targets with tolerances | `reports/cohort/validation.md` | data | All targets met or explained | Calibration of hazards to targets | M |
| T-14.5 | P1 | T-14.4 | Gate K record | `reports/cohort/gate_k.md` | — | Owner approval | — | S |

## P15 · 10-year prediction models on the cohort (Gate L)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-15.1 | P1 | T-14.5 | Person-level stratified split; survival targets (time to first event, event type, censoring at dropout/death) | `src/heartwise/cohort/splitting.py` | leakage | No person in two splits | Leakage across visits | S |
| T-15.2 | P1 | T-15.1 | Cox PH, discrete-time logistic, XGBoost survival + dummy on identical folds; requires `lifelines` or `scikit-survival` (pinned, pip-audited) | `src/heartwise/cohort/models.py` | model | Reproducible comparison | New dependency | L |
| T-15.3 | P1 | T-15.2 | Selection, 10-year calibration (Aalen–Johansen observed risk), illustrative thresholds | same | calibration | Slope/intercept reported | Competing-risk handling | M |
| T-15.4 | P1 | T-15.1 | Score the WHO 2019 engine on the same test persons | same | model | Head-to-head table | Unit mapping (mg/dL ↔ mmol/L) | S |
| T-15.5 | P1 | T-15.3, T-15.4 | One-time final evaluation incl. truth recovery and Monte Carlo error; SHAP; model card | `reports/cohort/` | model | Test split read once | Overclaiming | M |
| T-15.6 | P1 | T-15.5 | Gate L record | `reports/cohort/gate_l.md` | — | Owner approval | — | S |

## P16 · Cohort results in the report, Model & Data page and API

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-16.1 | P1 | T-15.6 | Model & Data section for the cohort model with the one-line simulated-cohort label (D-048) | `frontend/src/model-page/` | vitest | Label present; renders every report shape | Chart overload | M |
| T-16.2 | P2 | T-15.6 | Allow-listed cohort reports in the API; `/api/cohort/assess` only if OQ-15 = yes | `src/heartwise/api/` | api | Fails closed | Confusion with WHO number | M |
| T-16.3 | P1 | T-15.6 | Academic report + model card sections | `reports/` | link check | AC-DOC-04 | — | M |
| T-16.4 | P1 | T-16.1, T-16.2 | Integration test on a small cohort sample; Gate J re-run | `tests/integration/` | integration | Green | — | S |

## P18 · IoT live vital-sign monitoring and caregiver alerts (Gate M, D-54)

| ID | Pri | Depends | Description | Files | Tests | Acceptance | Risks | Cx |
|---|---|---|---|---|---|---|---|---|
| T-18.1 | P1 | T-10.7, T-17.5 | Device and data-access decision (OQ-16): smartwatch + API, or ESP32 + MAX30102 (+ AD8232); BP cuff | `docs/22` | — | Owner decision recorded | Watch APIs need a phone app; watch BP unreliable | S |
| T-18.2 | P1 | T-18.1 | Design doc: architecture, vitals, thresholds with sources, consent, retention, threat model, DPDP Act 2023 | `docs/28_IOT_LIVE_MONITORING.md`, `configs/iot.yaml` | — | Every threshold sourced | Unsafe thresholds | M |
| T-18.3 | P1 | T-18.2 | Seeded device simulator (normal, exercise, spike, drop, sensor-off, artifact, dropout) and reading contract; `/api/iot/readings` with device-token auth | `src/heartguard/iot/`, `src/heartguard/api/` | unit, api | Bad readings and bad tokens rejected | Spoofed devices | M |
| T-18.4 | P1 | T-18.3 | Consent-gated time-series storage (SQLite), encrypted fields, retention, delete-my-data | `src/heartguard/iot/storage.py` | unit, privacy | Nothing stored without consent | Health-data leak | M |
| T-18.5 | P1 | T-18.1, T-18.3 | ESP32 firmware or smartwatch connector; BP cuff reader | `firmware/`, `src/heartguard/iot/connectors/` | manual | Real 30-minute session ingested | Hardware delays, Wi-Fi drops | L |
| T-18.6 | P1 | T-18.3 | Alert engine: sustained thresholds, debounce, artifact/sensor-off checks, personal baseline, cancel window, escalation; optional anomaly flag | `src/heartguard/iot/alerts.py` | unit, safety | Expected result for every simulator scenario | False alarms; missed alerts | L |
| T-18.7 | P1 | T-18.6 | Caregiver notifications (Telegram bot, email; SMS optional), opt-in, rate limit | `src/heartguard/iot/notify.py` | unit, privacy | Test caregiver receives alert with 112 guidance | Bot token leak; spam | M |
| T-18.8 | P1 | T-18.4, T-18.6 | Live monitor page: WebSocket stream, charts, device status, alert history, caregiver settings | `frontend/` | vitest | Live updates from simulator | Battery/CPU on phones | M |
| T-18.9 | P2 | T-18.4 | 7-day mean SBP offered to the WHO engine after user confirmation | `src/heartguard/risk/`, `frontend/` | risk | Minimum readings enforced; HR never used | Single noisy reading changes risk | S |
| T-18.10 | P1 | T-18.5, T-18.7, T-18.8 | Validation vs reference devices (RMSE, bias), alert latency, false-alarm rate | `reports/iot/` | benchmark | Measured numbers only | Small test group | M |
| T-18.11 | P1 | T-18.9, T-18.10 | Gate M: security/privacy tests, docs, academic report and IEEE paper sections | `reports/`, `docs/` | security, safety | Owner approval | Overclaiming | S |
