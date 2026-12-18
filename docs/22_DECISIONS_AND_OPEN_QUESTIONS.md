# 22 · Decisions and Open Questions

> **Authority:** This is the authoritative register of HeartGuard decisions (D-xx) and open questions (OQ-xx). Other documents cite these IDs instead of restating rationale. The same decisions are mirrored in AgyLite's machine-readable decision memory (`.agylite/decisions.yaml`, rendered into [PROJECT_DECISIONS.md](PROJECT_DECISIONS.md)); if the two ever differ, **this document wins** and the ledger must be corrected. ID mapping: ledger D-001…D-023 = document D-01…D-23; ledger D-024 = owner approval record (§2a); ledger D-025 = D-24, D-026 = D-26, D-027 = D-27, D-028 = D-25 (supersedes ledger D-019); D-029 = D-28; D-030 = D-29; D-031–D-033 = D-30 supersession entries; D-034 = D-31; D-035 = D-32. Each ledger entry's text starts with its document ID.

**Status meanings**
- **CONFIRMED** — fixed by the brief, by verified evidence, or by a non-negotiable safety rule.
- **PROVISIONAL** — recommended and planned for; may change at the named gate or with the named evidence.
- **OPEN** — needs a decision from the project owner/supervisor before the dependent task starts.

---

## 1. Decisions

### D-01 · Prediction task is Task A (existing, self-reported CHD/MI classification) — PROVISIONAL (owner sign-off: OQ-01)
- **Decision:** Model the BRFSS calculated variable `_MICHD` (ever told CHD/angina or heart attack). Outputs are described as estimates for a *reported existing condition*, never as future risk.
- **Why it matters:** The target determines every claim the app may make.
- **Alternatives:** Task B (future risk) on Framingham teaching data (4,434 people, not publishable), NHANES/NHIS + linked mortality (death, not incident CHD; survival methods), UK Biobank (approval + fee).
- **Why chosen:** Only Task A has a large, free, officially documented source that fits the 500k preference and the mini-project timeline. See [02 §3, §6](02_DATASET_RESEARCH.md).
- **Limitations:** Self-report, cross-sectional, reverse causation.
- **Change if:** Approved access to a suitable longitudinal cohort is obtained and the team accepts time-to-event methodology.

### D-02 · Development data = pooled BRFSS 2023 + 2024 (harmonized common core) — PROVISIONAL (Gate A/B)
- **Decision:** 890,993 raw records (verified); only features with equivalent meaning in both years. Year kept as a non-feature column for analysis.
- **Alternatives:** 2024 only (457,670); 2023 only (433,323, richer features); add 2022 (445,132).
- **Why chosen:** Same survey, same target derivation, CDC-documented pooling, meets raw 500k preference. [02 §8–10](02_DATASET_RESEARCH.md)
- **Limitations:** Loses BP/cholesterol awareness (not asked in 2024); unknown cross-year person overlap.
- **Change if:** Codebook review shows non-equivalent wording/coding for core features → fall back to 2024 only.

### D-03 · The 500,000-record preference is evaluated on usable labelled rows — SUPERSEDED by D-045 (2026-10-17: use all usable labelled records, 821,915 at Gate A)
- Raw records meet it (890,993). Usable labelled count is **NOT YET VERIFIED** and will be reported at Gate A. If below 500k, the preference is recorded as **unmet**. No duplication, synthetic rows, or incompatible-source merging is permitted to reach it.

### D-04 · Sources that must not be combined with the development data — CONFIRMED
- Kaggle BRFSS derivatives (same respondents → double counting; undocumented processing), UCI Heart Disease (different target/features/population), Kaggle "cardio 70k" (unknown provenance). [02 §5](02_DATASET_RESEARCH.md)

### D-05 · Split design: stratified random 70/10/10/10 + temporal check — PROVISIONAL (Gate C)
- **Decision:** Respondent-level split stratified by `survey_year × target` into train (70 %), validation (10 %, model selection/early stopping/threshold), calibration (10 %, calibrator fitting only), test (10 %, touched once). Temporal check (P1): refit the selected configuration on the 2023 rows of train+validation, calibrate on 2023 calibration rows, evaluate on 2024 test rows. Details: [05 §3](05_ML_METHODOLOGY.md).
- **Alternatives:** 60/20/20 with cross-validated calibration; group splits (no person IDs exist); state-level grouped splits (optional sensitivity analysis).
- **Why chosen:** Large data makes dedicated calibration and test sets affordable and keeps every fitted step away from the test set.
- **Change if:** Positive count in any split < 1,000 (then use cross-validation within train+validation).

### D-06 · Survey weights: train unweighted; evaluate unweighted (primary) and weighted (secondary) — PROVISIONAL
- **Decision:** Models predict for individual respondents, so training is unweighted. Evaluation reports unweighted metrics (sample performance) and survey-weighted metrics/prevalence using CDC's proportional multi-year weight adjustment. Confidence intervals come from bootstrap resampling of the test set; they are not design-based.
- **Alternatives:** Weighted training (`sample_weight=_LLCPWT`); full design-based variance (requires survey package, e.g., `samplics`).
- **Change if:** Supervisor requires population-representative estimates as a primary claim (OQ-06).

### D-07 · Feature policy — PROVISIONAL (Gate B)
- **Decision:** Candidate features and exclusions are listed in [04 §5–6](04_DATA_ARCHITECTURE.md). Excluded: target components, cardiac-specific follow-up items, general-health/healthcare-use items (strong reverse causation), survey administration and weight variables, state, and race/ethnicity *as a model feature* (kept for subgroup evaluation, see OQ-05). Stroke history excluded provisionally (OQ-04).
- **Change if:** Codebook review or leakage audit finds problems; supervisor resolves OQ-04/OQ-05.

