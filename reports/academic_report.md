# HeartGuard — Academic evaluation report

**An educational heart-health website for Indian adults, combining a published 10-year cardiovascular risk model with a machine-learning model trained on India's National Family Health Survey (NFHS-5, 2019–21)**

Mini project · report version 2 (T-10.6, T-16.3, AC-DOC-04) · 2026-10-18
Models evaluated: NFHS-5 `20261017-195729-logistic-regression`; simulated-cohort 10-year model `20261018-062527-cox` · Not a medical device and not a diagnostic tool.

---

## Abstract

HeartGuard is a local website that gives Indian adults two clearly separated pieces of information:

1. **10-year risk of a heart attack or stroke** from the World Health Organization's 2019 South Asia risk model. This is a published model built from cohorts that followed people over time.
2. **A machine-learning model from NFHS-5** of how common *self-reported current heart disease* was among survey respondents with similar answers. Since D-052 (2026-10-18) its results appear only on the Model & Data page and in this report; the result page shows only the person's own 10-year risk.

The ML model was trained on 821,915 labelled respondents (6,120 positives, 0.745 %), using 11 features. Three candidates were compared under cross-validation: logistic regression, random forest and XGBoost. Logistic regression was selected by a pre-registered rule that prefers the simpler model when log losses are within 1 %. On a held-out test split evaluated exactly once, it reached:

- ROC-AUC 0.727 (95 % CI 0.704–0.750)
- log loss 0.0401
- expected calibration error 0.0007 (well calibrated)
- ROC-AUC 0.733 when refitted without nine held-out states and scored on them

The WHO engine reproduces all 2,100 published South Asia chart cells exactly.

Because no Indian 10-year follow-up data can be downloaded, a **simulated cohort** was also built: 10 lakh people, men : women 70 : 30, followed for 10 years with visits at years 0, 1, 5 and 10. Every parameter is taken from published Indian or South Asian studies, or is a stated assumption. The cohort matched its published targets (63 pass, 10 explained, 0 fail). A cause-specific Cox model was trained on it and evaluated once on 99,999 test people. It reached C-index 0.777 and observed/expected 1.006, and its average error against each person's known true 10-year risk was 1.0 percentage point. On the same 77,773 people aged 40–74, the WHO engine reached C 0.724 and under-predicted by about 11 %. The cohort results are labelled as simulated everywhere and are never shown as a personal prediction.

Discrimination is modest, and we argue this is the honest ceiling for a self-reported, cross-sectional target without cholesterol. The project's contribution is a complete, leakage-audited, calibrated and explainable pipeline with fail-closed safety behaviour, not high accuracy.

## 1. Introduction and objectives

Cardiovascular disease is the leading cause of death in India, and risk tools built for Western populations under-represent South Asians. The project set out to:

- **O1:** Give users a validated 10-year risk estimate suitable for South Asia, with a "heart age" and a What-If for modifiable factors.
- **O2:** Build, from Indian national survey data, a machine-learning model whose development is reproducible, leakage-resistant, calibrated and explainable, and present it honestly with its limits.
- **O3:** Wrap both in a safe, accessible website: emergency guidance, no diagnostic wording, and no number shown when inputs fall outside what a model supports.

The two engines answer different questions and are never merged into one number (decision D-28).

### 1.1 Related work (IEEE)

Most published machine-learning work on heart disease uses small clinical datasets, chiefly the UCI Cleveland set: a systematic review found UCI data in 25 of 32 studies [29]. On such data, hybrid and ensemble models (random forest with a linear model [17], stacked SVMs [20], voting ensembles [23]), Relief and LASSO feature selection [18], and pipelines that handle missing values and class imbalance [19] report accuracies of about 88–99 %. Random forest and XGBoost are usually the strongest learners [21], with logistic regression a competitive baseline [22]. Recent papers explain these models with SHAP and LIME and wrap them in user-facing tools [24]–[27]. Reviews name the open problems: small single-source datasets, little external validation, and bias across populations [28], [29].

HeartGuard differs in three ways:

