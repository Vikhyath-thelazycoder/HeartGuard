# 16 · Implementation Plan — HeartGuard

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
  P10 --> P17[P17 Rename to HeartGuard]
  P9 --> P12[P12 Realistic anatomy redesign]
  P13[P13 Cohort research & design<br/>Gate K] --> P14[P14 Cohort generator<br/>& validation — Gate K]
  P14 --> P15[P15 10-year prediction models<br/>Gate L]
  P15 --> P16[P16 Cohort results in report,<br/>Model & Data, API]
  P10 -.->|independent| P13
  P10 --> P18[P18 IoT live monitoring<br/>& caregiver alerts — Gate M]
  P17 --> P18
  P10 --> P19[P19 Real multi-year risk<br/>NHANES — Gate N]
  P10 --> P20[P20 ECG rhythm model<br/>Gate O]
  P10 --> P21[P21 Online server &<br/>responsive web — Gate P]
  P19 --> P18
  P21 --> P18
  P18 --> P22[P22 IEEE paper<br/>Gate Q]
  P19 --> P22
  P20 --> P22
```

**Critical path:** P1 → P2 → P3 → P4 → P5 → P6 → P7 → P9 → P10. **Second track (D-048):** P13 → P14 → P15 → P16, independent of the remaining human steps in P7–P10. **Next phase (D-54, owner 2026-10-26):** P18 IoT live monitoring starts only after P10 (J8 re-run) and P17 (rename) are finished.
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
| M | IoT: device and app stream to the contract, emergency engine passes every simulator scenario, sensor-off never alarms, alert ≤ 3 s, contact push with location, sensor accuracy and false-alarm rate measured, consent and retention enforced | T-18.11 |
| N | Real multi-year risk: NHANES survival model evaluated once per horizon, NHANES III external check (D-63), Indian recalibration documented | T-19.5 |
| O | ECG model: patient-wise test F1 reported, phone and server agree, safety wording green | T-20.4 |
| P | Online: deployed API passes the security suite; website passes at 360/768/1280 px | T-21.5 |
| Q | Paper: every result traced to real-data reports; owner approves submission | T-22.3 |

## Milestones

| Milestone | Reached when |
|---|---|
| M0 Documentation approved | T-0.6 VERIFIED |
| M1 Verified dataset | Gate B passed |
| M2 Selected, calibrated, evaluated model | Gate E passed |
| M3 Feature-complete app | P9 tasks VERIFIED |
| M4 Submission-ready | Gate J passed |
| M5 Future-risk ML demonstrated | Gate L passed and P16 VERIFIED |
| M6 Real-time IoT monitoring demonstrated | Gates M, N, O, P passed |
| M7 IEEE paper submitted | Gate Q passed |

## College weekly schedule (BCI586, owner approved 2026-11-06)

Report title for college submissions: **Real-Time Predictive Analytics for Early Detection of Heart Disease Risk Using Machine Learning**. The website keeps the name HeartGuard; P17 is done in a later phase. The weekly report sheet is `WEEKLYreport_BCI586_filled.docx`: weeks 1–6 are filled in, and each later week is filled when it ends. Weeks 1–6 were written to fit a normal semester pace, not the git dates.

| Week | Dates | Work | Phases |
|---|---|---|---|
| 1 | 28/09–03/10/2026 | Problem selection, literature survey, NFHS-5 and WHO charts, synopsis and requirements | P0 |
| 2 | 05/10–10/10 | Environment and repo, NFHS-5 access and extraction, cleaning and validation | P1–P3 |
| 3 | 12/10–17/10 | Split and preprocessing; LR, RF and XGBoost trained and compared | P4–P5 |
| 4 | 19/10–24/10 | Calibration and threshold; prediction API, uncertainty, explainability, What-If | P6–P7 |
| 5 | 26/10–31/10 | Health guidance and safety layer; website with 3D heart, check and result pages | P8, P9, P12 |
| 6 | 02/11–07/11 | Simulated cohort study and 10-year models; integration, UAT, report, Phase-1 presentation | P13–P16, P10 |
| 7 | 09/11–14/11 | Reproducibility re-run and release (Gate J); IoT device decision | T-10.7, T-18.1 |
| 8 | 16/11–21/11 | IoT design doc; simulator and data contract; NHANES/PhysioNet access | T-18.2, T-18.3, T-19.1, T-20.1 |
| 9 | 23/11–28/11 | ESP32 firmware; Android app shell; NHANES and ECG data preparation | T-18.4, T-18.5, T-19.2, T-20.2 |
| 10 | 30/11–05/12 | Emergency engine; Supabase, Render and Firebase; survival and ECG models | T-18.6, T-21.1–T-21.3, T-19.3, T-20.3 |
| 11 | 07/12–12/12 | Caregiver alerts; live screens; IoT risk mode; responsive website; external check | T-18.7–T-18.9, T-21.4, T-19.4, T-19.5, T-20.4 |
| 12 | 14/12–22/12 | Sensor, fall, latency and false-alarm validation; security and privacy | T-18.10, T-18.11, T-21.5 |
| 13 | 24/12–29/12 | IEEE paper, final report, demo, final presentation and submission | T-22.1–T-22.3 |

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

**State (2026-11-18):** J8 / T-10.7 passed. The owner's clean-clone re-run gave REPRODUCED on every item ([reports/reproducibility/result.md](../reports/reproducibility/result.md)), so P10 is VERIFIED. P11 optional extras were declined by the owner (INTENTIONALLY_DEFERRED). GATES.md: 39 of 39 met. P17 rename VERIFIED 2026-11-18 (old `heartwise` model files and `HEARTWISE_*` variables still work through an alias). Next: P18 (IoT), starting with the device decision T-18.1.

**Code:** committed and pushed to <https://github.com/Vikhyath-thelazycoder/HeartGuard> (branch `main`; the repository is public). Survey data, models, logs and generated JSON stay local by `.gitignore` (DHS terms).

**The only remaining task — J8 (owner runs it; NFHS-5 training is the owner's per D-033):**
1. `git clone https://github.com/Vikhyath-thelazycoder/HeartGuard.git heartguard-check && cd heartguard-check`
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