### D-08 · No database in v1; file-based metadata — CONFIRMED for v1
- **Decision:** No PostgreSQL in v1. Dataset, model and evaluation metadata are versioned JSON/YAML manifests under `artifacts/` and `reports/`. No predictions or scenarios are persisted. Extension path: SQLAlchemy + SQLite → PostgreSQL if multi-user history is ever required. [10_DATABASE_SPECIFICATION.md](10_DATABASE_SPECIFICATION.md)
- **Why:** No requirement needs shared, concurrent or long-lived storage; a database would add credentials, migrations and privacy risk without benefit.

### D-09 · No storage of user inputs; session-only processing — CONFIRMED
- Assessment inputs live only in the browser page and in the memory of the local API request that answers them, and are discarded afterwards (originally Streamlit session state; updated for D-25). Not logged, not written to disk, not sent to external services.

### D-10 · Candidate models: Logistic Regression (baseline), Random Forest, XGBoost — CONFIRMED (brief)
- Same splits, same preprocessing contract, same metrics. XGBoost is not assumed superior.

### D-11 · Primary model-selection criterion: validation log loss; report Brier, ROC-AUC, PR-AUC — PROVISIONAL
- **Why:** The app shows probabilities, so probability quality matters more than ranking or accuracy. Accuracy is reported but never used for selection (prevalence-driven). [05 §7](05_ML_METHODOLOGY.md)

### D-12 · Calibration: assess always; fit sigmoid or isotonic on the calibration split only if needed — PROVISIONAL
- The choice (none / sigmoid / isotonic) is made on validation-set calibration error. Never fitted on test.

### D-13 · Threshold is used for evaluation reporting only; the UI shows no binary verdict — PROVISIONAL
- **Decision:** A threshold maximising Youden's J on the validation set (and a high-sensitivity alternative) is reported in the Model Laboratory. The assessment page shows a calibrated probability with context (base rate, calibration reliability), not "positive/negative".
- **Why:** A binary label invites diagnostic interpretation that the self-reported target cannot support (medical safety).

### D-14 · Reliability is reported as separate checks, never a single "confidence %" — CONFIRMED
- Validity (blocking), plausibility (warning), distribution compatibility (warning/withhold), calibration context (model-level), uncertainty (only where supported). [06](06_RELIABILITY_AND_UNCERTAINTY.md)

### D-15 · Per-prediction uncertainty intervals not provided in v1 — PROVISIONAL
- Displayed as "not available in this version". Optional P2: bootstrap-ensemble spread, documented as model-variance only.

### D-16 · SHAP: TreeExplainer for tree models, LinearExplainer for LR; log-odds scale — PROVISIONAL
- Explanations describe the **uncalibrated** model margin; this is stated in the UI. Global summaries use a fixed validation-set sample. [07](07_EXPLAINABILITY_AND_WHAT_IF.md)

### D-17 · What-If: actionable features only in "scenario" mode; non-actionable ones only in a labelled "sensitivity" mode — PROVISIONAL (Gate B)
- Actionable set (candidate): smoking status, any leisure-time physical activity, weight (→ BMI), heavy-drinking status.

### D-18 · Health guidance is curated static content with verified references; no LLM — CONFIRMED
- Stored in `configs/guidance_references.yaml`; every reference has organisation, URL, review date, last-checked date. Guidance content is **not** conditioned on the model output beyond a fixed safety banner.

### D-19 · Six Streamlit pages; "Model Monitoring" merged into Model Laboratory — PROVISIONAL
- **Why:** No outcome feedback exists, so a standalone monitoring page would mostly be empty or misleading. The laboratory gets a "Model versions & data shift" section. [09](09_UI_UX_SPECIFICATION.md)

### D-20 · Technology stack and Python version — CONFIRMED (verified at T-1.1, 2026-10-11)
- Python 3.11 (3.11.17; all wheels native arm64; xgboost additionally needs Homebrew `libomp`). Pinned versions and licences: [19 §8](19_CONFIGURATION_AND_SETUP.md). Mandatory and optional libraries: [03 §9](03_SYSTEM_ARCHITECTURE.md). `pyarrow` added for Parquet; `PyYAML` for configs.

### D-21 · Artifact trust: load only from `artifacts/` with SHA-256 manifest verification; no uploads in v1 — CONFIRMED
- [11 §6](11_SECURITY_AND_PRIVACY.md)

### D-22 · Single living implementation plan = `docs/16_IMPLEMENTATION_PLAN.md` — CONFIRMED
- AgyLite state (`.agylite/state.yaml`) points to it; task status lives only there. [17_TASK_BACKLOG.md](17_TASK_BACKLOG.md) holds task detail without status.

### D-23 · Project goal statement revised — PROVISIONAL (OQ-01)
- **Original:** "…prototype for heart disease-related outcome assessment…"
- **Revised:** "HeartGuard is an explainable, data-quality-aware machine-learning prototype that estimates the probability that an adult with a given profile reports having been diagnosed with coronary heart disease or a heart attack, using CDC BRFSS 2023–2024 survey data. It combines rigorous dataset validation, leakage-resistant model development, probability calibration assessment, input-reliability checks, SHAP-based explanations and constrained What-If simulations within a Streamlit application. A separate health-guidance layer provides general educational information and safety warnings without diagnosing disease or prescribing treatment."
- **Material change:** names the actual target and data; removes the implication of general "heart disease" and of future risk.

### D-24 · Keep U.S. BRFSS data; India-localised presentation — CONFIRMED (owner, 2026-10-11)
- **Decision:** The model stays trained on CDC BRFSS 2023–2024 (U.S.). The website is localised for India: emergency number 112, Indian/WHO guidance sources, metric units, Indian-named fictional demo profiles. Every place that describes the data says it comes from U.S. adults; the data is **never** relabelled as Indian.
- **Alternatives:** NFHS-5 India (≈ 724k women + 102k men, measured BP/glucose, DHS registration, ~1 % self-reported heart disease, no cholesterol — secondary sources) — offered and declined by the owner for now; remains a future option (FR-FU-06).
- **Limitation:** population shift for Indian users; shown on the site.