- It trains on a nationally representative Indian survey (NFHS-5, 821,915 labelled respondents), not a few hundred hospital records. We found no IEEE paper that uses NFHS data.
- It reports calibration (expected calibration error, reliability curves) and a held-out-state check alongside discrimination; the studies above report mainly accuracy.
- Their accuracy figures are not comparable with ours. Their targets are clinically confirmed diagnoses in small, near-balanced samples; ours is self-reported current heart disease at 0.745 % prevalence.

## 2. Data

### 2.1 Source

The data are NFHS-5 (India DHS-VII, 2019–21) microdata from The DHS Program, used under an approved research request. They are never redistributed or committed to the repository. Three files were used:

| File | Records | Use |
|---|---:|---|
| Women (IAIR7E) | 724,115 | respondents aged 15–49 |
| Men (IAMR7E) | 101,839 | respondents aged 15–54 |
| Household members (IAPR7E) | 2,843,917 | men's height, weight and BMI, linked on cluster, household and line number (all 101,839 men matched) |

Every archive is pinned by SHA-256 in `configs/dataset_sources.yaml` and re-verified at extraction.

### 2.2 Target

The target is NFHS-5 item `s728e` (women) / `sm627e` (men): *"Do you currently have heart disease?"*. Yes = 1, no = 0, and "don't know" rows are excluded (4,039 rows, 0.49 %).

The target is **self-reported and cross-sectional**. It measures whether disease is known to exist *now*. It does not measure future events.

### 2.3 Cleaning and quality (Gate B)

- DHS non-answer codes become missing values, each with a recorded reason.
- Physiologically impossible values become missing. There is no outlier trimming.
- Blood-pressure pairs with diastolic ≥ systolic become missing.
- Women's and men's codings are harmonised to one meaning.
- Every exclusion reconciles: 825,954 extracted − 4,039 excluded = **821,915 usable** (720,556 women, 101,359 men). All usable records are used (D-045).

Positives: 6,120 (0.745 %). The survey-weighted prevalence is 0.76 %. Full counts are in [data_quality/data_quality.md](data_quality/data_quality.md).

### 2.4 Features

The model uses 11 features: sex, age, mean systolic BP, mean diastolic BP, random (non-fasting) glucose, BMI, tobacco smoking, smokeless tobacco, alcohol, diagnosed diabetes and diagnosed hypertension.

Some variables are deliberately not features:

- State, residence, education and wealth are used for subgroup checks only.
- Medication and treatment items are excluded at extraction.
- Other conditions are not used.

### 2.5 Leakage audit

| Check | Result |
|---|---|
| L1 target / post-outcome items not features | pass (automated) |
| L2 identifiers / survey-design columns not features | pass (automated) |
| L3 no single feature with ROC-AUC ≥ 0.90 | pass; highest is age, 0.64 |
| L4 no item asked only after a heart diagnosis | signed by owner |
| L5 preprocessing fitted on training rows only | enforced by tests |
| L6 test split used once | enforced in code; second run refused unless recorded |
| L7 reverse-causation register | signed; one note per feature, carried into the model card |

## 3. Methods

### 3.1 WHO 2019 South Asia risk engine

The engine implements the laboratory and non-laboratory models of Kaptoge et al., *Lancet Global Health* 2019;7:e1332–45. These are sex-specific Cox models for fatal and non-fatal myocardial infarction and stroke, combined into 10-year risk.

- **Coefficients:** taken from the paper's appendix and cross-checked against Table 2 and an independent CRAN implementation.
- **South Asia recalibration:** the factors are not published as numbers, so they were derived by fitting to the published regional charts.
- **Correctness:** the engine reproduces **all 1,400 laboratory and 700 non-laboratory chart cells exactly**.

Tests also cover monotonicity, applicability limits (ages 40–74), per-factor contributions, heart-age consistency and What-If rules.

### 3.2 Machine-learning pipeline

**Split.** A deterministic stratified split (seed 20261017) gives 70 / 10 / 10 / 10 % for train, validation, calibration and test: 575,340 / 82,192 / 82,191 / 82,192 rows. In addition, nine states (about 20 % per region) are marked for a geographic check. Their rows stay in the main split.

**Selection under few positives (D-046).** Each 10 % split holds only about 612 positives, below the 1,000-positive guard. So candidates were compared by **5-fold stratified cross-validated log loss on train + validation**, rather than on a single validation split. Hyperparameters were tuned by 3-fold CV on a subsample. A majority-class dummy and a prevalence dummy were scored on the same folds.

