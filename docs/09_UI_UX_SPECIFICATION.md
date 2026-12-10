# 09 · UI/UX Specification

> **Authority:** page structure, sections, journeys, states and page acceptance criteria. Visual rules: [08](08_DESIGN_SYSTEM.md). Wording: [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md). Requirements: [01](01_PRD.md).
> **Revision 2 (2026-10-11):** replaces the six Streamlit pages with a two-page website: a scrolling public page and a technical **Model & Data** page (D-25, supersedes D-19). Form fields remain PROVISIONAL until the Gate B feature schema.

---

## 1. Site map

| Route | Page | Audience | Purpose |
|---|---|---|---|
| `/` | **Home** (one long scrolling page) | Everyone | 3D heart → anatomy → the check (BP, cholesterol…) → 10-year risk forecast & What-If → guidance |
| `/model` | **Model & Data** ("settings" page) | Faculty, developers, researchers | Data provenance and quality, record counts, model comparison, accuracy and calibration metrics, thresholds, explanations overview, model versions |

The public page shows only what a visitor needs; all technical numbers (records used, accuracy, calibration, etc.) are on `/model`, linked from the navigation and footer.

## 2. Home page sections

### §A + §B Hero → "Inside the heart" — one continuous 3D scroll scene (D-32)
- **One realistic 3D heart** (look like the owner's reference image) stays on screen from the first view through the anatomy explanation; the page scrolls *around* it (pinned canvas).
- **First view:** red gradient, headline "Know your heart. See your next 10 years.", glass CTA "Start the check" + "Educational tool · not a medical test", the 3D heart beating and slowly turning; "Scroll to explore the heart" cue; "Skip to the check" link.
- **As the user scrolls:** the heart stops, faces forward and slowly opens up part by part; each part lights up and its name + one-line function fades in next to it:
  1. Superior/inferior vena cava — "brings used blood back to the heart"
  2. Right atrium — "collects blood returning from the body"
  3. Right ventricle — "pumps blood to the lungs"
  4. Pulmonary artery — "carries blood to the lungs for oxygen"
  5. Left atrium — "receives oxygen-rich blood from the lungs"
  6. Left ventricle — "the strongest chamber; pumps blood to the whole body"
  7. Aorta — "the main artery carrying blood to the body"
  8. Coronary arteries (highlighted last) — "feed the heart muscle itself; a blockage here causes a heart attack"
  (Final wording checked against a medical anatomy source, T-9.3.)
- **End of section:** parts glide back together, heart beats again and shrinks away as the check section scrolls in. Scrolling up reverses the whole sequence.
- **Technology:** Three.js (GLB, PBR, environment lighting), GSAP ScrollTrigger (scrubbed timeline), Lenis (smooth scroll).
- **Acceptance:**
  - AC-UI-01: first view shows headline, CTA and "not a medical test" line on 1440×900 and 390×844; the page is usable before the 3D model finishes loading.
  - AC-UI-02: all 8 part labels exist as HTML text in order; scrolling forward/back plays and reverses smoothly; reduced-motion users get step buttons; no WebGL shows the reference image and a static labelled diagram.
  - AC-UI-09: GLB ≤ 8 MB compressed, ≥ 50 fps median during the scroll scene on the reference MacBook **[benchmark]**.

### §C The check — "Know your heart numbers"
- Intro: *"Enter your details and your latest blood-pressure and cholesterol readings. HeartGuard estimates your chance of a heart attack or stroke in the next 10 years, using the WHO risk model for South Asia."*
- Emergency banner with **112**.
- Form fieldsets (risk-engine inputs per [25 §4](25_FUTURE_RISK_ENGINE.md); ML inputs per NFHS-5 schema at Gate B):
  - **About you:** age (years), sex.
  - **Your numbers:** systolic blood pressure (mmHg, the top number), diastolic BP (mmHg, used by the ML section), total cholesterol (mg/dL, "don't know" allowed → BMI-based model), blood sugar if known (random glucose mg/dL, ML section, optional).
  - **Body:** height (cm), weight (kg) → BMI.
  - **Habits:** smoking (current/former/never), smokeless tobacco (gutka, khaini, etc.), alcohol.
  - **Health history:** diabetes (yes/no), told you have high BP (yes/no), on treatment for BP or diabetes (yes/no — recorded as history only, never used to give medicine advice).
- Helper text: "Don't know your numbers? Get BP and cholesterol checked at a clinic or pharmacy — the estimate needs them."
- Buttons: "Predict my 10-year risk" · "Try an example person" (Ravi, Meena, Arjun — fictional) · "Clear".
- Privacy line: "Your answers stay on this computer and are not saved."
- **Acceptance (AC-UI-03):** form fields equal the risk-engine contract + ML schema; invalid input shows field errors and no result; age outside 40–74 → explanation instead of a risk number (ML section may still show).

### §D Your result — "Your heart forecast"
- **Headline:** "Estimated 10-year risk of heart attack or stroke: **18 %**" and "**Heart age: 63** (you are 50)".
- **What's driving it:** ranked factor list from the risk engine with your values, e.g. "Blood pressure 152 mmHg — biggest factor", "Smoking", "Cholesterol 248 mg/dL". Wording: "raises your estimated risk", never "caused".
- **Indian data view (ML, supporting card):** "In Indian survey data (NFHS-5), people with similar BP, sugar, BMI and habits reported heart disease more often than average" + top SHAP factors; link to Model & Data. Uses wording consistent with an existing-condition model.
- **About this estimate** (expandable): WHO model, South Asia calibration, what it includes/excludes, applies to ages 40–74, not a diagnosis.
- **Acceptance (AC-UI-04):** no yes/no verdict, no life-expectancy numbers, no gauges or red/green verdict colouring; "about this estimate" and doctor message always present.

### §E What-If — "What if you change something?"
- Sliders/steppers for achievable changes: quit smoking; lower systolic BP to a target (e.g., 152 → 130); lower cholesterol (e.g., 248 → 190 mg/dL); weight change (non-lab model / ML card).
- Output in concrete numbers: **"10-year risk 18 % → 11 % (7 points lower) · Heart age 63 → 56 (7 years younger)"**; several changes can be combined.
- Disclaimers: estimates from a risk model, not a guarantee; real change depends on many things; changing medicines is only for a doctor to decide.
- Non-actionable sensitivity (age, sex) in a separate collapsed area.
- **Acceptance (AC-UI-05):** risk delta in percentage points and heart-age delta in years; disclaimers visible; no "you will live N years longer".

### §F Next steps & guidance — "Looking after your heart"
- **Next-steps card (D-26):** general steps for everyone (move more, quit tobacco including smokeless, healthy weight, less alcohol and salt, regular BP/sugar/cholesterol checks) from verified Indian/WHO sources. If the 10-year risk is in a higher band (WHO chart bands, e.g. ≥ 10 % — band rule fixed at Gate R): "**Please see a doctor soon to discuss your heart health** — bring your BP and cholesterol readings." Always: "Only a doctor can decide whether you need any medicine."
- Topic cards with source organisation, link and last-checked date.
- Heart-attack warning signs with **112** and nearest emergency department.
- **Acceptance (AC-UI-06):** every card cites its source; banned-phrase scan passes; no medicine names or doses.

### Footer (both pages)
"Educational prototype — not a medical device." · Data: NFHS-5 India (IIPS / DHS Program) · Risk model: WHO 2019, South Asia (Kaptoge et al.) · 3D heart model attribution · link to Model & Data · version.

## 3. Model & Data page (`/model`)

Tabs (or anchored sections):
1. **Overview** — the WHO future-risk engine (source, inputs, South Asia calibration, chart-reproduction check) and the NFHS-5 ML model (target, dataset version, active model version); what each can/cannot do.
2. **Data** — NFHS-5 sources with published vs counted records, checksum status, counts from raw → retained (all usable labelled records, D-045), missingness, exclusions with reasons, leakage audit, 2023 vs 2024 comparison.
3. **Models** — LR / RF / XGBoost / baseline comparison (log loss, Brier, ROC-AUC, PR-AUC, accuracy next to baseline, training time), selection reason.
4. **Calibration & thresholds** — curves before/after, chosen method, experimental thresholds with confusion matrices.
5. **Final test results** — metrics with 95 % CIs, subgroup results (suppressed when < 100 positives), held-out-states check.
6. **Explanations** — global SHAP summary.
7. **Versions & data shift** — registry, hashes, "no live monitoring" statement.
8. **10-year cohort model** (P16, implemented 2026-10-18). Carries the label line "Simulated cohort (10 lakh people, parameters from published Indian studies)" on the section and on every block, and is never on Home (OQ-15, D-052). It contains:
   - cohort validation against published targets (full table behind a disclosure);
   - the model comparison on validation;
   - test results with bootstrap intervals and error against the known true risk;
   - a calibration chart with its data table;
   - the WHO 2019 comparison on the same people;
   - subgroups by sex, residence, age and source;
   - drivers;
   - predictions from the year-1 and year-5 visits.

   API names: `cohort-validation`, `cohort-model-comparison`, `cohort-evaluation` (files under `reports/cohort/`), and `cohort-landmarks` (every `evaluation_L<n>.json`). There is no `/api/cohort/assess`.
- Data comes only from report JSON served by the API (`GET /api/reports/...`).
- **Report contracts (implemented 2026-10-12; P3–P7 must write these files under `reports/`):**

| API name | File | Shape |
|---|---|---|
| `risk-engine` | computed live | `{laboratory: {cells, reproduced}, non_laboratory: {...}, source, region}` |
| `data-sources` | `configs/dataset_sources.yaml` + extract manifests | `{sources: [{id, name, publisher, published_records, published_records_source, measured: {rows, count_check, key_unique} | null}]}` |
| `data-quality` | `data_quality/data_quality.json` | defined in T-3.4 |
| `model-comparison` | `experiments/model_comparison.json` | `{selected, selection_reason, models: [{name, log_loss, brier, roc_auc, pr_auc, accuracy, train_seconds}]}` |
| `calibration` | `final_evaluation/calibration.json` | `{method, curves: [{label, points: [[predicted, observed], ...]}]}` |
| `final-evaluation` | `final_evaluation/evaluation.json` | `{metrics: [{name, value, ci_low, ci_high}], subgroups: [{name, positives, roc_auc}]}` |
| `explanations` | `final_evaluation/shap_global.json` | `{features: [{name, mean_abs_shap}]}` |
| `versions` | `final_evaluation/versions.json` | `{models: [{version, sha256, active}]}` |

- **Acceptance (AC-UI-07):** every number equals the report files; sections show "Not yet available" when reports are missing.

## 4. Journeys

| ID | Persona | Journey |
|---|---|---|
| UJ-1 | Faculty evaluator | Home hero → Model & Data → data counts → model comparison → calibration → limitations |
| UJ-2 | Student demonstrator | Scroll hero + anatomy → load example person → result → explanation → What-If quit smoking → guidance |
| UJ-3 | Visitor | Hero → anatomy → own answers → result → next steps → emergency information |
| UJ-4 | Developer | Model & Data → versions/hashes → docs |

## 5. Demo profiles (fictional, Indian names)

Stored in `configs/app_config.yaml`: e.g. "Ravi, 55–59, smoker, inactive", "Meena, 45–49, diabetes, active", "Arjun, 30–34, unusual weight entry (triggers a warning)". Names are illustrative only; values must validate against the schema.

## 6. Global states

| State | Copy |
|---|---|
| API not running | "The estimate service isn't running. Start it with `heartguard serve`." (form disabled) |
| Model unavailable | "Estimates are switched off because the model could not be loaded safely." |
| Withheld | "These answers are outside what the model was trained on, so no estimate is shown." |
| Explanation failed | Result shown + "Explanation unavailable for this result." |
| Loading | "Estimating…", "Loading the 3D heart…" |
