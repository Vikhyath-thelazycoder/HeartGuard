# HeartGuard Documentation Index

HeartGuard is an academic, India-focused heart-health website: it predicts **10-year risk of heart attack or stroke** and **heart age** with the WHO 2019 South-Asia risk model (age, sex, smoking, blood pressure, cholesterol, diabetes), explains the drivers, offers What-If in concrete numbers, and shows what HeartGuard's own ML models learned from India's NFHS-5 survey. It is educational — **not a medical device and not a diagnosis**.

**Project status (2026-10-18):** P0–P6 and P12 verified; the website, both engines and the NFHS-5 model are built and evaluated; P7–P10 wait only on human steps (UAT, sign-offs, clean re-run). New track P13–P16: simulated 10-lakh Indian cohort and a 10-year prediction model (D-048). See the [status board](16_IMPLEMENTATION_PLAN.md#status-board-2026-10-18--everything-not-yet-finished).

## Start here

1. [00_MASTER_PROJECT_SPECIFICATION.md](00_MASTER_PROJECT_SPECIFICATION.md) — what, why, scope, key decisions
2. [24_FINAL_HANDOFF.md](24_FINAL_HANDOFF.md) — readiness assessment and exact next steps
3. [16_IMPLEMENTATION_PLAN.md](16_IMPLEMENTATION_PLAN.md) — the single living plan (task status)

## All documents

| # | Document | Authoritative for |
|---|---|---|
| 00 | [Master project specification](00_MASTER_PROJECT_SPECIFICATION.md) | Project definition, scope, boundaries |
| 01 | [PRD](01_PRD.md) | Personas, goals, FR/NFR catalogue, success metrics |
| 02 | [Dataset research](02_DATASET_RESEARCH.md) | Dataset facts, counts, target definition, strategy |
| 03 | [System architecture](03_SYSTEM_ARCHITECTURE.md) | Components, contracts, flows, errors, trust boundaries, stack |
| 04 | [Data architecture](04_DATA_ARCHITECTURE.md) | Lifecycle, provenance, schema strategy, validation, cleaning, leakage |
| 05 | [ML methodology](05_ML_METHODOLOGY.md) | Splits, preprocessing, models, tuning, metrics, calibration, thresholds, evaluation |
| 06 | [Reliability and uncertainty](06_RELIABILITY_AND_UNCERTAINTY.md) | Validity, plausibility, support, withholding, uncertainty |
| 07 | [Explainability and What-If](07_EXPLAINABILITY_AND_WHAT_IF.md) | SHAP design and wording, scenario engine |
| 08 | [Design system](08_DESIGN_SYSTEM.md) | Tokens, typography, components, charts, accessibility |
| 09 | [UI/UX specification](09_UI_UX_SPECIFICATION.md) | Website sections, Model & Data page, journeys, states, acceptance |
| 10 | [Database specification](10_DATABASE_SPECIFICATION.md) | Persistence decision, file manifests, extension path |
| 11 | [Security and privacy](11_SECURITY_AND_PRIVACY.md) | Threat model, controls, privacy statement |
| 12 | [Code style and engineering standards](12_CODE_STYLE_AND_ENGINEERING_STANDARDS.md) | Conventions, tooling, review checklist |
| 13 | [Repository structure](13_REPOSITORY_STRUCTURE.md) | Directory tree, module boundaries, artifact paths |
| 14 | [Testing strategy](14_TESTING_STRATEGY.md) | Test layers, required tests, commands, gates |
| 15 | [Medical safety and guidance](15_MEDICAL_SAFETY_AND_GUIDANCE.md) | Intended use, prohibited claims, wording, emergency handling, references policy |
| 16 | [Implementation plan](16_IMPLEMENTATION_PLAN.md) | Phases, gates, milestones, **task status** |
| 17 | [Task backlog](17_TASK_BACKLOG.md) | Task details, files, tests, acceptance, risks, complexity |
| 18 | [Risk register](18_RISK_REGISTER.md) | Risks and mitigations |
| 19 | [Configuration and setup](19_CONFIGURATION_AND_SETUP.md) | Environment, configs, commands, troubleshooting |
| 20 | [Reproducibility and MLOps](20_REPRODUCIBILITY_AND_MLOPS.md) | Versioning, manifests, seeds, promotion |
| 21 | [Model card template](21_MODEL_CARD_TEMPLATE.md) | Model card structure |
| 22 | [Decisions and open questions](22_DECISIONS_AND_OPEN_QUESTIONS.md) | **All decisions (D-xx) and open questions (OQ-xx)** |
| 23 | [Acceptance criteria](23_ACCEPTANCE_CRITERIA.md) | AC-xx and traceability matrix |
| 24 | [Final handoff](24_FINAL_HANDOFF.md) | Readiness, consistency review log, next steps |
| 25 | [Future risk engine](25_FUTURE_RISK_ENGINE.md) | WHO 2019 South-Asia 10-year risk, heart age, contributions, What-If |
| 26 | [Simulated cohort research](26_SIMULATED_COHORT_RESEARCH.md) | Published parameters, design (ADEMP) and assumptions for the simulated 10-year Indian cohort (P13–P16) |
| 27 | [References](27_REFERENCES.md) | Every published source the project uses: what it gave, where it is used, how well it was checked |
| 28 | [IoT live monitoring](28_IOT_LIVE_MONITORING.md) | P18 design: ESP32 kit, Bluetooth contract, Android app, on-phone emergency engine, caregiver alerts, online services, privacy, validation |
| 30 | [Online alerts setup](30_ONLINE_ALERTS_SETUP.md) | P18 T-18.7: Supabase, Firebase and Render accounts, local phone test, end-to-end caregiver alert check |
| — | [PROJECT_EXPLAINER.md](PROJECT_EXPLAINER.md) | Plain explainer for presenting the project to mentors, slide by slide |
| — | [mockups/](mockups/1_home_hero.png) | Design mockup images: [hero](mockups/1_home_hero.png), [anatomy](mockups/2_home_anatomy.png), [check/result/What-If](mockups/3_home_check_result_whatif.png), [guidance](mockups/4_home_guidance.png), [Model & Data](mockups/5_model_and_data_page.png); sources `home.html`, `model.html` (example values only) |
| — | [PROJECT_DECISIONS.md](PROJECT_DECISIONS.md) | Generated mirror of AgyLite's decision ledger (`.agylite/decisions.yaml`); [22](22_DECISIONS_AND_OPEN_QUESTIONS.md) is authoritative |

## Status vocabulary used in these documents

- **VERIFIED / SECONDARY / NOT VERIFIED** — evidence level of a fact (see [02 §2](02_DATASET_RESEARCH.md)).
- **CONFIRMED / PROVISIONAL / OPEN** — decision status (see [22](22_DECISIONS_AND_OPEN_QUESTIONS.md)).
- **P0–P3** — requirement priority; **P0–P16 phases** use the same letter but are phase IDs in the plan (context makes the meaning clear: "P0 requirement" vs "phase P0").