### D-25 · Frontend = website (Vite + Three.js + GSAP ScrollTrigger + Lenis) with a FastAPI backend — CONFIRMED (owner, 2026-10-11); supersedes D-19 and the Streamlit/Plotly parts of D-20
- **Decision:** Two-page website (Home with 3D heart, anatomy dissection, check, result, What-If, guidance; Model & Data page with all technical metrics). A local FastAPI service exposes the same Python services (assessment, scenario, reports). Both run on `localhost`.
- **Why:** Streamlit cannot deliver smooth scroll-driven 3D. FastAPI reuses the Pydantic contracts already designed.
- **Cost:** adds Node.js tooling, a JS test layer and an HTTP boundary (covered in [11](11_SECURITY_AND_PRIVACY.md)).

### D-26 · Result-aware "next steps" nudge (amends D-18) — CONFIRMED (owner request, safety-bounded)
- **Decision:** General guidance stays curated and identical for everyone. The only result-dependent element is the strength of the check-up suggestion (stronger wording above a documented band, e.g. above the training base rate). **No medication advice, no "healthy" verdict, no future heart-attack prediction** — these remain prohibited by the master spec §17 regardless of owner preference.
- **Why:** owner wants actionable next steps; a doctor-visit nudge is safe and useful, medication advice is not.

### D-27 · Red/white visual identity — CONFIRMED (owner, 2026-10-11)
- Red/white gradients and frosted "red-morph" surfaces for brand; result value in neutral text; warnings/errors distinguished by icon and border, not hue. Tokens and contrast: [08 §2](08_DESIGN_SYSTEM.md).

### D-28 · Indian-only design: WHO South-Asia future-risk engine + ML on NFHS-5 — CONFIRMED (owner, 2026-10-11); supersedes D-01, D-02, D-23, D-24
- **Decision:** (1) The main user-facing result is a **10-year risk of heart attack or stroke** from the WHO 2019 CVD risk model, South Asia recalibration, using age, sex, smoking, **systolic BP**, diabetes and **total cholesterol** (BMI fallback when cholesterol is unknown) — [25](25_FUTURE_RISK_ENGINE.md). (2) HeartGuard's own ML models (LR, RF, XGBoost) are trained on **NFHS-5 India** data to classify self-reported heart disease — [02 §11](02_DATASET_RESEARCH.md). U.S. BRFSS is retired.
- **Why:** owner requires Indian data, BP and cholesterol, and future prediction. No public Indian follow-up cohort exists to train a future-prediction ML model, so a published, validated, regionally recalibrated risk model provides the future estimate honestly, while NFHS-5 supplies the Indian data-science work.
- **Alternatives:** relabel U.S. data as Indian (rejected: false); train ML on NFHS-5 and call it future prediction (rejected: cross-sectional target); UK Biobank/Framingham (not Indian, access limits).
- **Limitations:** WHO model not validated in an Indian cohort in sources read; NFHS-5 covers ages 15–54 only and has no cholesterol; two components to explain.

### D-29 · Result format: 10-year risk + heart age; What-If in risk and heart-age numbers — CONFIRMED
- **Decision:** Headline shows "Estimated 10-year risk of heart attack or stroke: N %" and "Heart age: N years"; main contributing factors named (e.g., high BP, smoking, cholesterol). What-If shows before → after risk and heart age (e.g., "18 % → 12 %, heart age 63 → 57"). **Not shown:** yes/no "will get a heart attack", life expectancy or "years of life gained" (not estimable from the model), medication advice. Supersedes the "people like you reported" wording.
- **Note:** heart-age reference profile is PROVISIONAL (OQ-12).

### D-30 · Supersessions — CONFIRMED
- D-01, D-02, D-23, D-24 superseded by D-28. D-05 (splits), D-06 (weights), D-07 (feature policy), D-17 (What-If modes) continue but are re-applied to NFHS-5 at Gates A/B (stratify by sex/file instead of year; NFHS weights and cluster IDs). D-13 (no binary verdict) continues: risk is shown as a number, never "high/low risk" alone.

### D-31 · Hero heart = owner-supplied realistic image (2.5D); anatomy = realistic 3D model — CONFIRMED (owner, 2026-10-11)
- **Decision:** The hero uses the photorealistic heart image the owner provided, background removed, animated in 2.5D (beat, glow, scroll tilt). The anatomy dissection uses a separately sourced realistic textured 3D model with named parts.
- **Why:** owner wants a realistic look; a single 2D image cannot be separated into parts, and the image appears artistically stylised (extra vessel stubs), so it is not used for labelled anatomy.
- **Open:** image source and reuse rights must be recorded (OQ-13).

### D-32 · One realistic 3D heart, continuous scroll scene from hero to dissection — CONFIRMED (owner, 2026-10-11); supersedes D-31
- **Decision:** The home page uses a single photorealistic, textured 3D heart model that is animated in 3D from the first view and, with smooth Lenis + GSAP scroll animation, slowly opens part by part while each part's name and description appear, then reassembles. The owner's image is the visual reference and the no-WebGL fallback, not the hero element.
- **Why:** owner wants the hero heart itself to be 3D and to open on scroll.
- **Risk:** finding a realistic, licensed model with separable parts (R-27); performance with detailed textures.

> **Superseded:** D-19 (six Streamlit pages) → D-25. D-01, D-02, D-23, D-24 → D-28. D-20 stack: Streamlit and Plotly replaced by the web stack in D-25; Python libraries unchanged.

---

### D-33 · Owner runs real model training; implementer supplies commands — CONFIRMED (owner, 2026-10-12)
- **Decision:** All real training, tuning, calibration and evaluation runs on NFHS-5 (P5, P6) are run by the owner on their machine. The implementer builds and tests the code on synthetic fixtures and hands over exact commands, expected outputs and run times, then reviews the resulting reports.
- **Impact:** Run-dependent tasks reach VERIFIED only after the owner's run produces reports that meet acceptance. [16 "Who runs what"](16_IMPLEMENTATION_PLAN.md)

