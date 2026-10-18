# 16 · Implementation Plan — HEARTWISE

The **one living plan** for this project (D-22). Task **status lives only here**; task detail (description, files, tests, risks, complexity, full acceptance) lives in [17_TASK_BACKLOG.md](17_TASK_BACKLOG.md). AgyLite indexes this file (`.agylite/plan-index.yaml`); update statuses with `agylite plan set-status <T-x.y> <STATUS> [--evidence <file>]` and add work with `agylite plan reconcile "<request>"` — never create separate mini-plans.

Statuses (AgyLite §25): NOT_STARTED · PLANNED · IN_PROGRESS · PARTIALLY_COMPLETE · BLOCKED · READY_FOR_VERIFICATION · VERIFIED · COMPLETED · INTENTIONALLY_DEFERRED. A task or phase is never VERIFIED/COMPLETED because its code or document merely exists — evidence (tests, reports, sign-off) is required.

**Scope boundary:** the documentation phase (P0) ends with owner review. Implementation (P1+) starts only after the project owner explicitly authorises it.

## Phase dependency graph

```mermaid
flowchart LR
  P0[P0 Definition & docs] --> P1[P1 Foundation]
  P1 --> P2[P2 Data acquisition<br/>Gate A]
  P2 --> P3[P3 Data validation & quality<br/>Gate B]
  P3 --> P4[P4 Splits & preprocessing<br/>Gate C]
  P4 --> P5[P5 Training & comparison<br/>Gate D]
  P5 --> P6[P6 Calibration & final eval<br/>Gate E]
  P6 --> P7[P7 Inference, reliability,<br/>XAI, What-If — Gates F/G/H]
  P3 -->|feature schema| P7
  P1 --> P8[P8 Guidance & safety<br/>Gate I]
  P7 --> P9[P9 Website: 3D heart,<br/>check & Model page]
  P8 --> P9
  P1 -->|T-9.1–T-9.3 3D/shell| P9
  P9 --> P10[P10 Integration, UAT,<br/>report — Gate J]
  P10 --> P11[P11 Optional enhancements]
  P9 --> P12[P12 Realistic anatomy redesign]
  P13[P13 Cohort research & design<br/>Gate K] --> P14[P14 Cohort generator<br/>& validation — Gate K]
  P14 --> P15[P15 10-year prediction models<br/>Gate L]
  P15 --> P16[P16 Cohort results in report,<br/>Model & Data, API]
  P10 -.->|independent| P13
```

**Critical path:** P1 → P2 → P3 → P4 → P5 → P6 → P7 → P9 → P10. **Second track (D-048):** P13 → P14 → P15 → P16, independent of the remaining human steps in P7–P10.
**Parallelisable:** P8 (guidance/safety curation) alongside P2–P7; T-7.0a/T-7.0b (WHO risk engine — needs no dataset) right after P1; T-9.1–T-9.3 (website shell, 3D heart, anatomy — no model needed) after P1; T-1.4 alongside T-1.3; RF/LR/XGBoost tasks (T-5.2–T-5.4) in parallel after T-5.1.
**Cannot start before dataset selection (Gate A/B):** final feature schema, input form, plausibility rules, What-If feature set, imbalance handling, UI copy that names features or counts.

## Gates

| Gate | Condition | Closing task |
|---|---|---|
| A | Dataset sources, terms, counts and target verified; all usable labelled records counted and used (D-045) | T-2.4 |
| B | Feature schema v1 and data-quality rules approved; leakage audit signed | T-3.5 |
| C | Leakage-resistant split and preprocessing validated by tests | T-4.3 |
| D | Model comparison reproducible on identical splits | T-5.5 |
| E | Calibration, thresholds and final evaluation documented; model card generated | T-6.6 |
| F | Input reliability behaviour tested | T-7.3 |
| G | Explanation output validated | T-7.4 |
| H | What-If behaviour validated | T-7.5 |
| I | Safety requirements tested and reviewed | T-8.4 |
| J | Full application passes integration tests, UAT and reproducibility check | T-10.7 |
| R | WHO risk engine reproduces published South-Asia charts; coefficients double-checked | T-7.0b |
| K | Simulated cohort parameters frozen with sources (docs/26) and the generated cohort matches published targets within tolerance | T-14.5 |
| L | 10-year prediction models evaluated once on the cohort's test split, truth recovery and WHO comparison reported | T-15.6 |

## Milestones

| Milestone | Reached when |
|---|---|
| M0 Documentation approved | T-0.6 VERIFIED |
| M1 Verified dataset | Gate B passed |
| M2 Selected, calibrated, evaluated model | Gate E passed |
| M3 Feature-complete app | P9 tasks VERIFIED |
| M4 Submission-ready | Gate J passed |
| M5 Future-risk ML demonstrated | Gate L passed and P16 VERIFIED |

## Definition of done (every task)

Acceptance criteria in [17](17_TASK_BACKLOG.md) met · required tests written and passing (`agylite verify` evidence) · no placeholders or deferred remainder · docs/configs updated · review checklist ([12 §9](12_CODE_STYLE_AND_ENGINEERING_STANDARDS.md)) completed · status set with evidence.

## Who runs what (D-33, owner, 2026-10-12)

| Work | Done by |
|---|---|
| Code, configs, synthetic-fixture tests, `agylite verify` evidence | Implementer (Claude) |
| DHS registration, data request and download (T-2.0) | Owner |
| **Real model runs** — training, tuning, calibration, threshold and final-evaluation runs on NFHS-5 (P5, P6) | **Owner**, using the exact command block the implementer hands over with each task (commands, expected output files, approximate run time) |
| Review of the reports those runs produce; gate records | Implementer drafts, owner approves |
| **Simulated cohort** — generation, training and evaluation runs (P14, P15; D-049) | **Implementer (Claude)**, in the Claude terminal; outputs and reports handed to the owner |

A run-dependent task moves to READY_FOR_VERIFICATION when its code and synthetic tests pass and the commands have been handed over; it becomes VERIFIED only after the owner has run them and the produced reports meet the acceptance criteria.

## Status board (2026-10-18) — everything not yet finished

Phases P0–P9 and P12–P16 are VERIFIED. P8–P10 owner/supervisor sign-offs were recorded by owner attestation on 2026-10-18 (docs/22 §2a). The items below are open. Each says who is blocking it; a status changes only with evidence.

**Resume here (updated 2026-10-18, end of session):**

**State:** every phase is done and approved except **one item: J8 / T-10.7, the clean-clone reproducibility re-run** (P10 stays IN_PROGRESS only for this). P11 optional extras were declined by the owner (INTENTIONALLY_DEFERRED). GATES.md: 38 of 39 met.

**Code:** committed and pushed to <https://github.com/Vikhyath-thelazycoder/HeartWise> (branch `main`; the repository is public). Survey data, models, logs and generated JSON stay local by `.gitignore` (DHS terms).

