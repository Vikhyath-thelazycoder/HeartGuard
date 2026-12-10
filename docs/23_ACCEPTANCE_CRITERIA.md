# 23 · Acceptance Criteria and Traceability

> **Authority:** acceptance criteria (AC-…) for the finished HeartGuard v1 and the requirement-to-test traceability matrix. Requirements: [01](01_PRD.md). Tasks and gates: [16](16_IMPLEMENTATION_PLAN.md), [17](17_TASK_BACKLOG.md). Criteria are measurable or explicitly qualitative where measurement is not yet possible. **None are met yet.**

---

## 1. Data-quality acceptance

| ID | Criterion |
|---|---|
| AC-DQ-01 | Each raw source has `SOURCE.json` with URL, retrieval date, SHA-256 and a record count equal to CDC's published count (433,323 / 457,670) — or the mismatch is explained and approved at Gate A. |
| AC-DQ-02 | Interim extracts contain exactly the schema-listed columns; extraction peak memory recorded. |
| AC-DQ-03 | Every excluded row has a reason code; raw total = retained + Σ exclusions (exact). |
| AC-DQ-04 | No exclusion rule removes > 5 % of rows without an acknowledgement entry. |
| AC-DQ-05 | Automated leakage checks pass; manual checklist (L4, L7) signed at Gate B. |
| AC-DQ-06 | Data-quality report JSON validates against its schema and its counts match the processed data. The usable labelled count is stated explicitly and every usable labelled row is used (D-045). |

## 1a. Future-risk engine acceptance (Gate R)

| ID | Criterion |
|---|---|
| AC-RK-01 | Coefficients double-transcribed with source references; checksum test passes. |
| AC-RK-02 | ≥ 20 published South-Asia chart cells (lab and non-lab) reproduced exactly at band level; India's region confirmed. |
| AC-RK-03 | Heart age inverse-consistency test passes; reference profile documented with source (OQ-12). |
| AC-RK-04 | Factor contributions sum to the linear predictor difference; wording passes safety scan. |
| AC-RK-05 | What-If shows risk before/after in percentage points and heart age before/after in years; no life-expectancy output exists anywhere. |

## 2. ML acceptance

| ID | Criterion |
|---|---|
| AC-ML-01 | Split assignment is deterministic for a seed; partitions are disjoint; prevalence per split within ±0.5 percentage points of overall; per-split counts reported. |
| AC-ML-02 | LR, RF, XGBoost and dummy baselines trained on the same `split_id` and preprocessing contract. |
| AC-ML-03 | Each experiment record contains all fields in FR-ML-03. |
| AC-ML-04 | Calibrator fitted only on calibration split (test-enforced); validation calibration before/after reported. |
| AC-ML-05 | Thresholds computed from validation only; report labels them experimental. |
| AC-ML-06 | Final evaluation run exactly once per model version; metrics include 95 % bootstrap CIs; subgroups with < 100 positives suppressed. |
| AC-ML-07 | Held-out-states results and descriptive women/men and regional shift reported; no "live monitoring" claims. |

## 3. Functional / assessment acceptance

| ID | Criterion |
|---|---|
| AC-AS-01 | Form fields equal the feature schema (automated equality test). |
| AC-AS-02 | Each invalid-input fixture is rejected with a field-level message and no model call. |
| AC-AS-03 | Inference loads only hash-verified artifacts; tampered artifact refused. |
| AC-AS-04 | Result shows probability, base rate, calibration context, reliability checklist, explanation (or unavailable state) and caveat panel. |
| AC-AS-05 | Three demo profiles validate and run. |

## 4. Reliability acceptance

| ID | Criterion |
|---|---|
| AC-RL-01 | Reliability shown as separate checks; no composite score or "% reliable/confident" anywhere (safety scan). |
| AC-RL-02 | Plausibility fixtures produce warnings and still return a probability. |
| AC-RL-03 | `outside_support` fixture withholds probability with explanation; missing reference profile disables assessment. |
| AC-RL-04 | Calibration context matches the final-evaluation bin table. |
| AC-RL-05 (P2) | Anomaly detector firing rate on test reported; detector never blocks. |
| AC-RL-06 (P2) | Uncertainty range displayed only with its scope statement. |

## 5. Explainability acceptance

| ID | Criterion |
|---|---|
| AC-XP-01 | Global SHAP computed on validation sample (not test) and displayed with scale note. |
| AC-XP-02 | Local explanation additivity within 1e-4; one row per original feature; failure shows "explanation unavailable". |
| AC-XP-03 | All explanation text produced from approved templates; no causal verbs (safety scan). |

## 6. What-If acceptance