**Preprocessing.** The steps are:

- median imputation with missing-indicator columns for numeric features
- one-hot encoding with an explicit "not reported" level for categorical features

They are fitted inside each training fold only (L5).

**Candidates:**

- L2-regularised logistic regression (grid over C)
- random forest (random search)
- XGBoost (random search with early stopping)

**Selection rule.** The rule was fixed before training: lowest CV log loss, but a simpler model within 1 % of the best is preferred.

**Calibration.** "None", sigmoid and isotonic were compared by CV inside the calibration split. The method with the lowest log loss was chosen.

**Thresholds.** T_youden and T_sens80 are computed from development predictions for illustration only. The app never labels anyone with them.

**Final evaluation.** It runs once on the test split. Reported:

- 1,000-sample bootstrap 95 % CIs
- calibration curve
- survey-weighted metrics
- subgroup metrics, suppressed below 100 positives
- held-out-states check: refit without those states, score on all of their rows

**Explanations.** SHAP (linear explainer) on the log-odds scale. One-hot columns are summed back to the original question, with additivity checked to 1e-4. The global importance is the mean |SHAP| on 5,000 calibration-split rows.

**Reliability.** Before any number is shown:

- inputs are validated
- implausible combinations produce warnings
- inputs outside the training ranges (for example age > 54) **withhold** the ML estimate
- rare or sparse combinations are flagged

**ML What-If.** There are two separately labelled modes:

- **Intervention** allows only achievable changes: stop smoking, stop smokeless tobacco, stop alcohol, weight change up to 25 %.
- **Sensitivity** shows how the model responds to factors a person cannot directly change.

Results are given in percentage points with five fixed disclaimers. They are associations, not effects.

### 3.3 System

- **Backend:** Python 3.11 package `heartguard` (pandas, pandera, scikit-learn, XGBoost, SHAP, Pydantic), with a FastAPI local API on 127.0.0.1. The API has a CORS allow-list, a 16 KB body limit and never logs request bodies.
- **Model registry:** hashes every artifact and verifies the hashes before loading.
- **Fail-closed behaviour:** with no verified ACTIVE model, the API returns 503 and no number.
- **Frontend:** Vite with Three.js, GSAP and Lenis. It shows a scroll-driven 3D anatomy journey built in Blender and a Model & Data page that renders the reports.

### 3.4 Simulated Indian cohort and 10-year models (P13–P15)

**Why simulate:** a 10-year model needs people followed for 10 years. No such Indian dataset is downloadable (LASI Wave 2 is unreleased; CARRS and PURE are not public). The cohort is therefore simulated, labelled as simulated wherever it appears, and planned with the ADEMP structure (Morris et al. 2019). Full design: [docs/26](../docs/26_SIMULATED_COHORT_RESEARCH.md); every source: [docs/27](../docs/27_REFERENCES.md).

**Data-generating mechanism** (`configs/cohort_simulation.yaml`; every value carries its source and a check level):

- **People:** 1,000,000; men : women 70 : 30 (owner decision D-050); 65 % rural; ages 30–74, equal per 5-year band.
- **Baseline values:**
  - SBP, total and HDL cholesterol follow the NCD-RisC India means by age and sex, with ICMR-INDIAB spreads.
  - These values and a latent diabetes score are drawn jointly with assumed moderate correlations (D-053).
  - Smoking follows GATS-2.
  - Hypertension treatment by age and sex follows NCD-RisC 2019.
- **Each year:**
  - BP and lipids follow the age curves plus personal drift.
  - Quitting smoking, new diabetes (CARRS rates), and treatment and statin starts.
- **First MI or stroke:**
  - Cause-specific hazards with the INTERHEART (MI) and INTERSTROKE (stroke) relative risks. Joshi et al. 2007 found these similar in South Asians.
  - The age shape comes from SRS life tables × Million Death Study CVD shares.
  - The level is calibrated so that incidence matches PURE South Asia by sex (men 6.42, women 3.91 per 1,000 person-years), together with PURE's rural > urban ratio and the Million Death Study MI : stroke split.
