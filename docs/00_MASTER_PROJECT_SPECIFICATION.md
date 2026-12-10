# 00 · HeartGuard — Master Project Specification

> **Authority:** the top-level overview. It summarises and links; detailed rules live in the documents it links to (one authoritative source per topic — see [README.md](README.md)). Documentation phase completed 2026-10-11; **no implementation has started.**

---

## 1. Project definition

| Item | Value |
|---|---|
| Name | HeartGuard |
| Type | Academic AI/ML mini project (small student team) |
| Working title (original) | Confidence-Aware Explainable Machine Learning for Personalized Heart Disease Risk Assessment and What-If Analysis |
| Title (revision 3) | **HeartGuard: Explainable 10-Year Heart Attack and Stroke Risk Prediction for India, with Machine-Learning Insights and What-If Analysis** |
| Title (revision 4, owner 2026-10-23) | **HeartGuard: Heart Attack and Stroke Risk Prediction with What-If Analysis using Machine Learning** |
| Why the title changes | The only large, free, well-documented data support classification of an **existing, self-reported** condition (CHD/angina or heart attack), not future "risk"; "confidence-aware" implies a single confidence score that the project deliberately avoids ([02 §6.2](02_DATASET_RESEARCH.md), D-23) |

**Goal statement (revision 3, D-28):** HeartGuard is an India-focused, explainable heart-health website. It predicts a person's **10-year risk of heart attack or stroke** and their **heart age** from age, sex, smoking, blood pressure, cholesterol and diabetes using the WHO 2019 cardiovascular risk model recalibrated for South Asia, explains which factors drive the risk, and shows What-If changes in concrete numbers. Alongside it, HeartGuard's own machine-learning models (Logistic Regression, Random Forest, XGBoost), trained with full data-quality, calibration and explainability practice on India's NFHS-5 survey, show which measured factors are linked with heart disease in Indian data. A guidance layer gives general advice and a doctor/112 message, never diagnoses or prescribes.

## 2. Problem statement

Typical student "heart disease prediction" projects report accuracy on small or poorly documented datasets and present outputs as personal risk. They hide leakage, miscalibration, target ambiguity, population mismatch and unsafe claims. HeartGuard demonstrates the full responsible-ML lifecycle instead, making each of those issues visible, tested and documented ([01 §2](01_PRD.md)).

## 3. Goals, scope and non-goals

- **Goals G1–G10:** [01 §4](01_PRD.md).
- **In scope (v1):** WHO South-Asia future-risk engine (10-year risk, heart age, factor contributions, What-If) verified against published charts; NFHS-5 India pipeline with provenance and data-quality report; LR/RF/XGBoost comparison; calibration and thresholds; once-only final evaluation with CIs and subgroups; separate reliability checks; SHAP global/local; curated Indian guidance with 112 and a result-aware doctor nudge; two-page website with a dark clinical theme (D-041) (Home with scroll-driven 3D heart and anatomy dissection; Model & Data page) on a local FastAPI backend; automated tests; model card; academic report. **Added 2026-10-18 (D-048):** a simulated 10-lakh Indian cohort (parameters from published studies) to develop and evaluate a 10-year cardiovascular prediction model (P13–P16), labelled as a simulated cohort.
- **Non-goals:** diagnosis/screening/treatment; future-risk prediction from NFHS-5 (future risk comes from the WHO engine, and the cohort model is a simulation study); accounts; databases; cloud deployment; LLM-generated advice; live monitoring ([01 §4](01_PRD.md)).
- **Priorities:** essential (P0), complete demo (P1), optional (P2), future research (P3) — per requirement in [01 §6](01_PRD.md).

## 4. Core requirements (summary)