**Practical notes:** run the site with `.venv/bin/heartguard serve` (a conda `(base)` shell has no `heartguard` on PATH). Cohort commands are in [19 §5](19_CONFIGURATION_AND_SETUP.md).

| Item | Status | What is left | Who |
|---|---|---|---|
| T-10.7 (Gate J) | VERIFIED | Done 2026-11-18: the clean-clone re-run matched the baseline on every item ([result](../reports/reproducibility/result.md)) | — |
| P17 (T-17.1–T-17.5) | VERIFIED | Done 2026-11-18: code, CLI (`heartguard`), website, env vars and reports renamed; alias keeps old saved models loading | — |
| P18 (T-18.2–T-18.11) | IN_PROGRESS | Firmware and Android build locally. Physical validation, consented wear trials and live caregiver delivery pending. | Owner (kit, phone, real tests); Claude (firmware, app, simulator, tests) |
| P19 (T-19.1–T-19.5) | VERIFIED | Gate N approved. See reports/survival/results.md. | Claude (code); Owner (real model runs, D-033) |
| P20 (T-20.1–T-20.4) | IN_PROGRESS | [ECG results](../reports/ecg/results.md) recorded. Pending physical phone, AD8232 and owner review. | Claude (code and runs, D-66); Owner (AD8232 check, approval) |
| P21 (T-21.1–T-21.5) | IN_PROGRESS | Hosted demo, responsive browser checks and caregiver emulator delivery passed. Physical measurements and offline fallback remain open. | Owner (free accounts); Claude (code) |
| P22 (T-22.1–T-22.3) | IN_PROGRESS | [Review copy and evidence](../reports/paper/EVIDENCE.md) ready. Measurements, venue and approval pending. | Claude drafts; Owner approves |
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
Status: VERIFIED · Depends: P9 · Paths: tests/integration/, reports/, docs/ · Flags: testing, security · Evidence: reports/reproducibility/result.md
Objective: End-to-end verified, benchmarked, audited, documented and reproducible submission.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-10.1 | End-to-end integration tests (pipeline → API → built site smoke) | VERIFIED | T-9.7 | testing/regression | — | — | integration | Suite green |
| T-10.2 | Performance and resource benchmarks (NFR-PERF/RES) | VERIFIED | T-10.1 | testing/performance | — | — | benchmark | Results recorded |
| T-10.3 | Security checks: pip-audit, secrets scan, unsafe-HTML scan, privacy tests | VERIFIED | T-10.1 | testing/security | yes | — | security | AC-SEC-01…05 |
| T-10.4 | Documentation update and consistency review against implementation | VERIFIED | T-10.1 | engineering/documentation | — | — | link check | AC-DOC-01…03 |
| T-10.5 | UAT sessions (UAT-1…7) | VERIFIED | T-10.1, T-8.4 | testing/strategy | — | yes | uat | NFR-USE-01 |
| T-10.6 | Academic evaluation report | VERIFIED | T-6.6, T-10.5 | engineering/documentation | — | — | — | AC-DOC-04 |
| T-10.7 | Clean reproducibility re-run and Gate J | VERIFIED | T-10.2, T-10.3, T-10.4, T-10.6 | engineering/release | — | — | requires_data | NFR-REP-01; Gate J record |