- **Competing events:** non-CVD death from SRS × (1 − CVD share). Dropout is 10 % in year 1, then 3 % a year.

**Models:**

- **Features:** 10 features taken from one visit only (the baseline, or the landmark visit).
- **Outcome:** time to the first MI or stroke within 10 years, with non-CVD death competing and dropout censored.
- **Split:** people were split 70/10/10/10 by person, stratified on event and sex.
- **Candidates:**
  - dummy (Aalen–Johansen incidence)
  - cause-specific Cox (Breslow)
  - multinomial discrete-time logistic regression
  - discrete-time XGBoost
- **Selection:** lowest validation integrated Brier score; within 1 %, the simplest.
- **Calibration:** checked on the calibration split.
- **Test:** the test split was read once.
- **Measures:**
  - Wolbers' competing-risk C-index
  - cumulative/dynamic AUC at the horizon (IPCW)
  - Aalen–Johansen observed risk by tenth of predicted risk
  - observed/expected and calibration slope
  - **truth recovery:** mean absolute error against each test person's true risk, computed by re-simulating 20 futures per person without dropout
  - bootstrap 95 % intervals (100 resamples)
- **Landmarks:** the same pipeline was rerun from the year-1 and year-5 visits (T-15.7).

## 4. Results

### 4.1 Model comparison (5-fold CV on 657,532 rows, 4,896 positives)

| Candidate | CV log loss | ROC-AUC | PR-AUC | Brier |
|---|---:|---:|---:|---:|
| **Logistic regression (selected)** | 0.04038 | 0.728 | 0.037 | 0.00728 |
| Random forest | 0.04003 | 0.733 | 0.049 | 0.00724 |
| XGBoost | 0.03999 | 0.734 | 0.051 | 0.00722 |
| Prevalence dummy | 0.04390 | 0.500 | 0.007 | 0.00739 |

All three learners clearly beat the dummy. XGBoost had the lowest log loss, but logistic regression was within 1 % (0.96 % worse), so the pre-registered rule selected it. Its selection result was re-run and reproduced exactly (`train verify`).

The tree models' small gain in ranking (+0.006 AUC) did not justify less transparency, easier exact explanations, or a larger reproducibility surface.

### 4.2 Calibration

| Method | CV log loss inside calibration split |
|---|---:|
| **None (chosen)** | 0.039929 |
| Sigmoid | 0.039945 |
| Isotonic | 0.040049 |

The selected model was already well calibrated (development ECE 0.00059), so no calibrator was added.

### 4.3 Final test-set results (82,192 rows, 612 positives, evaluated once)

| Metric | Value | 95 % CI |
|---|---:|---|
| ROC-AUC | 0.727 | 0.704 – 0.750 |
| PR-AUC | 0.042 | 0.034 – 0.053 (prevalence 0.0074) |
| Log loss | 0.0401 | 0.0395 – 0.0408 |
| Brier score | 0.00727 | 0.00722 – 0.00731 |
| Brier skill vs prevalence | 0.017 | 0.011 – 0.023 |
| Expected calibration error | 0.0007 | 0.0005 – 0.0013 |
| Sensitivity / specificity at T_youden | 0.55 / 0.78 | 0.51–0.59 / 0.77–0.78 |
| Precision at T_youden | 0.018 | 0.017 – 0.020 |

- **Accuracy at 0.5 is 0.9926, identical to always answering "no".** Accuracy is therefore uninformative at this prevalence and is not used for selection.
- **Survey-weighted ROC-AUC:** 0.748.
- **Geographic generalisation:** refitted without nine held-out states and scored on their 129,839 rows, ROC-AUC was 0.733 and log loss 0.0396. That is no loss relative to the random test split. This is generalisation *within* NFHS-5, not external validation.

### 4.4 Subgroups (test split; suppressed below 100 positives)

| Subgroup | ROC-AUC |
|---|---:|
| Women | 0.720 |
| Men | suppressed (79 positives) |
| Age 15–24 | 0.649 |
| Age 25–34 | 0.656 |
| Age 35–44 | 0.697 |
| Age 45–54 | 0.751 |
| Urban | 0.759 |
| Rural | 0.716 |