| Area | Requirement summary | Detail |
|---|---|---|
| Data | Verified provenance, counts, schema validation, documented cleaning, leakage audit, reconciled exclusions | [04](04_DATA_ARCHITECTURE.md) |
| ML | Stratified 70/10/10/10 split, train-only preprocessing, log-loss selection, calibration on a dedicated split, validation-only thresholds, once-only test evaluation | [05](05_ML_METHODOLOGY.md) |
| Reliability | Validity (block), plausibility (warn), support (warn/withhold), calibration context, no composite confidence | [06](06_RELIABILITY_AND_UNCERTAINTY.md) |
| Explainability & What-If | Non-causal SHAP explanations; achievable-only intervention scenarios; percentage-point deltas; mandatory disclaimers | [07](07_EXPLAINABILITY_AND_WHAT_IF.md) |
| UI | Two-page website, 3D heart, red/white tokens, accessibility, honest empty/error states | [08](08_DESIGN_SYSTEM.md), [09](09_UI_UX_SPECIFICATION.md) |
| Safety | No diagnosis/prescription/false certainty; emergency panel; curated references | [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md) |
| Security & privacy | No input storage/logging/transmission; verified artifacts; pinned dependencies | [11](11_SECURITY_AND_PRIVACY.md) |

## 5. Key constraints

Local execution on an Apple-Silicon laptop with ~16 GB RAM; open-source tools only; no paid services; public data only; documentation-first gated process; medical safety and scientific validity are non-negotiable.

## 6. Main decisions

| ID | Decision | Status |
|---|---|---|
| D-28 | Indian-only: WHO South-Asia 10-year risk engine (BP, cholesterol) + own ML on NFHS-5 India; BRFSS retired | CONFIRMED (owner) |
| D-29 | Result = 10-year risk + heart age + main factors; What-If in numbers; no yes/no verdict, no life-expectancy | CONFIRMED |
| D-03 | 500k evaluated on usable labelled rows; never inflated | CONFIRMED |
| D-05 | Stratified 70/10/10/10 split + held-out-states check | PROVISIONAL |
| D-08 | No database in v1 | CONFIRMED |
| D-13 | No binary verdict in the UI | PROVISIONAL |
| D-14 | No composite confidence score | CONFIRMED |
| D-25 | Website (Three.js, GSAP, Lenis) + FastAPI; supersedes D-19 | CONFIRMED |
| D-26 | Check-up nudge only; never medication advice | CONFIRMED |

Full register (D-01 … D-23) and open questions (OQ-01 … OQ-10): [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).

## 7. Architecture in one paragraph

A WHO 2019 South-Asia risk engine computes 10-year risk, heart age and What-If ([25](25_FUTURE_RISK_ENGINE.md)). Offline CLI pipelines (`heartguard data/train/evaluate/report`) turn verified NFHS-5 files into a validated model frame, compare models on fixed splits, calibrate, evaluate once and write hash-verified artifacts and JSON reports. A local FastAPI service exposes typed services to a red/white website (3D heart, anatomy, check, result, What-If, guidance; technical metrics on a separate Model & Data page). The services that validate input, run reliability checks, predict with the same serialized pipeline, explain with SHAP, run constrained scenarios and serve curated guidance; it fails closed and stores nothing ([03](03_SYSTEM_ARCHITECTURE.md), [13](13_REPOSITORY_STRUCTURE.md)).

## 8. Implementation boundaries

- No implementation before owner authorisation (T-0.6).
- Schema-dependent work (feature schema, form, plausibility rules, What-If set, UI copy) waits for Gates A/B.
- Test set used once; calibration never on test; preprocessing fitted on train only.
- Optional work (P11) only after Gate J or with explicit approval.

## 9. Final acceptance criteria

v1 is accepted when Gates A–J are passed with evidence and the criteria in [23](23_ACCEPTANCE_CRITERIA.md) are met, including: reconciled data-quality report with explicit 500k verdict; reproducible model comparison; calibration and once-only final evaluation with CIs; reliability, explanation and What-If tests passing; zero safety-scan violations; privacy tests passing; UAT completed; documentation consistent with the implementation; clean reproducibility re-run.