| ID | Criterion |
|---|---|
| AC-WI-01 | Base input unchanged after any scenario (test). |
| AC-WI-02 | Disallowed features/directions not offered and rejected if forced. |
| AC-WI-03 | Sensitivity mode visually and textually separate. |
| AC-WI-04 | Mismatched model version/pipeline hash → scenario refused. |
| AC-WI-05 | Δ shown in percentage points with one decimal; formatting test cases in [07 §2.5](07_EXPLAINABILITY_AND_WHAT_IF.md) pass. |
| AC-WI-06 | Five disclaimers present whenever a comparison is shown. |
| AC-WI-07 (P2) | Relative change only when base ≥ 0.01. |

## 7. Security and privacy acceptance

| ID | Criterion |
|---|---|
| AC-SEC-01 | No secrets or data files in the repository (scan + `check-added-large-files`). |
| AC-SEC-02 | No user input values in logs, disk or network during the integration test (log capture + fs spy). |
| AC-SEC-03 | Artifact path traversal and hash-mismatch tests pass. |
| AC-SEC-04 | `pip-audit` shows no unresolved high/critical findings at release (or each is documented with justification). |
| AC-SEC-06 | Local API binds 127.0.0.1, rejects other origins (CORS), rejects bodies > 16 KB, never logs request bodies (API tests). |
| AC-SEC-05 | No dynamic value is rendered as HTML: the website sets text with `textContent` only (no `innerHTML`/`insertAdjacentHTML`/`document.write`, `frontend/tests/security.test.js`), the API returns JSON only (`tests/security/test_repo_hygiene.py`), and the built bundle loads nothing from other origins (static scans; originally worded for Streamlit, updated for D-25). |

## 8. Safety acceptance

| ID | Criterion |
|---|---|
| AC-SF-01 | Banned-phrase scan passes over all user-visible text. |
| AC-SF-02 | No binary verdict, gauge or red/green probability colouring (frontend test + review). |
| AC-SF-03 | Footer disclaimer + NFHS-5 and WHO-model attribution on every page. |
| AC-SF-04 | Every critical-failure fixture shows an error state and no probability. |
| AC-HG-01 | Every guidance reference has all required fields and was opened/verified by a team member (date recorded). |
| AC-HG-02 | Each topic card shows organisation, link and last-checked date. |
| AC-HG-03 | Emergency panel renders on Assessment and Guidance pages even when the model is unavailable. |
| AC-HG-04 | Guidance content identical for low- and high-output fixtures. |
| AC-HG-05 | Staleness test warns when last check > 12 months. |

## 9. UI acceptance

AC-UI-01 … AC-UI-07 are defined per section/page in [09](09_UI_UX_SPECIFICATION.md). Additionally: AC-UI-08 — token contrast ratios in [08 §2](08_DESIGN_SYSTEM.md) are re-verified by an automated test reading `frontend/src/styles/tokens.css`; AC-UI-09 — 3D heart meets the performance budget in [08 §5](08_DESIGN_SYSTEM.md) on the reference machine (benchmark) and the no-WebGL / reduced-motion fallbacks work; AC-UI-10 — the India notice (data from U.S. adults) appears in the check section and on Model & Data.

## 10. Documentation acceptance

| ID | Criterion |
|---|---|
| AC-DOC-01 | [README.md](README.md) index links every document; no broken relative links (link check). |
| AC-DOC-02 | Each major decision appears with rationale only in [22](22_DECISIONS_AND_OPEN_QUESTIONS.md); other docs reference IDs. |
| AC-DOC-03 | After implementation, docs are updated to match actual behaviour (T-10.4); model card generated from reports. |
| AC-DOC-04 | Academic report includes methodology, results with CIs, limitations and reproducibility instructions. |

## 11. Traceability matrix