Mean predicted minus observed is within ±0.003 in every reported subgroup, so calibration holds across groups. Discrimination is weakest among young respondents, where cases are rarest and probably most mixed in nature. All subgroups are in the [model card](final_evaluation/model_card.md).

### 4.5 What the model relies on (global mean |SHAP|, log-odds)

| Rank | Feature | Mean \|SHAP\| |
|---:|---|---:|
| 1 | Age | 0.299 |
| 2 | Diagnosed hypertension | 0.206 |
| 3 | Systolic BP | 0.082 |
| 4 | Diagnosed diabetes | 0.062 |
| 5 | Random glucose | 0.037 |
| 6–11 | Smokeless tobacco 0.030 · diastolic BP 0.023 · BMI 0.022 · smoking 0.022 · sex 0.013 · alcohol 0.002 | |

These rankings are plausible clinically. Lifestyle features carry little weight, as expected for a cross-sectional target: people often change behaviour after a diagnosis (reverse causation, register L7). The app therefore never presents any behaviour as protective.

### 4.6 Software quality and performance

- **Tests:** 276 Python tests across units, data, models, assessment, risk, safety, API, security and an end-to-end integration test (synthetic raw zips → full CLI pipeline → API → built site), plus Vitest suites for the website.
- **Static checks:** ruff, mypy and pip-audit, with no known vulnerabilities.
- **Latency** ([benchmarks](benchmarks/benchmarks.md), Apple Silicon, 100 requests each, median):

  | Endpoint | Median |
  |---|---:|
  | WHO risk | 1 ms |
  | ML assessment with SHAP explanation | 11 ms |
  | ML What-If | 16 ms |

  The target was ≤ 2 s.
- **Peak memory:** 2.3 GB, during model training (limit 12 GB).

### 4.7 Simulated cohort: does it match published Indian figures? (Gate K)

Validation: 63 pass, 10 explained, 0 fail, at ±10 % relative per sex ([validation.md](cohort/validation.md)).

| Target | Published | Simulated |
|---|---|---|
| CVD incidence, men / women (per 1,000 PY) | 6.42 / 3.91 | 6.30 / 3.83 |
| MI share of first events, men / women | 0.74 / 0.65 | 0.742 / 0.657 |
| SBP and cholesterol means (36 age-sex groups) | NCD-RisC | within 1.8 % |
| Smoking, men / women | 19.0 % / 2.0 % | 19.0 % / 2.0 % |
| Non-CVD death, year 1 | 1.12 % / 0.91 % | 1.11 % / 0.90 % |
| Relative risks recovered (8) | INTERHEART / INTERSTROKE | all within 8.3 % |

The 10 explained checks are hypertension prevalence at ages 35–59, which is 11–24 % below NCD-RisC because diastolic BP is not simulated.

### 4.8 Simulated cohort: 10-year models (Gate L)

**Validation split:** the integrated Brier scores were dummy 0.03572, Cox 0.03341, logistic 0.03340 and XGBoost 0.03328. Cox was selected as the simplest within 1 %. It needed no recalibration (slope 1.004 on the calibration split).

**Test split** (99,999 people, 5,772 events, read once):

| Measure | Cox (95 % bootstrap interval) |
|---|---|
| C-index | 0.777 (0.771–0.782) |
| AUC at 10 years | 0.781 (0.775–0.788) |
| Observed / expected | 1.006 (0.986–1.028) |
| Calibration slope | 1.010 (0.979–1.038) |
| Error vs true 10-year risk | 1.04 points (dummy 5.69) |

**Subgroups:** C-index 0.783 for women and 0.771 for men, and 0.780 rural vs 0.771 urban. Within narrow age bands it is 0.67–0.73, because age is the strongest predictor. Calibration is within 10 % in every subgroup.

### 4.9 WHO 2019 South Asia engine on the simulated cohort

| Measure (same 77,773 people, ages 40–74) | WHO 2019 South Asia | Cox model |
|---|---|---|
| C-index | 0.724 | 0.737 |
| Observed / expected | 1.123 (under-predicts by about 11 %) | 1.015 |
| Error vs true risk | 2.47 points | 1.24 points |

The model has a home advantage: the cohort's events were generated with the INTERHEART/INTERSTROKE relative risks that the model learns. The WHO engine is the independent comparator. Its good ranking (C 0.72) supports the realism of the cohort, and its 11 % under-prediction is typical of a risk score moved to a new population.