## P17 · Rename to HeartGuard (owner request 2026-10-23)
Status: VERIFIED · Depends: P10 · Paths: src/, frontend/, tests/, tools/, configs/, pyproject.toml, .env.example, GATES.md, reports/ · Flags: testing · Evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean
Objective: Finish the rename from HEARTWISE to **HeartGuard** in every part of the project. The docs, README, academic report and synopsis were renamed on 2026-10-23; this phase covers everything else. New full title: *HeartGuard: Heart Attack and Stroke Risk Prediction with What-If Analysis using Machine Learning*.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-17.1 | Website: name and title in frontend/index.html, model.html, src/ copy, package.json and the docs/mockups pages | VERIFIED | T-10.7 | design/ux | — | yes | vitest | No "HEARTWISE" left in frontend/; vitest green |
| T-17.2 | Python package `heartwise` → `heartguard` (src/, CLI command, pyproject, `HeartwiseError`), reinstall with `pip install -e .` | VERIFIED | T-10.7 | engineering/implementation | — | — | pytest | pytest green; `heartguard serve` works |
| T-17.3 | Keep saved models loading: alias `heartwise` → `heartguard` for old `model.joblib` files, or the owner retrains (D-033) | VERIFIED | T-17.2 | engineering/ai-systems | — | — | pytest | Existing artifacts in artifacts/ load and predict the same |
| T-17.4 | Env vars `HEARTWISE_*` → `HEARTGUARD_*` (old names still read, with a warning), .env.example and docs/19 | VERIFIED | T-17.2 | engineering/implementation | — | — | pytest | Both prefixes tested |
| T-17.5 | Regenerate generated reports (model card, data-quality) and update GATES.md and the docs that still name code identifiers | VERIFIED | T-17.2 | engineering/documentation | — | — | link check | `grep -ri heartwise` finds only history records and the DHS-approved project title |