### D-34 · Train on NFHS-5 now; add NFHS-6 when its unit-level data is released — CONFIRMED (owner, 2026-10-12)
- **Context:** NFHS-6 (2023–24) fact sheets were released on 29 May 2026; unit-level data was not found on the DHS Program or World Bank catalogues on 2026-10-12. Fact sheets are aggregates and cannot train a person-level model.
- **Decision:** P2 proceeds on NFHS-5 (2019–21). Ingestion reads file layout and variable names from `configs/dataset_sources.yaml` and `configs/feature_schema.yaml`, so NFHS-6 can be registered as a new source.
- **Change if:** NFHS-6 unit-level data is released and includes the heart-disease item (OQ-14) — then re-plan from T-2.2 for the new source. NFHS-6 drops waist/hip circumference and anaemia biomarkers (not used by our schema).

### D-35 · South Asia recalibration factors derived from the published WHO charts — CONFIRMED (implementer, 2026-10-12)
- **Context:** The WHO 2019 paper publishes coefficients and the recalibration method but not the numeric rescaling factors; regional incidence and risk-factor inputs appear only as graphs.
- **Decision:** Fit scale1/scale2 (MI and stroke, per sex, lab and non-lab) to the 2,100 printed South Asia chart cells (appendix 2). The fitted factors reproduce every cell to the printed whole percent; derivation script `tools/who_cvd/derive_south_asia_scales.py`.
- **Alternatives:** CRAN WHORiskCalculator (rejected: simplified recalibration, unsourced incidence); chart lookup only (rejected: no continuous What-If).
- **Limitation:** Factors are not unique to the last decimals; any set that reproduces all cells differs by well under 0.5 percentage points inside the chart ranges.

### D-36 · 3D heart = BodyParts3D anatomy (CC BY 4.0), glossy runtime materials — CONFIRMED (implementer, 2026-10-12)
- **Decision:** The site's heart is built from BodyParts3D release 4.0 (real anatomy, FMA-named parts, CC BY 4.0) grouped into the 8 dissection steps; 476 KB, 94k triangles, meshopt-compressed (`frontend/ASSETS.md`).
- **Trade-off:** Anatomically exact parts that separate cleanly, but no photographic texture maps — the wet, glossy look comes from runtime PBR materials (clearcoat, sheen, environment light). Closer to the owner's reference photo would need hand-painted textures or a paid model.
- **Alternatives:** CC Sketchfab models (download needs an account; parts rarely separated); NIH 3D (single mesh).

### D-48 · Simulated 10-lakh Indian cohort for a 10-year prediction model — CONFIRMED (owner, 2026-10-18)
- **Context:** The NFHS-5 model can describe only *current* self-reported heart disease (D-28). No public, individual-level Indian follow-up cohort exists (LASI Wave 2 unreleased; CARRS and PURE not downloadable).
- **Decision:** Build a simulated cohort of 10,00,000 adults aged 30–74 with visits at years 0, 1, 5 and 10 (same `person_id` at every visit).
  - It records time-varying risk factors, first heart attack or stroke, death from other causes and dropout.
  - It is used to develop and evaluate a 10-year prediction model (P13–P16).
  - Parameters come from published studies ([26](26_SIMULATED_COHORT_RESEARCH.md)), not from NFHS-5.
  - The event generator uses literature relative risks, not the WHO equations, so the WHO engine stays an independent comparator.
- **Labelling:** one neutral line, *"Simulated cohort (10 lakh people, parameters from published Indian studies)"*, wherever its results appear (Model & Data page, report, model card). It is never presented as a real study. Merging with real records is allowed only with a `source` tag on every row (D-51, 2026-10-18).
- **Rejected alternative:** hiding the simulated origin. Presenting invented people as real data would be data fabrication (academic misconduct, misleading health information).
- **Supersedes:** T-11.6 (Task B time-to-event study).

### D-49 · Implementer runs the cohort generation and training — CONFIRMED (owner, 2026-10-18)
- **Decision:** Claude runs the P14–P15 generation, training and evaluation in the Claude terminal and hands over the outputs. D-33 (owner runs NFHS-5 training) is unchanged.

### D-50 · Cohort size and sex ratio are configuration, default men:women 70:30 — CONFIRMED (owner, 2026-10-18)
- **Decision:** the simulated cohort has **at least 10,00,000 people** with a **men-majority sex ratio, default 70:30** (owner allows 60:40–70:30). Size, ratio, ages and visit years live in `configs/cohort_simulation.yaml` (T-13.3), never in code.
- **Consequence:** pooled prevalence and incidence are skewed towards men, so the validation (T-14.4) and evaluation (T-15.5) report **per-sex** figures, and any pooled figure compared with Indian population targets is sex-standardised. Amends the "~50 % women" row of [26 §3](26_SIMULATED_COHORT_RESEARCH.md).

### D-51 · No hardcoding; all datasets merge into one source-tagged table — CONFIRMED (owner, 2026-10-18)
- **Context:** more datasets will arrive (NFHS-6, LASI, the simulated cohort, others) and will be merged into one.
- **Decision:** every dataset is a config entry (`configs/dataset_sources.yaml`, cohort config). Dataset names, sizes, ratios, age limits, feature lists and value ranges come from config or from the data, never from code. A merge step (T-14.6) harmonises all sources into **one table with a `source` column** on every row; manifests record per-source counts.
- **Integrity rule (amends D-045, D-048):** simulated rows may be merged with real survey rows only with the `source` tag. Models trained on merged data report results **by source**, and the simulated label line (D-048) stays wherever simulated rows contribute. Simulated people are never presented as real people.
- **Applied now (2026-10-18):** the model's per-sex age support (women 15–49, men 15–54 in NFHS-5) is read from `dataset_sources.yaml` (`sex`, `eligible_age`), as the union across sources, not hardcoded.