### 4.10 Predictions from later visits (landmark models)

| From | Window | Test people | C-index | O/E | Error vs true risk |
|---|---|---|---|---|---|
| Year-1 visit | 9 years | 88,104 | 0.778 | 1.001 | 1.02 points |
| Year-5 visit | 5 years | 71,682 | 0.784 | 0.992 | 0.79 points |

Year 10 is the end of follow-up, so nothing after it can be predicted or checked.

## 5. Discussion

### 5.1 Is ROC-AUC 0.73 good enough?

As a diagnostic or screening tool, no, and HeartGuard never presents it as one. For this target, it is close to what the data allow:

- **Label noise.** The outcome is self-reported. Undiagnosed heart disease, which is common in India, is labelled "no". This caps achievable discrimination.
- **Missing predictors.** Cholesterol, ECG, family history and lipid-lowering treatment are not in NFHS-5.
- **Population.** Ages 15–54, where heart disease is rare and heterogeneous (congenital, rheumatic and ischaemic).
- **No leakage-driven inflation.** The best single feature has AUC 0.64, and leakage checks L1–L7 pass. A much higher AUC on this target would be a warning sign.

The probabilities are **well calibrated** (ECE 0.0007, consistent across subgroups). A stated percentage therefore matches the observed frequency in comparable respondents, which is the property an educational tool most needs.

### 5.2 Why two engines

Future risk needs follow-up data, and NFHS-5 has none. The validated WHO model provides the personal 10-year number. The NFHS-5 model shows what Indian data reveals about current reported disease and its correlates. Keeping them separate prevents a cross-sectional prevalence estimate from being misread as a prognosis. The simulated cohort adds a third, clearly labelled piece: a demonstration of how a 10-year model is built and validated against a known truth on Indian-like data. It is not a replacement for a real Indian cohort.

### 5.3 Limitations

- The ML target is self-reported current disease, not incident disease. Associations are not causes, and reverse causation affects lifestyle features.
- The ML model covers ages 15–54 only. Older users receive only the WHO estimate, and the ML number is withheld.
- Men are under-represented (101,359 of 821,915). Men's subgroup metrics are suppressed because they have fewer than 100 test positives.
- Training is unweighted; survey-weighted metrics are reported as secondary.
- There is no external validation. The held-out-states check is within NFHS-5.
- No India-specific validation of the WHO 2019 model was found. Its South Asia recalibration factors were derived from the published charts.
- Per-prediction uncertainty intervals are not provided in this version.
- The heart-age reference now uses the published Framingham profile (SBP 125, cholesterol 4.66 mmol/L; R3 closed 2026-10-18). The supervisor's safety sign-off (S2) is still pending.
- **Simulated cohort:**
  - Its results describe simulated people.
  - Several parameters are assumptions (docs/26 §5): diabetes prevalence at 30–74, the MI : stroke split of new events, correlations, statin use, dropout, and treatment effect.
  - Diastolic BP, BMI and glucose are not simulated.
  - The 10-year model's strong results partly reflect that it learns the generator's own relative risks.

### 5.4 Future work

**A real Indian cohort** remains the key missing piece. The simulated cohort shows the method, but only real follow-up data can show how well a model predicts for real Indians.

**LASI.** The most valuable extension is the Longitudinal Ageing Study in India (adults 45+, Wave 1 2017–18, about 73,000 respondents):

- Wave 1 alone is still cross-sectional, but it covers the ages where heart disease occurs.
- Once Wave 2 individual-level data are released and linked, LASI would allow a genuinely **predictive** model of new heart disease in Indians.
- At the time of writing, Wave 2 fieldwork was planned for 2024–25, and no public data release has been announced.

Other extensions:

- per-prediction uncertainty (bootstrap ensembles)
- optional anomaly detection
- external validation of the WHO engine on an Indian cohort

## 6. Reproducibility

Anyone with their own DHS approval and the same three archives can reproduce every result:

```bash
pip install -r requirements.txt -r requirements-dev.txt && pip install -e . --no-deps
heartguard data register --source nfhs5_women_ir     --file IAIR7EDT.ZIP
heartguard data register --source nfhs5_men_mr       --file IAMR7EDT.ZIP
heartguard data register --source nfhs5_household_pr --file IAPR7EDT.ZIP
heartguard data extract && heartguard data clean && heartguard report data-quality
heartguard data split
heartguard train run && heartguard train select && heartguard train verify
heartguard model build && heartguard evaluate final && heartguard report model-card
python tools/reproducibility/check.py compare --baseline <baseline.json>

# simulated cohort and 10-year models (no DHS data needed)
heartguard cohort generate && heartguard cohort validate
heartguard data merge
heartguard cohort train && heartguard cohort evaluate
heartguard cohort train --landmark 1 && heartguard cohort evaluate --landmark 1
heartguard cohort train --landmark 5 && heartguard cohort evaluate --landmark 5
```

The cohort regenerates byte-identically from `configs/cohort_simulation.yaml` and seed 20261018 (gate K2).

- All seeds come from `configs/model_config.yaml`.
- Archive, extract, model-frame and model hashes are recorded at each stage.
- The comparison requires identical hashes, split ID and counts, and metrics within 1e-6 (NFR-REP-01).
- Details: [docs/20](../docs/20_REPRODUCIBILITY_AND_MLOPS.md). The clean re-run writes its result to `reports/reproducibility/result.md` (T-10.7, pending the owner's re-run).

## 7. Ethics and safety

- The site states on every result that it is not a diagnosis.
- Emergency guidance (call 112 for chest pain) is visible from every page.
- A safety test suite bans diagnostic and reassuring wording across all user-visible text.
- User inputs are never logged, stored or sent anywhere. They exist only in the page and in the memory of the local API request that answers them, and tests prove this.
- Survey microdata stay on the owner's machine under the DHS terms of use.

## References

1. Kaptoge S, et al. World Health Organization cardiovascular disease risk charts: revised models to estimate risk in 21 global regions. *Lancet Glob Health* 2019;7:e1332–e1345. doi:10.1016/S2214-109X(19)30318-3.
2. International Institute for Population Sciences (IIPS) and ICF. *National Family Health Survey (NFHS-5), 2019–21: India.* Mumbai: IIPS, 2021. Data: The DHS Program, IAIR7E / IAMR7E / IAPR7E.
3. Lundberg SM, Lee S-I. A unified approach to interpreting model predictions. *NeurIPS* 2017.
4. Pedregosa F, et al. Scikit-learn: machine learning in Python. *JMLR* 2011;12:2825–2830.
5. Chen T, Guestrin C. XGBoost: a scalable tree boosting system. *KDD* 2016.
6. IIPS. Longitudinal Ageing Study in India (LASI). https://www.iipsindia.ac.in/lasi
7. Morris TP, White IR, Crowther MJ. Using simulation studies to evaluate statistical methods. *Stat Med* 2019;38:2074–2102.
8. Office of the Registrar General, India. SRS based Abridged Life Tables 2016–20.
9. Ke C, Gupta R, Xavier D, et al. Divergent trends in ischaemic heart disease and stroke mortality in India from 2000 to 2015 (Million Death Study). *Lancet Glob Health* 2018;6:e914–e923.
10. NCD Risk Factor Collaboration. Worldwide trends in blood pressure 1975–2015 (*Lancet* 2017;389:37–55); cholesterol (*Nature* 2020;582:73–77); hypertension treatment and control 1990–2019 (*Lancet* 2021;398:957–980).
11. Yusuf S, Hawken S, Ounpuu S, et al. INTERHEART. *Lancet* 2004;364:937–952.
12. O'Donnell MJ, Chin SL, Rangarajan S, et al. INTERSTROKE. *Lancet* 2016;388:761–775.
13. Joshi P, Islam S, Pais P, et al. Risk factors for early myocardial infarction in South Asians. *JAMA* 2007;297:286–294.
14. Joseph P, Kutty VR, Mohan V, et al. CVD, mortality and modifiable risk factors in a South Asia cohort: a PURE substudy. *Eur Heart J* 2022;43:2831–2840.
15. Anjana RM, Unnikrishnan R, Deepa M, et al. ICMR-INDIAB. *Lancet Diabetes Endocrinol* 2023;11:474–489.
16. D'Agostino RB Sr, Vasan RS, Pencina MJ, et al. General cardiovascular risk profile for use in primary care (Framingham). *Circulation* 2008;117:743–753.
17. Mohan S, Thirumalai C, Srivastava G. Effective heart disease prediction using hybrid machine learning techniques. *IEEE Access* 2019;7:81542–81554. doi:10.1109/ACCESS.2019.2923707.
18. Ghosh P, Azam S, Jonkman M, et al. Efficient prediction of cardiovascular disease using machine learning algorithms with Relief and LASSO feature selection techniques. *IEEE Access* 2021;9:19304–19326. doi:10.1109/ACCESS.2021.3053759.
19. Rahim A, Rasheed Y, Azam F, et al. An integrated machine learning framework for effective prediction of cardiovascular diseases. *IEEE Access* 2021;9:106575–106588. doi:10.1109/ACCESS.2021.3098688.
20. Ali L, Niamat A, Khan JA, et al. An optimized stacked support vector machines based expert system for the effective prediction of heart failure. *IEEE Access* 2019;7:54007–54014. doi:10.1109/ACCESS.2019.2909969.
21. Harikarthik SK, Praveen A, Kowshik G, Lokeshwaran T. Heart disease prediction using XGBoost and random forest models. *Proc. ICMCSI*, IEEE, 2024. doi:10.1109/ICMCSI61536.2024.00009.
22. Naveen S, Ravindran SK, Shreya G, Ameen SN. Effective heart disease prediction framework using random forest and logistic regression. *Proc. ViTECoN*, IEEE, 2023. doi:10.1109/ViTECoN58111.2023.10157078.
23. Chen Y-H, Wu C. Improving heart disease diagnosis via a voting ensemble approach. *Proc. AVSS*, IEEE, 2025. doi:10.1109/AVSS65446.2025.11149905.
24. Sethi A, Dharmavaram S, Somasundaram SK. Explainable artificial intelligence (XAI) approach to heart disease prediction. *Proc. AIIoT*, IEEE, 2024. doi:10.1109/AIIoT58432.2024.10574635.
25. Madhusai B, Aarthi VPMB, Jenila C, Ajayreddy B. Explainable AI for cardiovascular health: a SHAP-based framework. *Proc. ICPCT*, IEEE, 2025. doi:10.1109/ICPCT64145.2025.10940403.
26. Nowrin NA, Al Mamun MR, Hossain SM, Uddin AI. Harnessing machine learning to forecast cardiovascular disease risk with explainable AI. *Proc. QPAIN*, IEEE, 2025. doi:10.1109/QPAIN66474.2025.11172267.
27. Gadde A, Chintala S. Comprehensive study on heart disease prediction and risk stratification using explainable artificial intelligence technique. *Proc. ICISCN*, IEEE, 2025. doi:10.1109/ICISCN64258.2025.10934680.
28. Jesmin Mofi S, Madhavan K, Pavithra S. Artificial intelligence and machine learning in cardiovascular risk prediction: a comprehensive review of models and validation and multimodal imaging approaches. *Proc. ICDSAAI*, IEEE, 2025. doi:10.1109/ICDSAAI65575.2025.11011725.
29. Prakoso SD, Permanasari AE, Pratama AR. Heart disease prediction using machine learning: a systematic literature review. *Proc. ICITACEE*, IEEE, 2023. doi:10.1109/ICITACEE58587.2023.10277209.

The full list, with what each source contributed and how it was checked, is in [docs/27](../docs/27_REFERENCES.md).

Appendices (generated from the pipeline):

- [Model card](final_evaluation/model_card.md)
- [Data-quality report](data_quality/data_quality.md)
- [Gate A](data_quality/gate_a.md) · [Gate B](data_quality/gate_b.md)
- [Benchmarks](benchmarks/benchmarks.md)
- [UAT results](uat/uat_results.md)
- Simulated cohort: [validation](cohort/validation.md) · [Gate K](cohort/gate_k.md) · [10-year evaluation](cohort/evaluation.md) · [landmark year 1](cohort/evaluation_L1.md) · [landmark year 5](cohort/evaluation_L5.md) · [model card](cohort/model_card.md) · [Gate L](cohort/gate_l.md)