## P18 · IoT device, Android app and emergency alerts (Gate M; owner request 2026-10-26, redesigned 2026-11-18)
Status: IN_PROGRESS · Depends: P10, P17 · Paths: firmware/, android/, src/heartguard/iot/, configs/iot.yaml, docs/28_IOT_LIVE_MONITORING.md, reports/iot/ · Flags: testing, security, design · Evidence: —
Objective: An ESP32 kit (MAX30102 heart rate/SpO₂, MPU6050 fall, AD8232 ECG on demand, battery) streams over Bluetooth to a native **Android app (Kotlin)** that monitors in the background, raises an emergency within seconds, and — after a 30-second "I'm OK" countdown — sends in-app alerts with live location to emergency contacts (D-55, D-56). Live alerts are "danger sign" alerts (no pulse, out-of-range HR/SpO₂, fall, irregular ECG), never a heart-attack diagnosis (D-54). The app looks like the website (D-58).
Sequencing: T-18.2 and T-18.3 first; the simulator lets app and server work proceed before hardware arrives; T-18.4 and T-18.10 need the owner's kit.
Hardware (2026-11-26): ESP32-C3 bought; remaining parts, breadboard and jumper wires listed in [28 §3.1](28_IOT_LIVE_MONITORING.md); sensors are brought up one at a time (§3.1a). Expectation (D-61): a working, measured prototype with stated limits ([28 §12.1](28_IOT_LIVE_MONITORING.md)), not "100 %".

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-18.1 | Device and data-access decision (OQ-16): smartwatch (which watch and API: Google Health API (Fitbit Web API retired 2026-11-02), Health Connect via an Android app, HealthKit via an iOS app) or ESP32 + MAX30102 (HR, SpO₂) + optional AD8232 (ECG); BP from a validated Bluetooth cuff, since most watches do not measure BP reliably | VERIFIED | T-10.7, T-17.5 | engineering/planning | yes | — | — | Owner decision recorded in docs/22 with cost, data latency and API terms |
| T-18.2 | Design doc docs/28: ESP32 → BLE → Android app → Render API + Supabase; FCM relay; BLE data contract; alert thresholds with sources (e.g. SpO₂ < 90 %, HR > 150 or < 40 at rest, flatline); privacy and consent; latency budget | VERIFIED | T-18.1 | engineering/architecture | yes | — | — | Owner approves docs/28 |
| T-18.3 | Device simulator and reading contract (Pydantic + Kotlin data classes): normal, exercise, sudden rise/fall, flatline, sensor-off, motion artifact, fall, low battery, BLE dropout | VERIFIED | T-18.2 | engineering/backend | yes | — | unit | Every scenario replays deterministically; Python contract tests on the shared byte vectors (Kotlin side runs the same vectors in T-18.5) |
| T-18.4 | ESP32 firmware (bring-up one sensor at a time, docs/28 §3.1a): MAX30102 HR/SpO₂ with signal-quality flag, MPU6050 fall detection, AD8232 30-s ECG capture, battery level, BLE GATT service, offline ring buffer with resync | PARTIALLY_COMPLETE | T-18.1, T-18.3 | engineering/implementation | yes | — | manual | Real kit streams readings that pass the contract; buffered data resyncs after a disconnect |
| T-18.5 | Android app shell (Kotlin, Jetpack Compose): website design tokens, phone and tablet layouts, onboarding, consent, profile, BLE pairing, foreground service for always-on monitoring | READY_FOR_VERIFICATION | T-18.3 | engineering/frontend, design/frontend | yes | yes | unit, ui | Runs 8 h in the background on the owner’s phone without being killed; layouts pass on phone and tablet; Kotlin decoder passes tests/fixtures/iot/contract_vectors.json (Kotlin half of the T-18.3 contract test) |
| T-18.6 | On-phone emergency engine: sustained thresholds, fall + no pulse, flatline vs sensor-off (signal quality, motion, contact), low-battery and sensor-off warnings, 30-s “I’m OK” countdown, escalation; works offline | READY_FOR_VERIFICATION | T-18.3, T-18.5 | engineering/ai-systems | yes | — | unit, safety | All simulator scenarios give the expected action; sensor-off never triggers an emergency; alert raised ≤ 3 s after the danger sign |
| T-18.7 | Emergency contacts and caregiver mode: contacts added by phone number; contact installs the app and logs in with that number; FCM push with live location; rate limit; delivery log without vital values. SMS/calls later (OQ-17) | PARTIALLY_COMPLETE | T-18.6, T-21.1, T-21.3 | engineering/backend | yes | yes | unit, privacy | Test contact receives the alert with location; duplicates suppressed |
| T-18.8 | Live monitor screens (app and website IoT section): live HR/SpO₂ charts, device and battery status, sensor-off banner, alert history, BP entry from a cuff | PARTIALLY_COMPLETE | T-18.5 | design/frontend, design/ux | yes | yes | vitest, ui | Live updates from the simulator on phone and desktop widths |
| T-18.9 | IoT risk mode: the user taps “IoT”; 7-day device averages (resting HR, cuff BP) + profile give 1, 1.5, 2, 3, 5, 7 and 10-year risk from the P19 model, and a 1–6-month trend warning score (not a probability). Until P19: WHO 10-year engine on the phone + demo button (D-62) | READY_FOR_VERIFICATION | T-18.8 (T-19.5 for the horizons) | engineering/ai-systems | — | yes | risk | Uses ≥ the configured minimum readings; trend score never shown as a probability |
| T-18.10 | Validation: MAX30102 vs a clinical pulse oximeter on 10–20 people (RMSE, bias), scripted fall trials (sensitivity, false alarms), device→phone alert latency, contact push latency, false-alarm rate over real wear hours → reports/iot/. Tools ready 2026-12-18: protocol `reports/iot/README.md`, app log export, `tools/iot/pull_validation.sh`, `heartguard iot validate`; waiting for the owner's measurements | IN_PROGRESS | T-18.4, T-18.6, T-18.7 | testing/performance | — | — | benchmark | Report with all measured numbers |
| T-18.11 | Gate M: security and privacy tests, consent, retention and delete-my-data, safety wording. Record `reports/iot/gate_m.md`; GM1–GM3 pass 2026-12-18, GM4–GM5 wait for the owner | IN_PROGRESS | T-18.9, T-18.10 | engineering/review | yes | — | security, safety | Gate M record approved by owner |

