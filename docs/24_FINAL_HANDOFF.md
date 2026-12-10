# 24 · Final Handoff

> For the implementation agent or developer who picks up HeartGuard. Read this, then [00](00_MASTER_PROJECT_SPECIFICATION.md), then the plan [16](16_IMPLEMENTATION_PLAN.md). You do not need the original conversation.
> **State at handoff (2026-10-11):** documentation phase complete; awaiting owner review (T-0.6). No code, no data downloads, no models, no tests exist.

---

## 1. Project summary

HeartGuard is an academic, India-localised website (3D heart, local FastAPI backend) demonstrating responsible ML end to end on public survey data: governed data, leakage-resistant modelling, calibration, separate reliability checks, non-causal SHAP explanations, constrained What-If analysis, curated health guidance and strict medical-safety wording. It estimates the probability that an adult with a given profile **reported** having been told they had coronary heart disease/angina or a heart attack (BRFSS `_MICHD`). It is not a diagnostic or risk-prediction tool.

## 2. Recommended data and model strategy (revision 3)

- **Future risk (main result):** WHO 2019 CVD risk model, South Asia recalibration — 10-year risk of heart attack or stroke from age, sex, smoking, systolic BP, diabetes, total cholesterol (BMI fallback); plus heart age, factor contributions and What-If ([25](25_FUTURE_RISK_ENGINE.md)). Verified against published charts at Gate R.
- **ML (academic core):** LR / RF / XGBoost trained on **NFHS-5 India** (≈ 825,954 individual interviews — secondary count) to classify self-reported heart disease from measured BP, glucose, BMI, tobacco, alcohol and history ([02 §11](02_DATASET_RESEARCH.md)).
- **Owner action:** register at the DHS Program for NFHS-5 (OQ-11) — blocks the ML data work, not the risk engine or website.
- **Retired:** U.S. BRFSS (kept in [02 §1–10](02_DATASET_RESEARCH.md) as investigated history).

## 3. Architecture summary

Offline CLI pipelines (`heartguard data / train / calibrate / evaluate / report`) → versioned, hash-verified artifacts and JSON reports → local FastAPI service → two-page red/white website (Home: 3D heart, anatomy, check, result, What-If, guidance; Model & Data: technical metrics) calling typed services (validation → reliability → inference → SHAP → What-If; guidance separate). Fail-closed; no database; no stored or transmitted user inputs. See [03](03_SYSTEM_ARCHITECTURE.md), [13](13_REPOSITORY_STRUCTURE.md).

## 4. Implementation order

P1 foundation → P2 data acquisition (**Gate A**) → P3 validation & quality (**Gate B**) → P4 splits & preprocessing (**Gate C**) → P5 training (**Gate D**) → P6 calibration & final evaluation (**Gate E**) → P7 services (**Gates F, G, H**) → P9 UI → P10 integration, UAT, report (**Gate J**). P8 guidance/safety (**Gate I**) runs in parallel from P1. P11 optional. Full graph: [16](16_IMPLEMENTATION_PLAN.md).

## 5. Key decisions

D-28 Indian-only hybrid (WHO South-Asia risk engine + NFHS-5 ML) · D-29 10-year risk + heart age · D-03 honest 500k accounting · D-05 70/10/10/10 split · D-08 no database · D-09 no input storage · D-13 no binary verdict · D-14 no confidence score · D-17 achievable-only What-If · D-18 curated guidance, no LLM · D-21 verified artifact loading · D-22 single plan. Full register: [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).

## 6. Outstanding questions

| ID | Question | Needed before |
|---|---|---|
| OQ-01 | Accept revised title/goal and Task A framing | P9 copy, report |
| OQ-02 | 500k measured on usable labelled rows? | Gate A |
| OQ-03 | DHS terms of use and citation | T-2.1 |
| OQ-04 | Stroke history as a feature? | Gate B |
| OQ-05 | Race/income/education as features? | Gate B |
| OQ-06 | Weighted estimates as primary? | P6 |
| OQ-07 | Emergency number / region | T-8.3 |
| OQ-11 | Owner DHS registration for NFHS-5 | Before P2 |
| OQ-12 | Heart-age reference profile | Gate R |
| OQ-09 | Age representation | T-3.2 |
| OQ-10 | Subgroup display minimum | Gate E |

## 7. Top risks

Target misread as personal risk (R-03); leakage/reverse causation (R-04); SHAP or What-If read causally (R-11, R-12); WHO coefficient errors (R-25), DHS registration delay (R-26), women/men questionnaire differences (R-02); usable count below 500k (R-01); Apple-Silicon dependency issues (R-18); scope creep (R-21). Register: [18](18_RISK_REGISTER.md).

## 8. Readiness assessment