**The only remaining task — J8 (owner runs it; NFHS-5 training is the owner's per D-033):**
1. `git clone https://github.com/Vikhyath-thelazycoder/HeartWise.git heartwise-check && cd heartwise-check`
2. `python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt -r requirements-dev.txt && pip install -e . --no-deps`
3. Copy the three DHS archives in and run the NFHS-5 pipeline exactly as in [reports/academic_report.md §6](../reports/academic_report.md):
   - `heartwise data register` (×3: `nfhs5_women_ir`, `nfhs5_men_mr`, `nfhs5_household_pr`)
   - `extract → clean → report data-quality → split → train run/select/verify → model build → evaluate final → report model-card`
4. `python tools/reproducibility/check.py compare --baseline <original project>/reports/reproducibility/baseline.json`. The baseline is not in git, so use the copy in the original folder.
5. **Pass rule (NFR-REP-01):** identical hashes, split ID and counts, and metrics within 1e-6. On pass: tick J8 in GATES.md, set T-10.7 and P10 to VERIFIED, and write `reports/reproducibility/result.md`. On mismatch: investigate the difference and do not tick. If the owner chooses to skip it, record T-10.7 as INTENTIONALLY_DEFERRED with the owner's words in docs/22.

**Already done (details in the sections and reports linked):**
- P0–P9: documentation, data (NFHS-5), cleaning, models, calibration, inference, safety, website. P7 Gate R3 heart-age reference is the Framingham profile (D'Agostino 2008).
- P8–P10 owner/supervisor sign-offs (T-8.2, T-8.4/S2, T-9.5/9.6/9.8/W4, T-10.5/J7, T-10.6) were recorded by **owner attestation** without per-person UAT records ([22 §2a](22_DECISIONS_AND_OPEN_QUESTIONS.md), [reports/uat/uat_results.md](../reports/uat/uat_results.md)).
- P12: anatomy redesign.
- P13–P16: simulated 10-lakh Indian cohort.
  - Research and sources: [26](26_SIMULATED_COHORT_RESEARCH.md), [27](27_REFERENCES.md).
  - Gate K: validation 63 pass, 10 explained, 0 fail.
  - Gate L: Cox 10-year model, C 0.777, O/E 1.006, error vs true risk 1.0 point; better than WHO 2019 on the same people.
  - Landmark models from the year-1 and year-5 visits.
  - Model & Data page section, `cohort-*` API reports, academic report v2.
- Owner rules in force: cohort size and men:women ratio are config, not code (D-050); all datasets merge into one table with a source tag (D-051); Home shows only the person's own heart and the cohort never appears there (D-052, OQ-15); correlations use option (a) (D-053).

**Practical notes:** run the site with `.venv/bin/heartwise serve` (a conda `(base)` shell has no `heartwise` on PATH). Cohort commands are in [19 §5](19_CONFIGURATION_AND_SETUP.md).

| Item | Status | What is left | Who |
|---|---|---|---|
| T-10.7 (Gate J) | IN_PROGRESS | Clean-clone re-run and `tools/reproducibility/check.py compare`. The code was committed 2026-10-18 (`93b3f45`); the owner re-runs the NFHS-5 pipeline in a fresh clone (D-033) | Owner |
| P11 (T-11.1–T-11.8) | INTENTIONALLY_DEFERRED | Owner declined the optional extras on 2026-10-18 | — |

## P0 · Project definition and documentation
Status: VERIFIED · Depends: — · Paths: docs/, .agylite/ · Flags: testing · Evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md
Objective: Establish the project definition, dataset strategy, architecture and plan as a consistent documentation package; stop for owner review.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-0.1 | Initialise AgyLite project state and route request | VERIFIED | — | engineering/planning | — | — | — | state.yaml exists; route recorded; product-goal answered |
| T-0.2 | Dataset research and recommendation (02) | VERIFIED | T-0.1 | engineering/planning, engineering/ai-systems | — | — | — | Candidates verified or marked; strategy + 500k evaluation documented |
| T-0.3 | Requirements, architecture, data, ML, reliability, XAI, design, DB, security docs (00–13) | VERIFIED | T-0.2 | engineering/architecture, engineering/security, design/design-system | yes | yes | — | Docs complete per spec §25; decisions in 22 |
| T-0.4 | Testing, safety, plan, backlog, risks, setup, MLOps, model card, acceptance, handoff (14–24) | VERIFIED | T-0.3 | testing/strategy, engineering/planning | yes | — | yes | Dependency-aware plan; traceability matrix |
| T-0.5 | Documentation consistency review | VERIFIED | T-0.4 | engineering/documentation | — | — | — | Cross-check log in 24; no contradictions found unresolved |
| T-0.6 | Owner/supervisor review; resolve OQ-01 (title) and OQ-02 (500k rule); authorise implementation | VERIFIED | T-0.5 | engineering/planning | — | — | — | Written approval recorded as evidence |

## P1 · Environment and repository foundation
Status: VERIFIED · Depends: P0 · Paths: pyproject.toml, requirements*.txt, src/heartwise/config, src/heartwise/observability, tests/ · Flags: testing, security · Evidence: .agylite/evidence/20261011T182604559707Z.json
Objective: A reproducible, tested Python project skeleton with configuration, errors and privacy-safe logging.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-1.1 | Verify Python 3.11 + library wheels on reference Mac; pin versions; licence check | VERIFIED | T-0.6 | engineering/implementation | yes | — | install smoke | Versions recorded in 19 §8; xgboost/shap import OK |
| T-1.2 | Repository skeleton: git init, pyproject, lock files, .gitignore, .env.example, data/README | VERIFIED | T-1.1 | engineering/implementation | yes | — | ruff | Data/artifacts ignored; package installs |
| T-1.3 | Config loader, error hierarchy, logging with redaction filter | VERIFIED | T-1.2 | engineering/implementation, engineering/security | yes | — | unit, privacy | Invalid config fails clearly; logs never contain values |
| T-1.4 | Test harness: markers, synthetic fixtures, coverage, optional pre-commit | VERIFIED | T-1.2 | testing/strategy | — | — | unit | `pytest -m "not requires_data"` runs green |

## P2 · Data acquisition and provenance — NFHS-5 India (Gate A)
Status: VERIFIED · Depends: P1 · Paths: src/heartwise/data/ingestion.py, configs/dataset_sources.yaml, configs/feature_schema.yaml · Flags: testing, security · Evidence: reports/data_quality/gate_a.md
Objective: Approved, verified local copies of NFHS-5 women's and men's data with provenance, measured counts and a draft feature schema.
Data source (D-34): NFHS-5 (2019–21) — the newest Indian survey with released unit-level data. NFHS-6 (2023–24) fact sheets were released on 29 May 2026 but its unit-level data was not available when checked (2026-10-12, OQ-14). Ingestion is driven by `configs/dataset_sources.yaml` and `configs/feature_schema.yaml` so NFHS-6 can be added as a new source when released.
Sequencing: T-2.2 (schema v0 from the public NFHS-5 data dictionary) and the T-2.3 code with synthetic tests proceed while T-2.0 approval is pending; T-2.3's real-data acceptance and T-2.4 wait for the files.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-2.0 | Owner registers at dhsprogram.com and requests NFHS-5 India 2019–21 (OQ-11) | VERIFIED | T-0.6 | engineering/planning | yes | — | — | Approval email stored as evidence |
| T-2.1 | Record DHS terms of use and citation | VERIFIED | T-2.0 | engineering/planning | yes | — | — | Terms recorded in provenance |
| T-2.2 | NFHS-5 documentation review: heart-disease item, BP/glucose/BMI, tobacco, alcohol, history variables, weights/clusters in women's and men's files → feature_schema v0 | VERIFIED | T-0.6 | engineering/ai-systems | — | — | — | Every candidate verified or dropped with reason |
| T-2.3 | Ingestion: register files, checksum, chunked Stata/SAS read, counts, key uniqueness, target missingness, memory benchmark | VERIFIED | T-1.3, T-2.2 | engineering/implementation | yes | — | data, provenance | AC-DQ-01, AC-DQ-02 |
| T-2.4 | Gate A review: counts report; use all usable labelled records (D-045) | VERIFIED | T-2.3 | engineering/planning | — | — | requires_data | Gate A record with evidence |

## P3 · Data validation, cleaning, harmonization and quality (Gate B)
Status: VERIFIED · Depends: P2 · Paths: src/heartwise/data/, src/heartwise/reporting/, reports/data_quality/ · Flags: testing · Evidence: reports/data_quality/gate_b.md
Objective: A validated, harmonized model frame, approved feature schema v1, leakage audit and data-quality report.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-3.1 | Pandera schemas (raw, harmonized, model frame) | VERIFIED | T-2.4 | engineering/implementation | — | — | data | Positive + negative tests per check |
| T-3.2 | Cleaning and harmonization with exclusion log + guard; finalise feature_schema v1 (OQ-04, OQ-05, OQ-09) | VERIFIED | T-3.1 | engineering/implementation, engineering/ai-systems | — | — | data | AC-DQ-03, AC-DQ-04 |
| T-3.3 | Leakage audit (automated + manual checklist) | VERIFIED | T-3.2 | engineering/ai-systems | — | — | leakage | AC-DQ-05 |
| T-3.4 | Profiling and data-quality report (JSON + MD) | VERIFIED | T-3.2 | engineering/implementation | — | — | data | AC-DQ-06 |
| T-3.5 | Gate B review and sign-off | VERIFIED | T-3.3, T-3.4 | engineering/planning | — | — | requires_data | Signed checklist |

## P4 · Splitting and preprocessing (Gate C)
Status: VERIFIED · Depends: P3 · Paths: src/heartwise/data/splitting.py, src/heartwise/features/ · Flags: testing · Evidence: data/processed/split_manifest.json
Objective: Deterministic stratified splits and a train-only preprocessing pipeline, proven leakage-resistant by tests.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-4.1 | Split assignment with split_id and counts | VERIFIED | T-3.5 | engineering/implementation | — | — | unit, leakage | AC-ML-01 |
| T-4.2 | Preprocessor builder; train-only fitting tests | VERIFIED | T-4.1 | engineering/implementation | — | — | leakage | Fit-on-train test passes |
| T-4.3 | Gate C review | VERIFIED | T-4.2 | testing/strategy | — | — | leakage | Leakage suite green with evidence |

## P5 · Model training and comparison (Gate D)
Status: VERIFIED · Depends: P4 · Paths: src/heartwise/models/train.py, reports/experiments/ · Flags: testing · Evidence: reports/experiments/model_comparison.json
Objective: Reproducible comparison of LR, RF and XGBoost (plus dummy baselines) on identical splits; selected model frozen.
Runs (D-33): the owner runs every real training/calibration/evaluation command; the implementer delivers code tested on synthetic fixtures plus a copy-paste command block per task, then reviews the produced reports.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-5.1 | Training framework, experiment records, dummy baselines | VERIFIED | T-4.3 | engineering/implementation | — | — | model | AC-ML-03 |
| T-5.2 | Logistic Regression candidate | VERIFIED | T-5.1 | engineering/ai-systems | — | — | model | Record complete |
| T-5.3 | Random Forest candidate | VERIFIED | T-5.1 | engineering/ai-systems | — | — | model | Record complete; memory logged |
| T-5.4 | XGBoost candidate with randomized search | VERIFIED | T-5.1 | engineering/ai-systems | — | — | model | Search space + budget recorded |
| T-5.5 | Model selection on validation, freeze config, reproducibility re-run (Gate D) | VERIFIED | T-5.2, T-5.3, T-5.4 | engineering/ai-systems | — | — | model | AC-ML-02; re-run matches |

## P6 · Calibration, thresholds and final evaluation (Gate E)
Status: VERIFIED · Depends: P5 · Paths: src/heartwise/models/, artifacts/models/, reports/final_evaluation/ · Flags: testing, security · Evidence: reports/final_evaluation/model_card.md
Objective: Calibrated, versioned, hash-verified model with once-only final evaluation, held-out-states check and model card.
Runs (D-33): the owner runs every real training/calibration/evaluation command; the implementer delivers code tested on synthetic fixtures plus a copy-paste command block per task, then reviews the produced reports.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-6.1 | Calibration assessment and calibrator selection | VERIFIED | T-5.5 | engineering/ai-systems | — | — | calibration | AC-ML-04 |
| T-6.2 | Threshold reporting (validation) | VERIFIED | T-6.1 | engineering/ai-systems | — | — | leakage | AC-ML-05 |
| T-6.3 | Artifact registry: manifest, hashes, ACTIVE pointer, verified loading | VERIFIED | T-6.1 | engineering/implementation, engineering/security | yes | — | model, security | AC-SEC-03 |
| T-6.4 | Final evaluation: bootstrap CIs, subgroups, weighted metrics | VERIFIED | T-6.2, T-6.3 | engineering/ai-systems | — | — | model | AC-ML-06 |
| T-6.5 | Held-out-states check and descriptive shift | VERIFIED | T-6.4 | engineering/ai-systems | — | — | model | AC-ML-07 |
| T-6.6 | Model card generation and Gate E review | VERIFIED | T-6.5 | engineering/documentation | — | — | — | Model card from reports only |

## P7 · Inference, reliability, explainability and What-If (Gates F, G, H)
Status: VERIFIED · Depends: P6 · Paths: src/heartwise/contracts/, src/heartwise/reliability/, src/heartwise/explainability/, src/heartwise/simulation/, src/heartwise/services/ · Flags: testing, security · Evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)
Objective: Typed services that validate input, predict with verified artifacts, report reliability, explain, and run constrained scenarios.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-7.0a | Transcribe WHO 2019 coefficients (double entry), confirm India → South Asia mapping, chart age range, heart-age reference (OQ-12) — Gate R part 1 | VERIFIED | T-1.3 | engineering/ai-systems | — | — | risk | AC-RK-01, AC-RK-03 |
| T-7.0b | Risk engine `heartwise.risk.who_cvd`: 10-year risk, heart age, contributions, What-If; reproduce ≥ 20 chart cells — Gate R | VERIFIED | T-7.0a | engineering/implementation | — | — | risk | AC-RK-02, AC-RK-04, AC-RK-05 |
| T-7.1 | Contracts from feature schema + input validation | VERIFIED | T-3.5 | engineering/implementation | yes | — | unit | AC-AS-01, AC-AS-02 |
| T-7.2 | Inference service and AssessmentService (fail-closed, privacy-safe) | VERIFIED | T-6.3, T-7.1 | engineering/implementation | yes | — | unit, privacy | AC-AS-03, AC-SF-04 |
| T-7.3 | Plausibility and distribution support (reference profile) — Gate F | VERIFIED | T-7.2 | engineering/ai-systems | — | — | reliability | AC-RL-01…04 |
| T-7.4 | SHAP global/local with benchmark — Gate G | VERIFIED | T-7.2 | engineering/ai-systems | — | — | explain | AC-XP-01…03 |
| T-7.5 | What-If engine and ScenarioService — Gate H | VERIFIED | T-7.3 | engineering/implementation | — | — | whatif | AC-WI-01…06 |
| T-7.6 | FastAPI layer: /api/health, schema, risk, assess, scenario, guidance, reports; CORS allow-list, body limit, no body logging; `heartwise serve` | VERIFIED | T-7.0b, T-7.4, T-7.5, T-8.3 | engineering/backend, engineering/security | yes | — | api, security | AC-SEC-02, AC-SEC-06 |

## P8 · Health guidance and safety layer (Gate I)
Status: VERIFIED · Depends: P1 · Paths: src/heartwise/guidance/, configs/guidance_references.yaml, configs/safety.yaml · Flags: testing · Evidence: all tasks verified 2026-10-18 (owner attestation)
Objective: Verified curated guidance, emergency messaging and automated safety checks.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-8.1 | safety.yaml (banned phrases, disclaimers) + safety test harness | VERIFIED | T-1.4 | testing/strategy | — | — | safety | AC-SF-01 harness runs |
| T-8.2 | Curate and verify guidance references (open each page, record dates) | VERIFIED | T-1.2 | engineering/documentation | — | — | safety | AC-HG-01 |
| T-8.3 | Emergency panel + guidance service (OQ-07) | VERIFIED | T-8.1, T-8.2 | engineering/implementation | — | yes | safety | AC-HG-03, AC-HG-04, AC-HG-05 |
| T-8.4 | Gate I: safety suite green + two-person review of guidance/safety copy + supervisor sign-off (whole-app read-through repeats in T-10.5) | VERIFIED | T-8.3 | engineering/review | — | — | safety | Signed review |

## P9 · Website: 3D heart, check, result and Model & Data page
Status: VERIFIED · Depends: P7, P8 · Paths: frontend/ · Flags: testing, design, security · Evidence: all tasks verified 2026-10-18 (owner attestation)
Objective: Red/white two-page website (D-25, D-27): scroll-driven 3D heart and anatomy dissection, the check form, result, What-If and guidance on Home; all technical metrics on Model & Data.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-9.1 | Vite project, red/white tokens, base components, Lenis + GSAP wiring with reduced-motion guard, contrast test | VERIFIED | T-1.4 | design/design-system, design/frontend | yes | yes | vitest | AC-UI-08 |
| T-9.2 | Select and licence-check one photorealistic textured heart GLB with named parts (look target: owner reference image); compress; record in ASSETS.md; record reference-image provenance (OQ-13) | VERIFIED | T-9.1 | design/design-direction | yes | yes | — | Licence + attribution recorded; budget met |
| T-9.3 | Continuous 3D scroll scene: hero heart (beat, idle turn) → scroll-scrubbed opening part by part with fading labels → reassembly; Lenis + GSAP ScrollTrigger; reduced-motion and no-WebGL fallbacks | VERIFIED | T-9.2 | design/frontend, design/motion | — | yes | vitest, manual UAT | AC-UI-01, AC-UI-02, AC-UI-09 |
| T-9.4 | Check form from `/api/schema`, India notice, 112 banner, demo profiles, client validation mirroring API errors | VERIFIED | T-9.1, T-7.6 | design/ux | yes | yes | vitest, safety | AC-UI-03, AC-UI-10, AC-AS-05 |
| T-9.5 | Result, explanation, What-If and next-steps/guidance sections | VERIFIED | T-9.4, T-8.3 | design/ux | yes | yes | vitest, safety, whatif | AC-UI-04, AC-UI-05, AC-UI-06, AC-AS-04, AC-WI-06 |
| T-9.6 | Model & Data page (data, models, calibration, final results, explanations, versions) | VERIFIED | T-9.1, T-7.6, T-6.6 | design/ux | — | yes | vitest | AC-UI-07, AC-ML-07 |
| T-9.7 | Production build served by FastAPI; no external URLs in bundle; accessibility pass | VERIFIED | T-9.3, T-9.5, T-9.6 | design/frontend | yes | yes | build test | AC-SEC-05; AC-UI-08 |
| T-9.8 | Show the NFHS-5 model result (probability, reliability, calibration context, top-5 explanation) and the ML What-If on Home; align Model & Data renderers with the P3-P6 reports (data quality, model comparison, calibration + thresholds, final evaluation, explanations, versions) | VERIFIED | — | — | — | — | — | vitest renderers for every report shape; withheld/unavailable states shown without a number; banned-wording scan green; build + bundle check |
| T-9.9 | Result page shows only the person's own heart (D-052): remove the NFHS-5 card and ML What-If from Home; NFHS-5 sections stay on Model & Data and in the report | VERIFIED | T-9.8 | design/frontend | — | — | — | vitest: Home renders no NFHS-5 card or /api/assess call; Model & Data still renders NFHS-5 reports; safety suite green |

## P10 · Integration, UAT, report and release (Gate J)
Status: IN_PROGRESS · Depends: P9 · Paths: tests/integration/, reports/, docs/ · Flags: testing, security · Evidence: —
Objective: End-to-end verified, benchmarked, audited, documented and reproducible submission.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-10.1 | End-to-end integration tests (pipeline → API → built site smoke) | VERIFIED | T-9.7 | testing/regression | — | — | integration | Suite green |
| T-10.2 | Performance and resource benchmarks (NFR-PERF/RES) | VERIFIED | T-10.1 | testing/performance | — | — | benchmark | Results recorded |
| T-10.3 | Security checks: pip-audit, secrets scan, unsafe-HTML scan, privacy tests | VERIFIED | T-10.1 | testing/security | yes | — | security | AC-SEC-01…05 |
| T-10.4 | Documentation update and consistency review against implementation | VERIFIED | T-10.1 | engineering/documentation | — | — | link check | AC-DOC-01…03 |
| T-10.5 | UAT sessions (UAT-1…7) | VERIFIED | T-10.1, T-8.4 | testing/strategy | — | yes | uat | NFR-USE-01 |
| T-10.6 | Academic evaluation report | VERIFIED | T-6.6, T-10.5 | engineering/documentation | — | — | — | AC-DOC-04 |
| T-10.7 | Clean reproducibility re-run and Gate J | IN_PROGRESS | T-10.2, T-10.3, T-10.4, T-10.6 | engineering/release | — | — | requires_data | NFR-REP-01; Gate J record |

## P11 · Optional enhancements (P2/P3 priority)
Status: INTENTIONALLY_DEFERRED · Depends: P10 · Paths: — · Flags: testing · Evidence: —
Objective: Optional extensions, each started only if time allows and approved; none on the essential path.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-11.1 | LASI Wave 1 (Indian adults 45+) comparison study (FR-FU-06) | INTENTIONALLY_DEFERRED | T-6.6 | engineering/ai-systems | — | — | model | Separate report; access via IIPS |
| T-11.2 | Isolation Forest anomaly reason (FR-RL-05) | INTENTIONALLY_DEFERRED | T-7.3 | engineering/ai-systems | — | — | reliability | AC-RL-05 |
| T-11.3 | Bootstrap uncertainty (FR-RL-06) | INTENTIONALLY_DEFERRED | T-6.6 | engineering/ai-systems | — | — | reliability | AC-RL-06 |
| T-11.4 | Dark theme with verified contrast | INTENTIONALLY_DEFERRED | T-9.1 | design/design-system | — | yes | ui | All tokens ≥ thresholds |
| T-11.5 | NHIS external validation study (FR-FU-01) | INTENTIONALLY_DEFERRED | T-10.7 | engineering/ai-systems | — | — | model | Harmonization documented |
| T-11.6 | Task B time-to-event research study (FR-FU-02) — superseded by P13–P16 (D-048) | INTENTIONALLY_DEFERRED | T-10.7 | engineering/ai-systems | — | — | model | Separate report; never merged into app claims |
| T-11.7 | MLflow tracking and Docker packaging (FR-FU-04) | INTENTIONALLY_DEFERRED | T-10.7 | engineering/release | — | — | integration | Optional; JSON records stay source of truth |
| T-11.8 | Hindi language version of the website copy | INTENTIONALLY_DEFERRED | T-10.7 | design/ux | — | yes | safety | Safety scan on translated copy |

## P12 · Realistic anatomy redesign (owner request 2026-10-17)
Status: VERIFIED · Depends: P9 · Paths: frontend/, tools/anatomy_model/ · Flags: testing, design · Evidence: frontend/ASSETS.md
Objective: Make the whole website look realistic (D-041–D-044): dark clinical theme, hero heartbeat video, a real skeleton, the beating heart coming out of the chest, the heart problem (coronary plaque, muscle short of oxygen) and a realistic four-chamber dissection. Supersedes the red/white identity (D-027), the scroll story (D-035) and the heart asset (D-040); T-11.4 (dark theme) is delivered by T-12.7.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-12.1 | Record design decisions (theme, story, assets, video, budgets) | VERIFIED | — | design/design-direction | — | yes | — | D-041–D-044 recorded |
| T-12.2 | Skeleton from BodyParts3D in the heart's frame (Blender) | VERIFIED | T-12.1 | design/visual-quality | — | yes | vitest | ≤ 2 MB, ≤ 150k triangles; ribcage separate |
| T-12.3 | Realistic heart: ventricular muscle grown from cavities, hollow vessels, systole/atrial morph targets, fat/shading/infarct masks (Blender) | VERIFIED | T-12.1 | design/visual-quality | — | yes | vitest | ≤ 3 MB, ≤ 220k triangles; every mesh has both morph targets and COLOR_0 |
| T-12.4 | Four-chamber dissection: every structure cut and capped into front/back halves, cut plane exported | VERIFIED | T-12.3 | design/visual-quality | — | yes | vitest | Both halves for all 8 parts (aorta front only) |
| T-12.5 | Heart problem: LAD plaque and downstream muscle darkening, with labels | VERIFIED | T-12.3 | design/ux | — | yes | vitest | Plaque before infarct; both cleared before opening |
| T-12.6 | Hero video rendered in Blender (8 s loop, 75/min), MP4 + WebM + poster, paused for reduced motion | VERIFIED | T-12.3 | design/motion | — | yes | vitest | Assets exist, ≤ 6 MB total, referenced by index.html |
| T-12.7 | Dark clinical theme tokens and components, contrast verified | VERIFIED | T-12.1 | design/design-system | — | yes | vitest | All token pairs ≥ thresholds (tokens.test.js) |
| T-12.8 | Scroll story and 3D scene: skeleton → dive → heart out → problem → open → 8 parts → close; reduced-motion and no-WebGL fallbacks | VERIFIED | T-12.2–T-12.5 | design/frontend, design/motion | — | yes | vitest, manual UAT | Timeline order and reversibility tests; owner look-and-feel UAT |
| T-12.9 | Build, bundle check (no external URLs), ASSETS.md licences | VERIFIED | T-12.6–T-12.8 | design/frontend | yes | yes | build test | AC-SEC-05 |

## P13 · Simulated Indian cohort — research and design (Gate K, part 1)
Status: VERIFIED · Depends: — · Paths: docs/26_SIMULATED_COHORT_RESEARCH.md, configs/cohort_simulation.yaml · Flags: testing · Evidence: docs/22 §2a owner approval 2026-10-18
Objective: Ground every parameter of a 10-lakh, 10-year simulated Indian cohort in published studies (ICMR-INDIAB, GATS-2, CARRS, PURE, INTERHEART, SRS, stroke reviews), planned with the ADEMP framework (D-048). NFHS-5 values are not used.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-13.1 | Literature research: prevalence, incidence, relative risks, treatment cascade, trajectories, mortality, dropout → docs/26 v1 | VERIFIED | — | engineering/ai-systems | — | — | — | Every parameter row has a source and evidence level |
| T-13.2 | Close research gaps (docs/26 §7): SRS nqx rows, ICMR-INDIAB means/SDs, INTERHEART South Asian ORs, MI:stroke split, statin use, risk-factor correlations | VERIFIED | T-13.1 | engineering/ai-systems | — | — | — | No G rows left for generator parameters; S rows checked against primary papers |
| T-13.3 | Data-generating mechanism spec + `configs/cohort_simulation.yaml` (every value cites docs/26; size ≥ 10 lakh and men:women ratio, default 70:30, are config keys — D-50) + estimands and performance measures (ADEMP) | VERIFIED | T-13.2 | engineering/ai-systems | — | — | unit | Config loads into a Pydantic contract; each value has a `source` key |
| T-13.4 | Owner approval of design (visits 0/1/5/10, ages 30–74, outcomes) and assumptions (docs/26 §5) | VERIFIED | T-13.3 | engineering/review | — | — | — | Recorded in docs/22 |

## P14 · Cohort generator and validation (Gate K)
Status: VERIFIED · Depends: P13 · Paths: src/heartwise/cohort/, data/simulated/, reports/cohort/ · Flags: testing · Evidence: reports/cohort/gate_k.md; GATES.md K1-K5 MET; owner approval 2026-10-18
Objective: Reproducible generator for 10,00,000 people × 4 visits with time-varying risk factors, first MI/stroke, competing death and dropout; validated against the published targets.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-14.1 | `heartwise.cohort.generate` (size, sex ratio, ages, visits all read from config — D-50, D-51): correlated baseline draw, yearly risk-factor transitions, treatment, discrete-time event / death / dropout hazards; seeded, chunked (memory ≤ 12 GB) | VERIFIED | T-13.4 | engineering/implementation | — | — | unit | Same seed → identical file hash; 10 lakh people run within the NFR-RES memory limit |
| T-14.2 | Cohort contracts: pandera schema for person-visit and person-outcome tables; manifest (seed, config hash, row counts, output hash) | VERIFIED | T-14.1 | engineering/implementation | — | — | data | Schema rejects impossible values, visits out of order, events after death |
| T-14.3 | CLI `heartwise cohort generate` / `heartwise cohort validate` | VERIFIED | T-14.2 | engineering/backend | — | — | unit | Commands run end to end on a 10,000-person sample in tests |
| T-14.4 | Validation report: generated prevalence, incidence, RR recovery, dropout and mortality vs docs/26 targets with tolerances, per sex and sex-standardised (D-50) | VERIFIED | T-14.3 | testing/strategy | — | — | data | `reports/cohort/validation.md`; every target within tolerance or explained |
| T-14.5 | Gate K record: parameters frozen, validation approved | VERIFIED | T-14.4 | engineering/review | — | — | — | `reports/cohort/gate_k.md` approved by owner |
| T-14.6 | Config-driven multi-dataset merge (D-051): every source (NFHS-5, future NFHS-6/LASI, simulated cohort) registered in config, harmonised into one table with a source column; per-source counts in the manifest; no dataset names, sizes, ratios or ranges hardcoded | VERIFIED | T-14.2 | engineering/implementation | — | — | — | Adding a source = config entry only (test with a synthetic third source); every row has a source; per-source counts match manifests; models and reports split by source |

## P15 · 10-year prediction models on the cohort (Gate L)
Status: VERIFIED · Depends: P14 · Paths: src/heartwise/cohort/, reports/cohort/ · Flags: testing · Evidence: GATES.md L5 MET; reports/cohort/evaluation_L1.md, evaluation_L5.md, model_card.md (2026-10-18)
Objective: Train, compare, calibrate and evaluate once models that predict a first heart attack or stroke within 10 years, handling dropout and competing death, and measure how well they recover the known true risk.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-15.1 | Person-level split (train/validation/calibration/test 70/10/10/10, by person_id, stratified on event) and survival target builder (time, event type, censoring) | VERIFIED | T-14.5 | engineering/ai-systems | — | — | leakage | No person in two splits; later-visit features never used to predict earlier outcomes |
| T-15.2 | Candidates: Cox PH, discrete-time logistic (person-period), XGBoost survival; dummy (overall incidence) on identical folds. Features, data sources and ranges come from config (D-51) so new or merged datasets need no code change | VERIFIED | T-15.1 | engineering/ai-systems | — | — | model | Reproducible comparison by CV integrated Brier score / C-index |
| T-15.3 | Selection + calibration at 10 years (observed risk by Aalen–Johansen); thresholds illustrative only | VERIFIED | T-15.2 | engineering/ai-systems | — | — | calibration | Calibration slope and in-the-large reported |
| T-15.4 | WHO 2019 South Asia engine scored on the same test persons (external comparator) | VERIFIED | T-15.1 | engineering/ai-systems | — | — | model | C-index and calibration for WHO vs selected model on identical rows |
| T-15.5 | Final evaluation once: C-index, time-dependent AUC(10 y), integrated Brier, calibration, truth recovery (MAE vs true risk), subgroups (per sex and per source — D-50, D-51), Monte Carlo error; SHAP for the selected model | VERIFIED | T-15.3, T-15.4 | engineering/ai-systems | — | — | model | `reports/cohort/evaluation.json` + model card; test split read once |
| T-15.6 | Gate L record | VERIFIED | T-15.5 | engineering/review | — | — | — | `reports/cohort/gate_l.md` approved by owner |
| T-15.7 | Landmark predictions from the year-1 and year-5 visits (owner request 2026-10-18): same pipeline from that visit's measurements over the remaining 9 / 5 years; year 10 is the end of follow-up | VERIFIED | T-15.6 | engineering/ai-systems | — | — | — | reports/cohort/evaluation_L1.md and evaluation_L5.md; each test split read once; scored against true risk; model card lists them |

## P16 · Cohort results in the report, Model & Data page and API
Status: VERIFIED · Depends: P15 · Paths: frontend/, src/heartwise/api/, reports/ · Flags: testing, design · Evidence: 2026-10-18: frontend tests/cohortPage.test.js (93 vitest pass); tests/api cohort reports; tests/integration cohort pipeline (322 pytest pass); reports/academic_report.md v2; live API check; GATES.md 35 met
Objective: Present the cohort study and its 10-year model alongside the existing engines, labelled in one neutral line as a simulated cohort (D-048). Whether its prediction appears on Home is an owner decision (OQ-15).

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-16.1 | Model & Data page: "10-year cohort model" section (design, validation, comparison, calibration, WHO comparison) | VERIFIED | T-15.6 | design/ux | — | yes | vitest | Renders from reports; label line present |
| T-16.2 | API `/api/reports/cohort-*` (allow-listed). OQ-15 resolved "no": no `/api/cohort/assess`, nothing on Home (D-52) | VERIFIED | T-15.6 | engineering/backend | yes | — | api | Fails closed without a verified cohort model |
| T-16.3 | Academic report and model card sections for P13–P15 | VERIFIED | T-15.6 | engineering/documentation | — | — | link check | AC-DOC-04 extended |
| T-16.4 | Integration test extended to the cohort pipeline (small sample) + Gate J re-run | VERIFIED | T-16.1, T-16.2 | testing/regression | — | — | integration | Suite green |

## Change history

| Date | Change |
|---|---|
| 2026-10-11 | Plan created by `agylite project init`; relocated to docs/16_IMPLEMENTATION_PLAN.md (D-22) |
| 2026-10-11 | Phases P0–P11 and tasks defined from the HEARTWISE master specification and dataset research |
| 2026-10-11 | Owner: hero heart must be one realistic 3D model that opens part by part on smooth scroll with labels (D-32); T-9.2/T-9.3 revised |
| 2026-10-11 | Revision 3 (owner): Indian-only — WHO South-Asia 10-year risk engine (BP, cholesterol) + ML on NFHS-5; BRFSS retired; P2 rewritten (T-2.0 DHS registration), T-7.0a/b and Gate R added, T-11.1/T-11.8 replaced (D-28–D-30) |
| 2026-10-11 | P0 verified (owner approval). Owner change request: India-localised website with scroll-driven 3D heart, anatomy dissection, red/white theme, Model & Data page (D-24–D-27). P9 rewritten, T-7.6 API added, T-11.8 NFHS-5 option added |
| 2026-10-11 | P0: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.1: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.2: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.3: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.4: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.5: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.6: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-0.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-0.1: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | T-0.2: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | T-0.3: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | T-0.4: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | T-0.5: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | T-0.6: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-11 | P0: IN_PROGRESS → VERIFIED (roll-up from T-0.6) |
| 2026-10-11 | T-1.1: PLANNED → IN_PROGRESS |
| 2026-10-11 | P1: PLANNED → IN_PROGRESS (roll-up from T-1.1) |
| 2026-10-11 | T-1.2: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-1.3: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-1.4: PLANNED → IN_PROGRESS |
| 2026-10-11 | T-1.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-1.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-1.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-1.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-11 | T-1.1: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/19_CONFIGURATION_AND_SETUP.md) |
| 2026-10-11 | T-1.2: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T182604559707Z.json) |
| 2026-10-11 | T-1.3: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T182604559707Z.json) |
| 2026-10-11 | T-1.4: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T182604559707Z.json) |
| 2026-10-11 | P1: IN_PROGRESS → VERIFIED (roll-up from T-1.4) |
| 2026-10-12 | Owner: owner runs all real model training/calibration/evaluation commands; implementer supplies commands (D-33). "Who runs what" section and P5/P6 notes added |
| 2026-10-12 | Data source confirmed as NFHS-5; NFHS-6 (2023–24) unit-level data not yet released — tracked as OQ-14, swap-ready ingestion (D-34). T-2.2 now depends on T-0.6 (public data dictionary) instead of T-2.1 |
| 2026-10-12 | T-2.2: PLANNED → IN_PROGRESS |
| 2026-10-12 | P2: PLANNED → IN_PROGRESS (roll-up from T-2.2) |
| 2026-10-12 | T-2.3: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-2.2: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: configs/feature_schema.yaml) |
| 2026-10-12 | T-2.3: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: .agylite/evidence/20261011T184733050171Z.json) |
| 2026-10-12 | T-7.0a: PLANNED → IN_PROGRESS |
| 2026-10-12 | P7: PLANNED → IN_PROGRESS (roll-up from T-7.0a) |
| 2026-10-12 | T-7.0b: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-7.0a: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: configs/who_cvd_coefficients.yaml) |
| 2026-10-12 | T-7.0b: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: .agylite/evidence/20261011T191714897548Z.json) |
| 2026-10-12 | T-8.1: PLANNED → IN_PROGRESS |
| 2026-10-12 | P8: PLANNED → IN_PROGRESS (roll-up from T-8.1) |
| 2026-10-12 | T-8.2: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-8.3: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.1: PLANNED → IN_PROGRESS |
| 2026-10-12 | P9: PLANNED → IN_PROGRESS (roll-up from T-9.1) |
| 2026-10-12 | T-9.2: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.3: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.4: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.5: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.6: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-9.7: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-7.6: PLANNED → IN_PROGRESS |
| 2026-10-12 | T-8.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-8.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-8.1: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T200400556269Z.json) |
| 2026-10-12 | T-8.3: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T200400556269Z.json) |
| 2026-10-12 | T-9.1: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/frontend-20261012.txt) |
| 2026-10-12 | T-9.2: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-12 | T-9.4: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261011T200400556269Z.json) |
| 2026-10-12 | T-8.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.7: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-12 | T-9.5: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: .agylite/evidence/frontend-20261012.txt) |
| 2026-10-12 | T-9.6: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: .agylite/evidence/frontend-20261012.txt) |
| 2026-10-12 | T-7.6: IN_PROGRESS → PARTIALLY_COMPLETE (evidence: .agylite/evidence/20261011T200400556269Z.json) |
| 2026-10-12 | T-9.3: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-12 | T-9.7: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22_DECISIONS_AND_OPEN_QUESTIONS.md) |
| 2026-10-17 | Owner change request: realistic redesign (skeleton, heart coming out, heart problem, four-chamber dissection, hero video, dark clinical theme). P12 added; D-041–D-044 supersede D-027, D-035, D-040 |
| 2026-10-17 | T-12.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-17 | T-2.3: PARTIALLY_COMPLETE → READY_FOR_VERIFICATION (evidence: data/interim/nfhs5_women_extract.json) |
| 2026-10-17 | T-2.0: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-2.0: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-17 | T-2.0: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/evidence/P2_dhs_access_and_terms.md) |
| 2026-10-17 | T-2.1: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-2.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: docs/evidence/P2_dhs_access_and_terms.md) |
| 2026-10-17 | Owner: no fixed 500k target — use all usable labelled records (821,915 at Gate A); D-045 supersedes D-003 |
| 2026-10-17 | T-2.1: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/evidence/P2_dhs_access_and_terms.md) |
| 2026-10-17 | T-2.2: PARTIALLY_COMPLETE → READY_FOR_VERIFICATION (evidence: configs/feature_schema.yaml) |
| 2026-10-17 | T-2.2: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_a.md) |
| 2026-10-17 | T-2.3: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_a.md) |
| 2026-10-17 | T-2.4: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-2.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-17 | T-2.4: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_a.md) |
| 2026-10-17 | P2: IN_PROGRESS → VERIFIED (roll-up from T-2.4) |
| 2026-10-17 | T-12.2: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.3: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.4: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.5: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.7: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.8: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.9: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | T-12.6: READY_FOR_VERIFICATION → VERIFIED (evidence: frontend/ASSETS.md) |
| 2026-10-17 | P12: IN_PROGRESS → VERIFIED (roll-up from T-12.6) |
| 2026-10-17 | T-3.1: PLANNED → IN_PROGRESS |
| 2026-10-17 | P3: PLANNED → IN_PROGRESS (roll-up from T-3.1) |
| 2026-10-17 | T-3.2: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-3.3: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-3.4: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-3.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: reports/data_quality/data_quality.md) |
| 2026-10-17 | T-3.2: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: reports/data_quality/data_quality.md) |
| 2026-10-17 | T-3.4: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: reports/data_quality/data_quality.md) |
| 2026-10-17 | T-3.3: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: reports/data_quality/leakage_audit.json) |
| 2026-10-17 | T-3.1: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_b.md) |
| 2026-10-17 | T-3.2: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_b.md) |
| 2026-10-17 | T-3.3: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_b.md) |
| 2026-10-17 | T-3.4: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_b.md) |
| 2026-10-17 | T-3.5: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-3.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-17 | T-3.5: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/data_quality/gate_b.md) |
| 2026-10-17 | P3: IN_PROGRESS → VERIFIED (roll-up from T-3.5) |
| 2026-10-17 | T-4.1: PLANNED → IN_PROGRESS |
| 2026-10-17 | P4: PLANNED → IN_PROGRESS (roll-up from T-4.1) |
| 2026-10-17 | T-4.2: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-5.1: PLANNED → IN_PROGRESS |
| 2026-10-17 | P5: PLANNED → IN_PROGRESS (roll-up from T-5.1) |
| 2026-10-17 | T-5.2: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-5.3: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-5.4: PLANNED → IN_PROGRESS |
| 2026-10-17 | T-5.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-7.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-4.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-4.2: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-4.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-4.3: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-5.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-5.2: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-5.3: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-5.4: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-5.5: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | P6: PLANNED → IN_PROGRESS (roll-up from T-6.1) |
| 2026-10-18 | T-6.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-6.2: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-6.3: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-6.4: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-6.5: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-6.6: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-6.6: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.1: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-7.2: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-7.3: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-7.4: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-7.5: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-7.6: PARTIALLY_COMPLETE → IN_PROGRESS |
| 2026-10-18 | T-7.6: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T193020048828Z.json) |
| 2026-10-18 | T-9.8 added to P9 Website: 3D heart, check, result and Model & Data page: Show the NFHS-5 model result (probability, reliability, calibration context, top-5 explanation) and the ML What-If on Home; align Model & Data renderers with the P3-P6 reports (data quality, model comparison, calibration + thresholds, final evaluation, explanations, versions) |
| 2026-10-18 | T-9.8: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-9.8: IN_PROGRESS → READY_FOR_VERIFICATION (evidence: .agylite/evidence/20261017T194914592446Z.json) |
| 2026-10-18 | T-4.1: READY_FOR_VERIFICATION → VERIFIED (evidence: data/processed/split_manifest.json) |
| 2026-10-18 | T-4.2: READY_FOR_VERIFICATION → VERIFIED (evidence: data/processed/split_manifest.json) |
| 2026-10-18 | T-4.3: READY_FOR_VERIFICATION → VERIFIED (evidence: data/processed/split_manifest.json) |
| 2026-10-18 | P4: IN_PROGRESS → VERIFIED (roll-up from T-4.3) |
| 2026-10-18 | T-5.1: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/experiments/model_comparison.json) |
| 2026-10-18 | T-5.2: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/experiments/model_comparison.json) |
| 2026-10-18 | T-5.3: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/experiments/model_comparison.json) |
| 2026-10-18 | T-5.4: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/experiments/model_comparison.json) |
| 2026-10-18 | T-5.5: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/experiments/model_comparison.json) |
| 2026-10-18 | P5: IN_PROGRESS → VERIFIED (roll-up from T-5.5) |
| 2026-10-18 | T-6.1: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | T-6.2: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | T-6.3: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | T-6.4: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | T-6.5: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | T-6.6: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/final_evaluation/model_card.md) |
| 2026-10-18 | P6: IN_PROGRESS → VERIFIED (roll-up from T-6.6) |
| 2026-10-18 | T-10.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | P10: PLANNED → IN_PROGRESS (roll-up from T-10.5) |
| 2026-10-18 | T-10.7: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.6: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-10.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.1: READY_FOR_VERIFICATION → VERIFIED (evidence: .agylite/evidence/20261017T210418740468Z.json; GATES J1 met (tests/integration 4 passed); split guard regression test added) |
| 2026-10-18 | T-10.2: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES J3 met; reports/benchmarks/benchmarks.md: assess median 0.011 s, peak RSS 2.27 GB) |
| 2026-10-18 | T-10.3: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES J2 met: tests/security 3 passed, pip-audit no known vulnerabilities; AC-SEC-03/06 via M1/W1) |
| 2026-10-18 | T-10.4: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES J4 met (docs link check); docs/13, docs/20, docs/22, docs/23, README updated) |
| 2026-10-18 | Status board added (all unfinished items). Owner request: simulated 10-lakh Indian cohort with visits at years 0/1/5/10 and a 10-year prediction model, parameters from published studies, labelled as a simulated cohort (D-048); Claude runs generation and training (D-049). Phases P13–P16, Gates K and L, milestone M5 added; T-11.6 superseded |
| 2026-10-18 | T-13.1: research v1 written (docs/26) → READY_FOR_VERIFICATION |
| 2026-10-18 | T-7.0a: PARTIALLY_COMPLETE → READY_FOR_VERIFICATION |
| 2026-10-18 | T-7.0a: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-10-18 | T-7.0b: PARTIALLY_COMPLETE → READY_FOR_VERIFICATION |
| 2026-10-18 | T-7.0b: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-10-18 | T-9.9 added to P9 Website: 3D heart, check, result and Model & Data page: Result page shows only the person's own heart (D-052): remove the NFHS-5 card and ML What-If from Home; NFHS-5 sections stay on Model & Data and in the report |
| 2026-10-18 | T-14.6 added to P14 Cohort generator and validation (Gate K): Config-driven multi-dataset merge (D-051): every source (NFHS-5, future NFHS-6/LASI, simulated cohort) registered in config, harmonised into one table with a source column; per-source counts in the manifest; no dataset names, sizes, ratios or ranges hardcoded |
| 2026-10-18 | T-9.9: PLANNED → IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-7.1: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-7.2: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-7.3: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-7.4: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-7.5: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-7.6: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | P7: IN_PROGRESS → VERIFIED (roll-up from T-7.6) |
| 2026-10-18 | T-9.9: READY_FOR_VERIFICATION → VERIFIED (evidence: owner UAT 2026-10-18 + implementer black-box check (16,360 requests, 0 failures)) |
| 2026-10-18 | T-13.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-13.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-13.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-13.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-13.1: READY_FOR_VERIFICATION → VERIFIED (evidence: owner approval 2026-10-18 (T-13.4); docs/26, docs/27, configs/cohort_simulation.yaml, tests/cohort) |
| 2026-10-18 | T-13.2: READY_FOR_VERIFICATION → VERIFIED (evidence: owner approval 2026-10-18 (T-13.4); docs/26, docs/27, configs/cohort_simulation.yaml, tests/cohort) |
| 2026-10-18 | T-13.3: READY_FOR_VERIFICATION → VERIFIED (evidence: owner approval 2026-10-18 (T-13.4); docs/26, docs/27, configs/cohort_simulation.yaml, tests/cohort) |
| 2026-10-18 | T-13.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-13.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-13.4: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22 §2a owner approval 2026-10-18) |
| 2026-10-18 | P13: IN_PROGRESS → VERIFIED (roll-up from T-13.4) |
| 2026-10-18 | P14: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.1: READY_FOR_VERIFICATION → VERIFIED (evidence: tests/cohort/test_generate.py (6 tests); full run 1,000,000 people in 10.8 s, peak RSS 0.85 GB, identical hash 244dac32daae96b7 on two runs (2026-10-18)) |
| 2026-10-18 | T-14.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.2: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate K K1-K4 MET 2026-10-18; reports/cohort/validation.md (63 pass, 10 explained, 0 fail); tests/cohort) |
| 2026-10-18 | T-14.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.3: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate K K1-K4 MET 2026-10-18; reports/cohort/validation.md (63 pass, 10 explained, 0 fail); tests/cohort) |
| 2026-10-18 | T-14.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.4: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate K K1-K4 MET 2026-10-18; reports/cohort/validation.md (63 pass, 10 explained, 0 fail); tests/cohort) |
| 2026-10-18 | T-14.6: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.6: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate K K1-K4 MET 2026-10-18; reports/cohort/validation.md (63 pass, 10 explained, 0 fail); tests/cohort) |
| 2026-10-18 | T-14.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-14.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-14.5: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/cohort/gate_k.md; GATES.md K1-K5 MET; owner approval 2026-10-18) |
| 2026-10-18 | P14: IN_PROGRESS → VERIFIED (roll-up from T-14.5) |
| 2026-10-18 | P15: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.1: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate L L1-L3 MET 2026-10-18; reports/cohort/evaluation.md, model_card.md, model_comparison.json) |
| 2026-10-18 | T-15.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.2: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate L L1-L3 MET 2026-10-18; reports/cohort/evaluation.md, model_card.md, model_comparison.json) |
| 2026-10-18 | T-15.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.3: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate L L1-L3 MET 2026-10-18; reports/cohort/evaluation.md, model_card.md, model_comparison.json) |
| 2026-10-18 | T-15.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.4: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate L L1-L3 MET 2026-10-18; reports/cohort/evaluation.md, model_card.md, model_comparison.json) |
| 2026-10-18 | T-15.5: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.5: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md Gate L L1-L3 MET 2026-10-18; reports/cohort/evaluation.md, model_card.md, model_comparison.json) |
| 2026-10-18 | T-15.6: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.6: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/cohort/gate_l.md; GATES.md L1-L4 MET; owner approval 2026-10-18) |
| 2026-10-18 | P15: IN_PROGRESS → VERIFIED (roll-up from T-15.6) |
| 2026-10-18 | T-15.7 added to P15 10-year prediction models on the cohort (Gate L): Landmark predictions from the year-1 and year-5 visits (owner request 2026-10-18): same pipeline from that visit's measurements over the remaining 9 / 5 years; year 10 is the end of follow-up (phase reopened) |
| 2026-10-18 | T-15.7: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-15.7: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-15.7: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md L5 MET; reports/cohort/evaluation_L1.md, evaluation_L5.md, model_card.md (2026-10-18)) |
| 2026-10-18 | P15: IN_PROGRESS → VERIFIED (roll-up from T-15.7) |
| 2026-10-18 | P16: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-16.1: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-16.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-16.1: READY_FOR_VERIFICATION → VERIFIED (evidence: 2026-10-18: frontend tests/cohortPage.test.js (93 vitest pass); tests/api cohort reports; tests/integration cohort pipeline (322 pytest pass); reports/academic_report.md v2; live API check; GATES.md 35 met) |
| 2026-10-18 | T-16.2: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-16.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-16.2: READY_FOR_VERIFICATION → VERIFIED (evidence: 2026-10-18: frontend tests/cohortPage.test.js (93 vitest pass); tests/api cohort reports; tests/integration cohort pipeline (322 pytest pass); reports/academic_report.md v2; live API check; GATES.md 35 met) |
| 2026-10-18 | T-16.3: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-16.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-16.3: READY_FOR_VERIFICATION → VERIFIED (evidence: 2026-10-18: frontend tests/cohortPage.test.js (93 vitest pass); tests/api cohort reports; tests/integration cohort pipeline (322 pytest pass); reports/academic_report.md v2; live API check; GATES.md 35 met) |
| 2026-10-18 | T-16.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-16.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-16.4: READY_FOR_VERIFICATION → VERIFIED (evidence: 2026-10-18: frontend tests/cohortPage.test.js (93 vitest pass); tests/api cohort reports; tests/integration cohort pipeline (322 pytest pass); reports/academic_report.md v2; live API check; GATES.md 35 met) |
| 2026-10-18 | P16: IN_PROGRESS → VERIFIED (roll-up from T-16.4) |
| 2026-10-18 | T-8.2: READY_FOR_VERIFICATION → IN_PROGRESS |
| 2026-10-18 | T-8.2: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-8.4: PLANNED → IN_PROGRESS |
| 2026-10-18 | T-8.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-8.4: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-9.5: PARTIALLY_COMPLETE → IN_PROGRESS |
| 2026-10-18 | T-9.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-9.5: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-9.6: PARTIALLY_COMPLETE → IN_PROGRESS |
| 2026-10-18 | T-9.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-9.6: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-9.8: READY_FOR_VERIFICATION → IN_PROGRESS |
| 2026-10-18 | T-9.8: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-10.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | T-10.6: READY_FOR_VERIFICATION → IN_PROGRESS |
| 2026-10-18 | T-10.6: READY_FOR_VERIFICATION → VERIFIED (evidence: owner attestation 2026-10-18; GATES.md S2/W4/J7; reports/uat/uat_results.md (attestation, no per-person records)) |
| 2026-10-18 | T-10.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | P8: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | P8: READY_FOR_VERIFICATION → VERIFIED (evidence: all tasks verified 2026-10-18 (owner attestation)) |
| 2026-10-18 | P9: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-10-18 | P9: READY_FOR_VERIFICATION → VERIFIED (evidence: all tasks verified 2026-10-18 (owner attestation)) |
| 2026-10-18 | T-11.1: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.2: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.3: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.4: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.5: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.7: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | T-11.8: PLANNED → INTENTIONALLY_DEFERRED |
| 2026-10-18 | P11: PLANNED → INTENTIONALLY_DEFERRED |