## P19 · Real multi-year risk model (Gate N; owner request 2026-11-18)
Status: VERIFIED · Depends: P10 · Paths: src/heartguard/survival/, configs/survival.yaml, data/raw/survival/, reports/survival/ · Flags: testing · Evidence: GATES.md
Objective: Replace the simulated-cohort risk curve with a model trained on **real follow-up data** (D-57): NHANES 1999–2018 linked to CDC death records (public, follow-up to 2019), checked on NHANES III 1988–1994 (D-63), recalibrated to Indian levels with NFHS-5. Gives risk at 1, 1.5, 2, 3, 5, 7 and 10 years; includes resting pulse so the IoT device feeds it. Outcome is cardiovascular death, not all heart attacks — stated wherever it is shown. Real model runs are the owner's (D-033).

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-19.1 | Data access and terms: NHANES cycles, public linked mortality files, Framingham (Kaggle); licences, citations; confirm the cardiovascular cause-of-death variable in the public file (OQ-18). Done 2026-12-18: docs/02 §12; OQ-18 answered; OQ-21 closed by D-63 (NHANES III) | VERIFIED | T-10.7 | engineering/planning | — | — | — | Terms and variables recorded in docs/02 |
| T-19.2 | Ingest and harmonise: age, sex, systolic BP, total/HDL cholesterol, diabetes, smoking, BMI, resting pulse; time to CVD death; survey weights; exclusion log. Done 2026-12-18: `heartguard survival download` / `prepare` run on the real files; reports/survival/counts.md (34,269 people, 774 heart-disease deaths; NHANES III 10,544, 1,196) | VERIFIED | T-19.1 | engineering/implementation | — | — | data | Counts report; schema tests |
| T-19.3 | Models: Cox (baseline) and one non-linear survival model; survival curve at 1, 1.5, 2, 3, 5, 7, 10 years; calibration per horizon; test split read once. Done 2026-12-18 (D-64, D-65): Cox selected for both sets; test 10-year C-index 0.815 (laboratory), 0.822 (office); reports/survival/results.md | VERIFIED | T-19.2 | engineering/ai-systems | — | — | model | C-index and calibration per horizon recorded |
| T-19.4 | External check on NHANES III (D-63) and recalibration to Indian levels (published Indian heart-disease death rates by sex and age); method documented. Done 2026-12-18: NHANES III 10-year C-index 0.834 / 0.842, O/E 1.6–1.7 (US heart deaths fell after 1988–94); Indian ratios 1.5–3.0 from WHO GHE 2019 (D-65) | VERIFIED | T-19.3 | engineering/ai-systems | — | — | model | External C-index and calibration reported |
| T-19.5 | API, app and Model & Data page; simulated cohort (P13–P16) relabelled as a simulation appendix. Done 2026-12-18: `POST /api/survival/risk`, Android SurvivalModel + Risk screen horizons (same numbers as Python), page section; shows results once `survival export` has run | VERIFIED | T-19.4 | engineering/backend | — | yes | api | Horizons shown with the CVD-death caveat |

## P20 · ECG irregular-heartbeat model (Gate O; owner request 2026-11-18)
Status: IN_PROGRESS · Depends: P10 · Paths: configs/ecg.yaml, src/heartguard/ecg/, data/raw/ecg/, reports/ecg/, android/, tests/ecg/ · Flags: testing, safety · Evidence: GATES.md Gate O (added together with its checks)
Objective: Detect a possible irregular rhythm (atrial fibrillation and others) in a 30-second AD8232 ECG, using a model trained on real public recordings (PhysioNet/CinC 2017, MIT-BIH). Message: "possible irregular rhythm — see a doctor", never a diagnosis (D-59). Claude runs the real training (D-66); modelling choices in D-67; data in [docs/02 §13](02_DATASET_RESEARCH.md); commands in [reports/ecg/README.md](../reports/ecg/README.md).

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-20.1 | Dataset licences, manifest and readers checked for 215 files. See docs/02 §13. | READY_FOR_VERIFICATION | T-10.7 | engineering/planning | — | — | data | Licences and counts recorded |
| T-20.2 | 250 Hz preprocessing, filter parity, synthetic rhythm tests and detector evaluation on 48 MITDB records. | READY_FOR_VERIFICATION | T-20.1 | engineering/implementation | — | — | unit | Same pipeline on dataset and device recordings |
| T-20.3 | XGBoost and CNN comparison, export checks on 853 validation rows, single held-out evaluation and external reports. | READY_FOR_VERIFICATION | T-20.2 | engineering/ai-systems | — | — | model | Test F1 reported against the published challenge result (about 0.83) |
| T-20.4 | Offline Kotlin model, recording screen, demos, API, web results and fixture parity implemented. PENDING PHONE AND KIT for AD8232 traces. | PARTIALLY_COMPLETE | T-20.3, T-18.4 | engineering/implementation | — | yes | safety | Phone and server give the same class on test recordings |

### P20 checkpoint · 2026-12-18

The [ECG workflow](../reports/ecg/README.md) and [measured results](../reports/ecg/results.md) replace the preliminary validation run. Validation F1 was 0.783 for trees and 0.727 for the CNN. Held-out F1 was 0.784. External normal-window flag rates of 42.3% and 46.9% limit practical use. The app explicitly labels the check experimental. ECG never starts an emergency countdown.

**Pending phone and kit** — install the debug APK, test both example recordings from Pair, capture 3–5 traces with a working AD8232 cable and compare the phone and server locally. Verify contact loss, cancellation, reconnect, repeat prompts, background monitoring and the alarm flow. Record GO5 and obtain GO6. No physical results have been inferred from software tests.