| Area | Ready? | Note |
|---|---|---|
| Problem definition and target | ✅ (pending OQ-01 sign-off) | Evidence-based Task A |
| Dataset strategy | ✅ provisional | Counts/target verified at source level; file-level verification is Gate A |
| Requirements and acceptance | ✅ | FR/NFR/AC with traceability |
| Architecture and contracts | ✅ | Schema-dependent details wait for Gate B |
| Design system / UI | ✅ | Final form fields wait for Gate B |
| Security, privacy, safety | ✅ | Guidance references still to be selected and verified (T-8.2) |
| Plan and backlog | ✅ | 65 tasks, 12 phases, 10 gates (revised 2026-10-11 for the website) |
| Environment | ❌ not yet | T-1.1 must verify library wheels on the reference Mac |

**Verdict:** ready for **implementation-planning review** by the project owner/supervisor. Not yet authorised for implementation.

## 9. Documentation consistency review (T-0.5)

Performed 2026-10-11 by automated link check and targeted cross-document searches.

| Check | Result |
|---|---|
| Relative links in all docs resolve | Pass (after this file was created) |
| Record counts (433,323 / 457,670 / 890,993 / 445,132) appear only as stated in [02](02_DATASET_RESEARCH.md) and consistently elsewhere | Pass |
| Split ratios 70/10/10/10 consistent ([05](05_ML_METHODOLOGY.md), [22](22_DECISIONS_AND_OPEN_QUESTIONS.md), [19](19_CONFIGURATION_AND_SETUP.md)) | Pass |
| Temporal-check definition consistent between D-05 and [05 §3](05_ML_METHODOLOGY.md) | Fixed during review |
| Page structure: originally six Streamlit pages; revised to two-page website (D-25) and all docs updated on 2026-10-11 | Pass after revision |
| Database decision consistent (no DB in v1) | Pass |
| Plan dependency cycle (T-8.4 ↔ P9) | Found and fixed during review |
| AgyLite template docs (PRD.md, TRD.md, ARCHITECTURE.md, DESIGN.md, FEATURES.md, SECURITY.md, SYSTEM_WORKFLOW.md) | Removed — unfilled templates superseded by numbered docs; plan relocated to `16_IMPLEMENTATION_PLAN.md` |
| Unsupported performance claims | None — no metrics stated anywhere |
| Unverified facts | Explicitly marked NOT VERIFIED / SECONDARY |

Known residual items (not contradictions): feature variable names marked *(verify)* in [04 §5](04_DATA_ARCHITECTURE.md); guidance URLs not yet chosen ([15 §6.2](15_MEDICAL_SAFETY_AND_GUIDANCE.md)); dark-theme border contrast unverified ([08 §2.2](08_DESIGN_SYSTEM.md)); library versions unpinned ([19 §8](19_CONFIGURATION_AND_SETUP.md)).

## 10. Explicit next steps for the implementation agent

> **Update 2026-10-18:** steps 1–7 below are done (P0–P6, P12 verified). Current next steps:
> 1. Human steps still open: see the [status board](16_IMPLEMENTATION_PLAN.md) (R3, S2, W4 and UAT, clean re-run).
> 2. P13: close the research gaps in [26 §7](26_SIMULATED_COHORT_RESEARCH.md), write `configs/cohort_simulation.yaml`, get owner approval.
> 3. Then P14 (generator, Gate K), P15 (10-year models, Gate L) and P16 (presentation). Claude runs them (D-049).
>
> Original steps, kept for the record:


1. **Do not start coding until T-0.6 is recorded** (owner approval, OQ-01, OQ-02).
2. T-1.1: create a Python 3.11 venv; verify `xgboost`, `shap`, `fastapi`, `pyarrow` import and Node.js LTS + Vite work on the Apple-Silicon machine; resolve the OpenMP question; pin versions in `requirements.txt`; fill [19 §8](19_CONFIGURATION_AND_SETUP.md).
3. T-1.2 → T-1.4: repository skeleton, config/errors/logging with redaction, test harness (`agylite plan set-status T-1.x IN_PROGRESS` → … → `VERIFIED --evidence <file>`).
4. T-2.0/T-2.1: owner registers at the DHS Program; record DHS terms. Meanwhile build the WHO risk engine (T-7.0a/b) and the website shell (T-9.1–T-9.3).
5. T-2.2: codebook review of both years; produce `configs/feature_schema.yaml` v0 marking every *(verify)* item resolved.
6. T-2.3 → T-2.4: download, checksum, extract, count; report the usable labelled count and the 500k verdict at Gate A.
7. Continue strictly in plan order; update docs when reality differs, and record changes as decisions in [22](22_DECISIONS_AND_OPEN_QUESTIONS.md) and `agylite decide add`.