| Requirement | Component(s) | Doc section | Task(s) / Gate | Tests | Acceptance |
|---|---|---|---|---|---|
| FR-RK-01…05 | `heartguard.risk.who_cvd`, `api` `/api/risk` | [25](25_FUTURE_RISK_ENGINE.md) | T-7.0a, T-7.0b / R | risk-engine tests | AC-RK-01…05 |
| FR-DP-01 | `data.ingestion` | [04 §3](04_DATA_ARCHITECTURE.md) | T-2.3 / A | provenance tests | AC-DQ-01 |
| FR-DP-02 | `data.ingestion` | [04 §4](04_DATA_ARCHITECTURE.md) | T-2.3 / A | extraction tests | AC-DQ-02 |
| FR-DP-03 | `data.validation`, `.cleaning`, `.harmonization` | [04 §7–8](04_DATA_ARCHITECTURE.md) | T-3.1, T-3.2 / B | data tests | AC-DQ-03, AC-DQ-04 |
| FR-DP-04 | `data.leakage_audit` | [04 §6](04_DATA_ARCHITECTURE.md) | T-3.3 / B | leakage tests | AC-DQ-05 |
| FR-DQ-01 | `reporting.data_quality_report` | [04 §9](04_DATA_ARCHITECTURE.md) | T-3.4 / B | report schema test | AC-DQ-06 |
| FR-DQ-02…05 | Model & Data page, `ReportService`, `api` | [09 §3](09_UI_UX_SPECIFICATION.md) | T-9.6 / J | frontend + api tests | AC-UI-07 |
| FR-OV-01…04 | Home §A–C, Model & Data overview | [09 §2–3](09_UI_UX_SPECIFICATION.md) | T-9.3, T-9.5, T-9.6 / J | frontend + safety | AC-UI-01, AC-UI-10, AC-SF-03 |
| FR-ML-01 | `data.splitting` | [05 §3](05_ML_METHODOLOGY.md) | T-4.1 / C | split tests | AC-ML-01 |
| FR-ML-02, 03 | `models.train` | [05 §5, §8](05_ML_METHODOLOGY.md) | T-5.1–T-5.5 / D | model tests | AC-ML-02, AC-ML-03 |
| FR-ML-04 | Model & Data page | [09 §3](09_UI_UX_SPECIFICATION.md) | T-9.6 / J | frontend tests | AC-UI-07 |
| FR-ML-05 | `models.calibration` | [05 §10](05_ML_METHODOLOGY.md) | T-6.1 / E | calibration tests | AC-ML-04 |
| FR-ML-06 | `models.thresholds` | [05 §11](05_ML_METHODOLOGY.md) | T-6.2 / E | leakage + unit | AC-ML-05 |
| FR-ML-07 | `models.evaluate` | [05 §12](05_ML_METHODOLOGY.md) | T-6.4 / E | evaluation tests | AC-ML-06 |
| FR-ML-08 | `models.evaluate`, `models.registry`, Model & Data page | [05 §3](05_ML_METHODOLOGY.md), [20 §7](20_REPRODUCIBILITY_AND_MLOPS.md) | T-6.5, T-9.4 | unit + ui | AC-ML-07 |
| FR-AS-01, 02 | `contracts.inputs`, `reliability.input_validation` | [06 §2](06_RELIABILITY_AND_UNCERTAINTY.md) | T-7.1 / F | unit | AC-AS-01, AC-AS-02 |
| FR-AS-03 | `models.registry`, `models.inference` | [03 §5](03_SYSTEM_ARCHITECTURE.md) | T-6.3, T-7.2 | model + security | AC-AS-03, AC-SEC-03 |
| FR-AS-04 | `services.assessment_service`, `api`, Home §C–D | [09 §2](09_UI_UX_SPECIFICATION.md) | T-7.2, T-7.6, T-9.5 | ui + safety | AC-AS-04, AC-SF-02 |
| FR-AS-05 | `configs/app_config.yaml` | [09 §4](09_UI_UX_SPECIFICATION.md) | T-9.5 | unit | AC-AS-05 |
| FR-AS-06 | services, observability | [11 §6, §10](11_SECURITY_AND_PRIVACY.md) | T-7.2, T-10.3 | privacy tests | AC-SEC-02 |
| FR-RL-01…04 | `reliability.*` | [06](06_RELIABILITY_AND_UNCERTAINTY.md) | T-7.3 / F | reliability tests | AC-RL-01…04 |
| FR-RL-05, 06 | `reliability.anomaly`, bootstrap | [06 §4, §6](06_RELIABILITY_AND_UNCERTAINTY.md) | T-11.2, T-11.3 | reliability tests | AC-RL-05, AC-RL-06 |
| FR-XP-01…03 | `explainability.shap_analysis` | [07 Part 1](07_EXPLAINABILITY_AND_WHAT_IF.md) | T-7.4 / G | explain + safety | AC-XP-01…03 |
| FR-WI-01…07 | `simulation.what_if`, `services.scenario_service`, Home §E | [07 Part 2](07_EXPLAINABILITY_AND_WHAT_IF.md) | T-7.5 / H, T-9.6 | whatif + ui | AC-WI-01…07 |
| FR-HG-01…05 | `guidance.*`, Home §F | [15 §5–6](15_MEDICAL_SAFETY_AND_GUIDANCE.md) | T-8.2, T-8.3 / I, T-9.7 | safety + unit | AC-HG-01…05 |
| FR-SF-01…04 | `guidance.safety`, all pages, services | [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md) | T-8.1, T-8.4 / I | safety tests | AC-SF-01…04 |
| NFR-PERF/RES | pipelines, services | [01 §7](01_PRD.md) | T-2.3, T-10.2 | benchmarks | recorded evidence |
| NFR-REP-01 | all pipelines | [20](20_REPRODUCIBILITY_AND_MLOPS.md) | T-10.7 / J | reproducibility check | AC-DOC-03 |
| NFR-A11Y-01 | design system | [08 §2, §9](08_DESIGN_SYSTEM.md) | T-9.1 | token test | AC-UI-08 |
| NFR-SEC/PRV | registry, observability | [11](11_SECURITY_AND_PRIVACY.md) | T-1.3, T-6.3, T-10.3 | security tests | AC-SEC-01…05 |
| NFR-DOC-01 | docs | [README](README.md) | T-0.5, T-10.4 | link check | AC-DOC-01, AC-DOC-02 |