### D-52 · The result page shows only the person's own heart — CONFIRMED (owner, 2026-10-18)
- **Decision:** after the check, the user sees only their own heart: 10-year risk, heart age, what raises it, What-If and next steps. The NFHS-5 "people with answers like yours" card and its What-If are **removed from Home** (T-9.9). NFHS-5 data, model and evaluation stay on the **Model & Data page and in the report** only.
- **Supersedes:** the Home part of T-9.8.

### D-53 · Cohort risk-factor correlations are an explicit assumption — CONFIRMED (owner, 2026-10-18)
- **Decision:** option (a) of [26 §5.3](26_SIMULATED_COHORT_RESEARCH.md): moderate literature-style correlations (e.g. BMI–SBP, BMI–glucose r ≈ 0.2–0.3) with sensitivity runs; not estimated from NFHS-5 (keeps D-048). All sources are listed in [27](27_REFERENCES.md).

### D-54 · Next phase = IoT live monitoring with caregiver alerts (P18) — CONFIRMED (owner, 2026-10-26)
- **Decision:** after P10 (J8 re-run and remaining training work) and P17, the project adds live vital-sign monitoring from a smartwatch or IoT sensors (heart rate, SpO₂, blood pressure; ECG optional), a live web dashboard, and alerts to the user's parents or caregivers.
- **Two separate jobs:** live alerts are rule-based "vital sign out of safe range" messages (sustained thresholds, artifact checks, cancel window), never a heart-attack prediction or diagnosis (D-13, safety suite). The 10-year risk stays with the WHO engine; it may take the user's 7-day mean systolic BP from the device after the user confirms it. Heart rate is not an input of any 10-year model.
- **Amends D-08 and D-09 for P18 only:** readings may be stored, only for users who give consent, with encryption, a configured retention limit and a delete command. The existing check and result flow still stores nothing.
- **Device:** decided in D-55 (resolves OQ-16).