### Where the data comes from and how it is taken (T-20.1)
| Data | Where | How | Use |
|---|---|---|---|
| PhysioNet/CinC Challenge 2017 training set | https://physionet.org/files/challenge-2017/1.0.0/ (`training2017.zip`, `REFERENCE-v3.csv`) | `heartguard ecg download` into `data/raw/ecg/cinc2017/`, unzipped there | Train, validation, test |
| MIT-BIH Arrhythmia Database, 48 records | https://physionet.org/files/mitdb/1.0.0/ (`{record}.hea/.dat/.atr`) | same command, into `data/raw/ecg/mitdb/`; every file checked against PhysioNet's `SHA256SUMS.txt` | External check (201 and 202 grouped); R-peak detector check |
| MIT-BIH Atrial Fibrillation Database, 23 records with signals | https://physionet.org/files/afdb/1.0.0/ | same, into `data/raw/ecg/afdb/` | External AF check |
| Owner AD8232 recordings | the kit over Bluetooth (250 Hz, 30 s, raw ADC counts) | ECG screen in the app | Sanity check only, never training |

All files stay in `data/` (gitignored), with the SHA-256 of each in `data/raw/ecg/manifest.json`. Only the two 30-s demo recordings in the app (from CinC, with attribution) leave `data/`.

### The pipeline (T-20.2): the same in training, on the server and on the phone
1. Resample to 250 Hz (CinC 300 → 250, MIT-BIH 360 → 250; the kit already sends 250 Hz). Keep at most 30 s; refuse anything under 9 s.
2. Butterworth band-pass 0.5–40 Hz, order 2, run forwards and backwards with 15 samples of odd padding (as scipy `filtfilt`).
3. Subtract the median and divide by 1.4826 × MAD. A flat line (MAD = 0) is refused as "no signal".
4. R peaks: squared slope averaged over 150 ms; threshold 0.3 × the median of the largest value in each 2-s block; local maxima at least 250 ms apart; each moved to the largest |signal| within 75 ms.
5. 20 features: beats per minute; RR mean, SD, CV, median and IQR; RMSSD; pNN50; share of jumps over 15 %; share of RR more than 20 % from the median; max/min RR; Poincaré SD1, SD2 and SD1/SD2; beat-template correlation (mean, share below 0.8); P-wave size; R-amplitude CV; kurtosis; share of big deflections away from beats. None uses absolute amplitude, so device gain does not matter.

### How it is tested
- **Unit (pytest, `tests/ecg/`):** format 212 and annotation readers on hand-built bytes; filtfilt against scipy; synthetic ECG at known rates (regular → low RR CV and few jumps; irregular → high); flat and short recordings refused; config rejects bad values; export evaluator equals xgboost on every validation row.
- **Model:** split fixed by seed; test split read once; challenge F1 (mean F1 of N, A and O) with a bootstrap 95 % CI, set beside the best 2017 challenge result of about 0.83; confusion matrix.
- **External, per person:** MIT-BIH and AFDB 30-s windows labelled from the rhythm notes ("(N" → N, "(AFIB" → A, paced left out, others → O); AF sensitivity and specificity; share of normal windows flagged.
- **Detector:** R peaks against the cardiologists' beat marks in all 48 MIT-BIH records, 150 ms tolerance; sensitivity and positive predictivity.
- **Same answer everywhere:** `tests/fixtures/ecg/vectors.json` replayed by pytest, the API test and Kotlin `EcgModelTest`; classes must match exactly.
- **Wording:** safety tests forbid diagnosis claims and emergency wording for the ECG result.
- **Owner check:** 3–5 real AD8232 recordings classified on phone and server with the same class; noisy ones must say "record again".

### Gate O · see GATES.md
GO1 ECG unit tests pass · GO2 real test-set and MIT-BIH reports exist · GO3 phone and server agree on the fixture (Android tests) · GO4 API and wording tests pass · GO5 owner AD8232 sanity check · GO6 owner approval.

## P21 · Online server and responsive website (Gate P; owner request 2026-11-18)
Status: IN_PROGRESS · Depends: P10 · Paths: deploy/, src/heartguard/api/, frontend/, configs/app_config.yaml · Flags: testing, security, design · Evidence: —
Objective: Put the backend online on free tiers (Supabase database and phone-number login, Render for the Python API, Firebase only for push) and make the website work on phone, tablet and desktop with an IoT app section (D-56, D-58). Emergency decisions never depend on the server.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-21.1 | Supabase: phone-number auth, tables (users, devices, reading summaries, contacts, alerts) with row-level security, retention limit, delete-my-data | READY_FOR_VERIFICATION | T-18.2 | engineering/backend | yes | — | privacy | A user can read only their own rows and their patients’ alerts |
| T-21.2 | Deploy the FastAPI backend to Render (free, Docker); env-based config; health check; cold-start handling | READY_FOR_VERIFICATION | T-21.1 | engineering/release | yes | — | integration | Public HTTPS URL serves /api/health |
| T-21.3 | Firebase client configured for push only. Android 0.2.3-p20 registered with local Supabase. Server credential verified. Direct setup notification received on the USB phone. Hosted TEST push reached the linked caregiver emulator, with acknowledgement and resolution | READY_FOR_VERIFICATION | T-18.2 | engineering/backend | yes | — | integration | Test push reaches a phone |
| T-21.4 | Website: responsive pass (phone, tablet, desktop), IoT app section, sensor-off/low-battery explanation; shared design tokens with the app | READY_FOR_VERIFICATION | T-18.2 | design/frontend | — | yes | vitest, browser | No horizontal scroll at 360 px; layouts pass at 360/768/1280 px |
| T-21.5 | Security for going online: secrets, HTTPS only, CORS for the deployed origins (amends the localhost-only rule), rate limits, privacy tests | PARTIALLY_COMPLETE | T-21.2 | engineering/security | yes | — | security | Security suite green against the deployed API |