### D-55 · P18 device = ESP32 + MAX30102 kit, BP from a cuff — CONFIRMED (owner delegated the choice, 2026-11-18; revised same day for budget)
- **Owner's words (2026-11-18):** compare smartwatch vs own sensors on price, ease, portability; "You just do it." Then: "budget is less so no fitbit … see something less."
- **Decision:** ESP32 dev board (about ₹325–500) + MAX30102 heart-rate/SpO₂ sensor (about ₹85–230) + small Li-ion battery; AD8232 ECG module (about ₹375–590) and MPU6050 fall sensor (about ₹150), owner-approved 2026-11-18; budget ₹2,000. The ESP32 streams every second over **Bluetooth (BLE)** to the HeartGuard Android app (D-56); no vendor API.
- **BP:** from any validated upper-arm cuff (own, borrowed or family's), entered on the monitor page; the 7-day mean feeds the WHO engine only after the user confirms it (T-18.9).
- **Rejected:** Fitbit + Google Health API (about ₹14–15k, over budget; first choice on 2026-11-18). Amazfit Band 7 (about ₹4k) via Gadgetbridge needs an Android bridge app and has known third-party HR-sharing issues. Samsung/Apple need a native phone app and cost more. Low-cost Indian watches have no developer API.
- **Known limits:** a prototype, not an all-day wearable (finger/wrist clip, noisy when moving, needs Wi-Fi); readings are not medical grade, so alerts stay "vital sign out of range" (D-54). The simulator (T-18.3) covers demos and tests; a smartwatch connector can be added later behind the same reading contract.

### D-56 · P18 architecture: Kotlin Android app over Bluetooth, on-phone emergency engine, free online services — CONFIRMED (owner, 2026-11-18)
- **App:** native Android app in Kotlin (Android only; no iPhone). It pairs with the ESP32 over Bluetooth, monitors in a background service, and adds phone location and internet.
- **Emergency decisions run on the phone** (instant, work offline): danger sign → 30-second "I'm OK" countdown → in-app alert with live location to emergency contacts. Sensor-off and low-battery are warnings, never emergencies.
- **Contacts:** added by phone number; they install the same app, log in with that number (caregiver mode) and receive in-app push alerts. SMS and calls are later (OQ-17).
- **Online (free tiers):** Supabase (database, phone-number login, row-level security), Render (the existing Python API: risk, ECG, history), Firebase only for push (FCM). The owner's Mac is for testing only. Amends the localhost-only API rule for the deployed server (T-21.5).

### D-57 · Multi-year risk from real follow-up data; simulated cohort kept as an appendix — CONFIRMED (owner, 2026-11-18)
- **Decision:** a survival model trained on NHANES 1999–2018 linked to CDC death records (public, follow-up to 2019), checked on Framingham (Kaggle), recalibrated to Indian levels with NFHS-5, gives risk at 1, 1.5, 2, 3, 5, 7 and 10 years (P19). It includes resting pulse, so the device feeds it in the separate "IoT risk" mode; 1–6 months is a trend warning score, not a probability.
- **Why:** no public dataset follows 10 lakh Indians for heart attacks; stitching small datasets into one training set is not valid. The outcome is cardiovascular death, not every heart attack, and is labelled so.
- **Simulated cohort (P13–P16):** kept, relabelled as a simulation appendix (owner chose not to delete).

### D-58 · The app looks like the website; both work on phone, tablet and desktop — CONFIRMED (owner, 2026-11-18)
- Shared design tokens (colours, type, spacing); the website gets a responsive pass and an IoT app section (T-21.4).

### D-59 · ECG irregular-heartbeat model on real public recordings — CONFIRMED (owner, 2026-11-18)
- Trained on PhysioNet/CinC 2017 and MIT-BIH; runs on the phone (TensorFlow Lite) and the server; message is "possible irregular rhythm — see a doctor" (P20).

### D-60 · IEEE paper results come only from real data — CONFIRMED (owner, 2026-11-18)
- Results: NFHS-5 model, P19 real follow-up risk, P20 ECG model, P18 sensor accuracy vs reference devices, alert latency and false-alarm rate. The simulated cohort is shown only as a labelled simulation. Acceptance cannot be guaranteed; measured results and honest limits are what reviewers check.

### D-61 · Expectations, publication and patent — CONFIRMED (owner, 2026-11-26)
- **Owner's ask:** the system must "work 100 %" because it will feed a thesis, an IEEE paper and possibly a patent.
- **Decision:** the target is a **working, measured prototype**, not "100 %". Heart rate at rest, the BLE stream, alerts, caregiver push, the risk model and the website are expected to work well. SpO₂ (uncalibrated module), readings during movement, fall false alerts and single-lead ECG have known limits, stated in [28 §12.1](28_IOT_LIVE_MONITORING.md).
- **How it is made reliable:** each sensor tested alone before integration ([28 §3.1a](28_IOT_LIVE_MONITORING.md)); device vs a clinical pulse oximeter on 10–20 people; every number in the thesis and paper comes from T-18.10 measurements with limits stated (D-60).
- **Publication:** thesis and an IEEE conference paper are realistic (OQ-19).
- **Patent:** ESP32 + MAX30102 health monitors have much prior art, so a patent on the hardware alone is unlikely. If anything is patentable it is the combination of the real-data risk model with live vitals; needs a prior-art search with the guide first (OQ-20). No patent claim appears in the paper or report until then.
- **Claude's commitment:** writes and tests every software part, and reports plainly when something does not work.

### D-62 · IoT risk mode uses the WHO engine until P19 exists — CONFIRMED (owner, 2026-12-18)
- T-18.9 was planned on the P19 multi-year model, which is not built yet. The owner chose to ship it now with the WHO 2019 10-year engine (South Asia) as a demo, plus a demo button with sample data.
- Input: the user's profile and the 7-day mean of cuff SBP (minimum 3 readings), used only after the user confirms it. Heart rate and SpO₂ are shown but never enter the risk. The WHO engine runs on the phone (Kotlin copy, tested against all 2,100 chart cells and the Python engine).
- The 1–7-year horizons replace or join this number when T-19.5 is done. (T-19.5 done 2026-12-18: the Risk screen shows 1–10-year heart-disease death risk under the WHO number once the NHANES export ships in the app.)

### D-63 · NHANES III is the external check, not Framingham — CONFIRMED (owner, 2026-12-18)
- Closes OQ-21. The Framingham teaching set says it is unsuitable for publication, and the Kaggle copy has no licence and no event times. Claude asked whether to use NHANES III instead; the owner answered "jsut complete the p19", taken as yes.
- External check: NHANES III (1988–1994) with the same NCHS public-use linked mortality file (follow-up to 2019), never used for training. It is a temporal check on the same country, not a check on another population; the paper says so.
- Follow-up in NHANES III is capped at 10 years like the model data. Framingham is not used anywhere in results.

### D-64 · P19 modelling choices (Claude, 2026-12-18)
- **Outcome:** death from heart disease (`UCOD_LEADING` 001) within 10 years; other deaths are a competing risk; sensitivity outcomes heart + stroke (1999–2014) and all-cause. Wording everywhere: "risk of dying from heart disease", never "risk of a heart attack".
- **Population:** age 30–79 at the exam, examined, eligible for linkage, not pregnant, no prior heart disease or stroke (counts in reports/survival/counts.md).
- **Two feature sets:** laboratory (with total and HDL cholesterol) for the paper; office (age, sex, SBP, BMI, diabetes, smoking, resting pulse) for the phone and the API, because the phone has no cholesterol.
- **Splits:** 60/10/10/20 train/validation/calibration/test, seeded, stratified by outcome and cycle. Test split and NHANES III each read once.
- **Selection:** lowest integrated Brier on validation; within 1 % the simpler model (Cox before discrete-time XGBoost). Logistic recalibration on the calibration split if slope or O/E is outside 0.9–1.1.
- **Phone and API use the Cox model** (plain numbers in survival_model.json) even if XGBoost is selected for the paper; the export carries the recalibration only when Cox was the selected model.
- **Indian level:** cumulative hazard scaled by India / US heart-disease death-rate ratio per sex and 10-year age band (source and same-source US reference: D-65). Without a same-source US table, the NHANES training rate is used and a band with fewer than 10 US deaths borrows the nearest band's ratio.

### D-65 · Claude runs the real P19 models; Indian rates from WHO GHE — CONFIRMED (owner, 2026-12-18)
- The owner told Claude to run the real P19 training and finish P19 ("Yes bro, run it bro ... Just ask you to just finish P19 fully"). For P19 this replaces D-033 (owner runs). Each test split and the NHANES III check were read once, on 2026-12-18.
- **Indian rates:** WHO Global Health Estimates 2023, deaths by cause, age, sex and country, year 2019 (file `deaths_bycountry_age_sex_2019_2026-10-01.xlsx`, SHA-256 7d556dc61a45e9b3b1bc2837e3e61d0438e3294324549daab14fc5adb24c1255). Heart disease = GHE 1110 + 1120 + 1130 + 1150 (rheumatic, hypertensive, ischaemic, cardiomyopathy/myocarditis/endocarditis), the closest match to NCHS UCOD 001. Year 2019 matches the end of NHANES follow-up and is before COVID-19.
- **Ratio:** India / USA from the same WHO file, not India / NHANES, because NHANES people with prior heart disease were excluded and their rates are lower than population rates. Ratios 1.5–3.0.
- **Limits:** WHO age groups are 30–49, 50–59, 60–69 and 70+; our 30–39 and 40–49 share 30–49, and 70–79 uses 70+. GHE are modelled estimates, not Indian vital registration.
- **Approval (GN6):** the owner wrote "i approve all" before the numbers existed, then "Just finish it up". Recorded as approval; the numbers are in reports/survival/results.md for the owner to object to.

### D-66 · Claude runs the real P20 models — CONFIRMED (owner, 2026-12-18)
- The owner wrote "do p20 full" with no questions, as for P19 (D-65). For P20 this replaces D-033 (owner runs): Claude downloads the data, trains and checks the models, and records each test read.
- The test split of CinC 2017 and the MIT-BIH checks are each read once. Up to 2026-12-18 only the validation split has been scored (challenge F1 0.786).
- Still the owner's: the AD8232 sanity check (needs the ECG cable) and Gate O approval.

### D-67 · P20 modelling choices (Claude, 2026-12-18)
- **Deployed model:** gradient-boosted trees (XGBoost) on 20 rhythm and beat-shape features. It is exported as plain JSON (filter coefficients, detector settings, trees) and run in pure Kotlin on the phone and in Python on the server. This replaces TensorFlow Lite in the original T-20.4: no extra library on the phone, and the same arithmetic can be checked on both sides with a shared fixture.
- **Comparator:** a small 1D-CNN on the raw 30-s trace (torch, optional extra) on the same split, reported in the results only.
- **Selection metric:** the 2017 challenge score, the mean F1 of N, A and O, on validation. The test result is set beside the best published challenge result (about 0.83 on the hidden test set, which we do not have).
- **Split:** CinC 2017 has no person IDs, so the split is by recording, stratified by class (70/10/20). Per-person checks come from MIT-BIH Arrhythmia and AF.
- **Wording (D-59):** A or O → "Possible irregular rhythm. See a doctor. This is not a diagnosis."; ~ → "Too noisy to read … record again"; N → "No irregular rhythm found in this 30-second recording. This is not a diagnosis …". Never an emergency alert on its own.
- **Data and libraries:** PhysioNet files read by our own code (no `wfdb`); all data ODC-BY 1.0, kept in `data/`.

## 2. Open questions

| ID | Question | Why it matters | Blocks | Recommended answer | Resolve by |
|---|---|---|---|---|---|
| OQ-01 | Accept the revised title and goal (D-23) and Task A framing (D-01)? | All UI copy, report title and claims | T-9.x copy, final report | Accept | Owner/supervisor before P9 |
| OQ-02 | Is the 500k preference satisfied by raw pooled records if usable labelled rows end up < 500k? | Scope honesty | Gate A sign-off | Report both; treat usable count as the measure (D-03) | Owner at Gate A |
| OQ-03 | Confirm CDC BRFSS public-use data terms and citation requirements | Legal/ethical use | T-2.1 | Read CDC statement; record in provenance | Implementer at T-2.1 |
| OQ-04 | Include stroke history (`CVDSTRK3`) as a feature? | Related CVD diagnosis; may blur the problem | Gate B feature schema | Exclude in primary model; test in sensitivity analysis | Supervisor at Gate B |
| OQ-05 | Use race/ethnicity, income, education as model features? | Fairness, proxy effects, What-If misuse | Gate B | Exclude race; include education & income only if supervisor agrees; audit subgroups either way | Supervisor at Gate B |
| OQ-06 | Must the report include population-weighted (design-based) estimates as primary results? | Methodology and dependencies | T-6.x | No — weighted metrics as secondary (D-06) | Supervisor before P6 |
| OQ-07 | Which emergency number(s) and region should the safety banner show? (Team appears to be outside the U.S.) | Correct emergency direction | T-8.3 | Configurable; default to the deployment country's number plus generic wording | Owner before P8 |
| OQ-08 | Is the enriched BRFSS 2023 experiment (BP/cholesterol) in scope? | Effort vs insight | P11 | Optional P2 if time allows | Owner after Gate E |
| OQ-09 | Final age representation: `_AGEG5YR` (categories) or `_AGE80` (top-coded years)? | Form design, What-If sensitivity mode | Gate B | `_AGEG5YR` | Implementer at T-3.2 |
| OQ-10 | Minimum supported subgroup size for subgroup metrics display | Avoid noisy claims | T-6.4 | Show only if ≥ 100 positives, else "insufficient data" | Supervisor at Gate E |
| OQ-11 | Owner must register at dhsprogram.com and request NFHS-5 (India 2019–21) data | Blocks all Indian ML data work | T-2.0 | Register now with a short academic project description | Owner, before P2 |
| OQ-13 | Where did the hero heart image come from (own AI generation, stock, web)? Reuse rights? | Licence/attribution in ASSETS.md | T-9.2 | If AI-generated by the owner, record tool and date; if stock/web, obtain licence or replace | Owner before P9 |
| OQ-14 | When is NFHS-6 (2023–24) unit-level data released, and does it keep the "currently has heart disease" item? | Switching to newer data (D-34) | Re-plan of P2/P3 for a new source | Owner checks the DHS Program data portal while logged in; recheck before Gate B | Owner, before Gate B |
| OQ-12 | Heart-age reference profile (SBP 120, cholesterol 4.5 mmol/L, non-smoker, no diabetes?) | Heart-age numbers | T-7.0a | Use a published convention; document source | Implementer at Gate R |
| OQ-15 | Should the cohort model's 10-year prediction appear on the Home page, or only on the Model & Data page and in the report? | Two future-risk numbers (WHO and cohort model) could confuse users | T-16.2 | Model & Data and report only; WHO stays the Home number | RESOLVED by owner 2026-10-18 (see §2a) |
| OQ-16 | Which device for P18? | — | — | **Resolved by D-55** (2026-11-18): ESP32 + MAX30102 kit (budget); BP from an upper-arm cuff | Closed |
| OQ-17 | SMS / phone-call alerts to contacts who do not have the app? | In-app push only reaches contacts with the app | T-18.7 extension | Discuss after P18 (owner, 2026-11-18) | Owner, later |
| OQ-18 | Does the public NHANES linked mortality file give cardiovascular cause of death precisely enough? | — | — | **Answered by T-19.1** (2026-12-18, docs/02 §12.2): heart-disease death (`UCOD_LEADING` 001) is released for all cycles 1999–2018; stroke (005) is not released for 2015–2018. Primary outcome = heart-disease death; sensitivity: heart + stroke on 1999–2014, and all-cause | Closed |
| OQ-19 | Which IEEE venue (conference vs journal)? | Format, page limit, review bar | T-22.3 | An IEEE conference (e.g. INDICON, CONECCT) | Owner, by T-22.2 |
| OQ-20 | Is any part patentable (risk model + live vitals)? | Patent filing vs prior art; must not be claimed before checked | T-22.1 wording | Prior-art search (Google Patents, IN Patent Office) with the guide; hardware alone unlikely (D-61) | Owner with guide, before T-22.2 |
| OQ-21 | Framingham cannot be published. Use NHANES III as the external check instead? | — | — | **Resolved by D-63** (2026-12-18): NHANES III | Closed |

---

## 2a. Owner approval record (2026-10-11)

The project owner reviewed the documentation package and instructed: *"Everything is good. Let's go according to our recommendation only."* This resolves the open questions with the recommended answers below and authorises implementation (T-0.6).

| ID | Resolution | Status now |
|---|---|---|
| OQ-01 | Revised title and goal (D-23) and Task A framing (D-01) accepted | CONFIRMED |
| OQ-02 | 500k preference measured on usable labelled rows; reported honestly if unmet | CONFIRMED |
| OQ-03 | Still to be checked by the implementer in T-2.1 (not an owner decision) | OPEN (T-2.1) |
| OQ-04 | Stroke history excluded from the primary model; tested only in a sensitivity analysis | CONFIRMED |
| OQ-05 | Race/ethnicity, education and wealth/income excluded as model features; used only for subgroup fairness checks (owner decision 2026-10-12) | CONFIRMED |
| OQ-06 | Weighted metrics secondary, not primary | CONFIRMED |
| OQ-07 | Emergency number **112** (India), with generic wording | CONFIRMED |
| OQ-08 | Enriched 2023 experiment optional (P11), only if time allows | CONFIRMED (optional) |
| OQ-09 | Age as `_AGEG5YR` categories | CONFIRMED |
| OQ-10 | Subgroup metrics shown only with ≥ 100 positives | CONFIRMED |
| OQ-11 | DHS data request submitted by the owner (2026-10-12); awaiting approval email | IN PROGRESS |
| OQ-12 | Heart-age reference: non-smoker, no diabetes, SBP 125, cholesterol 4.66 mmol/L (180 mg/dL), BMI 22.5 — the published Framingham heart-age profile (D'Agostino 2008). Owner approved SBP 120 / 4.5 on 2026-10-12; corrected to the published values on 2026-10-18 after the R3 source check | CONFIRMED |
| UAT-web | Owner ran the built website locally (heartwise serve) and approved the 3D scroll scene, heart look and pages ("Everything is good", 2026-10-12) | CONFIRMED |
| OQ-13 | Owner's hero heart image is a look reference only; the site uses a separately sourced, licence-checked realistic 3D heart model (T-9.2) | CONFIRMED |
| T-13.4 | Simulated cohort design (docs/26 §3, §8) and assumptions (§5) approved as proposed: 10 lakh, men:women 70:30, ages 30-74, 65 % rural, visits 0/1/5/10, assumptions §5.1-§5.8 with sensitivity runs (owner reply "Prove" read as "Approve", 2026-10-18) | CONFIRMED |
| P11 | Optional extras (Hindi, dark theme, bootstrap uncertainty, anomaly reason, MLflow/Docker, LASI, NHIS) declined by the owner 2026-10-18 ("I don't need anything in that"); intentionally deferred | CONFIRMED |
| Owner sign-offs | T-8.2 references, T-8.4/S2 safety read-through, T-9.5/9.6/9.8/W4 look-and-feel, T-10.5/J7 UAT, T-10.6 academic report: approved by owner attestation 2026-10-18; no evaluator names or per-task UAT results were provided (reports/uat/uat_results.md) | CONFIRMED (attested) |
| Gate L | 10-year cohort model (Cox, 20261018-062527-cox) and its one-time test evaluation accepted (reports/cohort/gate_l.md); owner "I approve the gate L" 2026-10-18 | CONFIRMED |
| Gate K | Simulated cohort parameters frozen and validation accepted (reports/cohort/gate_k.md: 63 pass, 10 explained, 0 fail); owner "Approve gate K." 2026-10-18 | CONFIRMED |
| OQ-15 | Cohort model's 10-year prediction appears only on the Model & Data page and in the report; the Home page keeps only the WHO number, so users never see two future-risk numbers (owner decision 2026-10-18) | CONFIRMED |

Decisions D-01 and D-23 move from PROVISIONAL to CONFIRMED. Dataset-dependent decisions (D-02, D-05, D-07, D-17) remain PROVISIONAL until Gates A/B because they depend on the downloaded files.

## 3. Dataset-dependent decisions (cannot be finalised before Gate A/B)

| Item | Depends on | Where defined |
|---|---|---|
| Final feature schema (`configs/feature_schema.yaml`) | Codebook review, missingness, leakage audit | [04 §5](04_DATA_ARCHITECTURE.md) |
| Input form fields and ranges | Feature schema | [09](09_UI_UX_SPECIFICATION.md) |
| Plausibility rules | Feature definitions, observed ranges | [06](06_RELIABILITY_AND_UNCERTAINTY.md) |
| What-If actionable set | Final features | [07](07_EXPLAINABILITY_AND_WHAT_IF.md) |
| Class-imbalance handling | Measured prevalence | [05 §6](05_ML_METHODOLOGY.md) |
| Usable record count / 500k verdict | Profiling | [02 §7](02_DATASET_RESEARCH.md) |
| Final UI copy | OQ-01 + target | [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md) |

## Implementation evidence for D-67 · 18 December 2026

The [final ECG evaluation](../reports/ecg/results.md) supersedes the preliminary validation score. Keep the result experimental and separate from alarms. The two demo examples establish software parity only. The physical comparison and Gate O approval remain pending.