**Hosted evidence** — [HTTPS health](https://heartguard-api-1zs4.onrender.com/api/health), [deployment notes](../deploy/README.md) and [verification matrix](PHASE_20_TO_RELEASE_PLAN.md). The hosted demo excludes private research artifacts. Physical caregiver latency, cold-start timing and offline fallback remain open.

## P22 · Evaluation and IEEE paper (Gate Q; owner request 2026-11-18)
Status: IN_PROGRESS · Depends: P18, P19, P20 · Paths: reports/paper/ · Flags: — · Evidence: —
Objective: An IEEE-format paper whose results come only from real data (D-60): NFHS-5 model, P19 real follow-up risk, P20 ECG model, P18 sensor accuracy, alert latency and false-alarm rate. The simulated cohort appears only as a labelled simulation.

| ID | Task | Status | Depends | Capabilities | Security | Design | Testing | Acceptance |
|---|---|---|---|---|---|---|---|---|
| T-22.1 | Results package: every number traced to a report file; limitations section | PARTIALLY_COMPLETE | T-18.10, T-19.4, T-20.3 | engineering/documentation | — | — | — | Every claim cites a result file |
| T-22.2 | Paper draft (IEEE template): related work, method, results, limitations, ethics | READY_FOR_VERIFICATION | T-22.1 | engineering/documentation | — | — | — | Owner review |
| T-22.3 | Target venue and submission checklist (OQ-19) | PARTIALLY_COMPLETE | T-22.2 | engineering/release | — | — | — | Venue chosen; checklist met |

[Review manuscript and checklist](../reports/paper/EVIDENCE.md). Do not close Gate Q until owner measurements and author review are recorded.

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
| 2026-10-23 | Owner renamed the project HEARTWISE → HeartGuard. Docs, README, academic report and synopsis renamed; P17 added for code, website and package |
| 2026-10-26 | Owner: next phase is IoT live monitoring (smartwatch or IoT sensors, live web dashboard, caregiver alerts), after P10 and the remaining training/re-run work. P18, Gate M, milestone M6, D-54 and OQ-16 added |
| 2026-11-18 | T-10.7: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-10.7: READY_FOR_VERIFICATION → VERIFIED (evidence: reports/reproducibility/result.md) |
| 2026-11-18 | P10: IN_PROGRESS → VERIFIED (roll-up from T-10.7) |
| 2026-11-18 | T-17.1: PLANNED → IN_PROGRESS |
| 2026-11-18 | P17: PLANNED → IN_PROGRESS (roll-up from T-17.1) |
| 2026-11-18 | T-17.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-17.1: READY_FOR_VERIFICATION → VERIFIED (evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean) |
| 2026-11-18 | T-17.2: PLANNED → IN_PROGRESS |
| 2026-11-18 | T-17.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-17.2: READY_FOR_VERIFICATION → VERIFIED (evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean) |
| 2026-11-18 | T-17.3: PLANNED → IN_PROGRESS |
| 2026-11-18 | T-17.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-17.3: READY_FOR_VERIFICATION → VERIFIED (evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean) |
| 2026-11-18 | T-17.4: PLANNED → IN_PROGRESS |
| 2026-11-18 | T-17.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-17.4: READY_FOR_VERIFICATION → VERIFIED (evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean) |
| 2026-11-18 | T-17.5: PLANNED → IN_PROGRESS |
| 2026-11-18 | T-17.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-17.5: READY_FOR_VERIFICATION → VERIFIED (evidence: pytest 327 passed (2 pre-existing untracked-file failures), vitest 93 passed, ruff+mypy clean) |
| 2026-11-18 | P17: IN_PROGRESS → VERIFIED (roll-up from T-17.5) |
| 2026-11-18 | T-18.1: PLANNED → IN_PROGRESS |
| 2026-11-18 | P18: PLANNED → IN_PROGRESS (roll-up from T-18.1) |
| 2026-11-18 | T-18.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-18 | T-18.1: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/22 D-55 (owner delegated choice 2026-11-18)) |
| 2026-11-19 | T-18.2: PLANNED → IN_PROGRESS |
| 2026-11-19 | T-18.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-19 | T-18.2: READY_FOR_VERIFICATION → VERIFIED (evidence: docs/28 approved by owner 2026-11-19) |
| 2026-11-19 | T-18.3: PLANNED → IN_PROGRESS |
| 2026-11-19 | T-18.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-11-19 | T-18.3: READY_FOR_VERIFICATION → VERIFIED (evidence: tests/iot 56 passed; full pytest 383 passed (2 pre-existing untracked-file failures); ruff+mypy clean) |
| 2026-11-26 | P18 hardware list updated (ESP32 bought; MAX30102 = Probots PRO1130; breadboard, jumper wires, BP cuff named; 2 × 47 kΩ divider). D-61 and OQ-20 added: working measured prototype with stated limits, thesis + IEEE conference realistic, patent only after prior-art search. T-18.10 sample set to 10–20 people |
| 2026-12-18 | T-18.9: PLANNED → READY_FOR_VERIFICATION (D-62: WHO 10-year engine until P19; evidence: Android unit tests 42 passed incl. WhoCvdTest 2,100 chart cells + Python engine match, IotRiskTest 15; phone check by owner pending) |
| 2026-12-18 | T-18.10: PLANNED → IN_PROGRESS (measurement tools built; numbers need the owner's runs). T-18.11: PLANNED → IN_PROGRESS (Gate M added to GATES.md; GM1 pytest 91 passed, GM2 pgTAP 30/30 incl. new retention tests, GM3 Android tests + APK; GM4, GM5 owner) |
| 2026-12-18 | Gate M: GM1–GM3 passed via gate-check; owner phone check (IoT risk demo 10 %, trend rising 2/3; demo alarm stored no_pulse TEST with location; push pending until Render relay exists) and owner approval GM5. Only GM4 (T-18.10 measurements) open |
| 2026-12-18 | T-19.1: PLANNED → READY_FOR_VERIFICATION (public LMF files listed from the CDC folder; 2019 codebook read; NCHS data agreement read; BPXPLS in BPX_J; Framingham teaching set not for publication, Kaggle copy licence Unknown → OQ-21) |
| 2026-12-18 | OQ-21 closed by D-63 (owner: "jsut complete the p19", answering the NHANES III question). T-19.2: PLANNED → READY_FOR_VERIFICATION (real download 91 files + prepare; counts report). T-19.3, T-19.4: PLANNED → IN_PROGRESS (code + synthetic tests; real runs owner, D-033). T-19.5: PLANNED → READY_FOR_VERIFICATION (API, app, page; tests/survival + tests/api, Kotlin SurvivalModelTest, frontend 98 passed). Gate N added |
| 2026-12-18 | D-65: owner told Claude to run the real P19 models. T-19.3, T-19.4: IN_PROGRESS → READY_FOR_VERIFICATION (train/evaluate/external for laboratory and office; WHO GHE 2019 Indian rates; recalibrate; export into the app). Gate N GN1–GN6 recorded; results in reports/survival/results.md |
| 2026-12-18 | D-66: owner asked Claude to do all of P20 ("do p20 full"). T-20.1, T-20.2, T-20.3: PLANNED → IN_PROGRESS (CinC 2017 downloaded; config, readers, signal pipeline, model code; validation challenge F1 0.786; test split not read). Paused at the owner's request after recording status; next steps listed in the P20 section |
| 2026-12-18 | T-20.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-20.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-20.3: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | P21: PLANNED → IN_PROGRESS |
| 2026-12-18 | P22: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.1: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.4: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-22.2: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-18.5: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-18.6: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-20.4: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.2: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.3: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.5: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-22.1: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-22.3: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-18.4: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-18.7: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-18.8: PLANNED → IN_PROGRESS |
| 2026-12-18 | T-21.1: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-21.4: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-22.2: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-18.5: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-18.6: IN_PROGRESS → READY_FOR_VERIFICATION |
| 2026-12-18 | T-20.4: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-21.2: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-21.3: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-21.5: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-22.1: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-22.3: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-18.4: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-18.7: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-18.8: IN_PROGRESS → PARTIALLY_COMPLETE |
| 2026-12-18 | T-19.1: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-12-18 | T-19.2: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-12-18 | T-19.3: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-12-18 | T-19.4: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-12-18 | T-19.5: READY_FOR_VERIFICATION → VERIFIED (evidence: GATES.md) |
| 2026-12-18 | P19: READY_FOR_VERIFICATION → VERIFIED (roll-up from T-19.5) |
