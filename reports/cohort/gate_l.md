# Gate L — 10-year models on the simulated cohort (T-15.6)

> Simulated cohort (1,000,000 people, parameters from published Indian studies). The results describe simulated people, not real patients (D-048). They appear only on the Model & Data page and in the report (OQ-15).

**Status: Gate L MET. L1–L3 automated (GATES.md); L4 approved by the owner on 2026-10-18.**

## 1. What was done

| Step | Result |
|---|---|
| T-15.1 Data | Features from the **baseline visit only** (10 inputs, listed in `configs/cohort_model.yaml`). Outcome: first MI or stroke within 10 years, non-CVD death competing, dropout censored. People split by `person_id`, stratified on event and sex: train 700,000 · validation 100,000 · calibration 100,001 · test 99,999. A test proves that later visits cannot change the features. |
| True risk (the answer key) | Each test person's true 10-year risk was recomputed from the generator: 20 simulated futures per person, no dropout, with the event probability added up exactly. Mean 7.1 %, median Monte Carlo error 0.0035. |
| T-15.2 Candidates | Dummy, cause-specific Cox, discrete-time logistic, discrete-time XGBoost. All produce a 10-year cumulative incidence with death competing, and all ran on the full training split. |
| Selection (validation) | Integrated Brier: XGBoost 0.03328, logistic 0.03340, **Cox 0.03341**, dummy 0.03572. The pre-set rule is "lowest, but within 1 % take the simplest", so **Cox** was selected (0.37 % behind XGBoost, AUC 0.778 vs 0.780). |
| T-15.3 Calibration | On the calibration split: intercept 0.0003, slope 1.004, inside the configured band, so no recalibration was applied. Thresholds are reported for illustration only. |
| T-15.4 / T-15.5 Test (read once) | Results below; a second evaluation is refused (gate L2). Model `20261018-062527-cox`, SHA-256 `ed7a0407ce201dd5…`, verified on load (gate L3). |

## 2. Test results (99,999 people, 5,772 first events; 95 % bootstrap intervals, 100 resamples)

| Measure | Selected model (Cox) |
|---|---|
| C-index (Wolbers, 10 y) | **0.777** (0.771–0.782) |
| AUC at 10 years | **0.781** (0.775–0.788) |
| Observed / expected | **1.006** (0.986–1.028) |
| Calibration slope | **1.010** (0.979–1.038) |
| Error vs true risk (mean absolute) | **1.04 percentage points** (dummy: 5.69) |
| Integrated Brier score | 0.03336 |

Calibration by tenth of predicted risk tracks the observed risk from 1.3 % to 25 %. The lowest tenth is slightly over-predicted (0.75 % predicted vs 0.39 % observed).

## 3. WHO 2019 South Asia engine vs the model (same 77,773 people aged 40–74)

| Measure | WHO 2019 South Asia | Model |
|---|---|---|
| C-index | 0.724 (0.718–0.729) | 0.737 (0.732–0.743) |
| AUC at 10 years | 0.728 (0.722–0.734) | 0.743 (0.737–0.749) |
| Observed / expected | 1.123 (1.092–1.151): **WHO under-predicts by about 11 %** | 1.015 (0.987–1.039) |
| Error vs true risk | 2.47 points | 1.24 points |

**How to read this fairly:** the cohort's events were generated with the INTERHEART / INTERSTROKE relative risks, and the model learns from that same data, so it has a home advantage. The WHO engine was built on other cohorts and is an independent check. WHO still ranks people well (C 0.72) on these simulated Indian adults, which supports the realism of the cohort. The 11 % under-prediction is within what is usually seen when a risk score is moved to a new population.

## 4. Subgroups (test)

| Group | People | C-index | O/E | Error vs truth |
|---|---|---|---|---|
| Women / men | 30,059 / 69,940 | 0.783 / 0.771 | 1.00 / 1.01 | 0.85 / 1.12 points |
| Rural / urban | 64,868 / 35,131 | 0.780 / 0.771 | 0.99 / 1.03 | 1.02 / 1.08 points |
| Age 30–49 / 50–59 / 60–74 | 44,574 / 22,011 / 33,414 | 0.733 / 0.681 / 0.673 | 0.90 / 1.10 / 0.99 | 0.40 / 1.08 / 1.87 points |

Discrimination within a narrow age band is lower than overall, as expected, because age is the strongest predictor. Calibration is off by up to 10 % at ages 30–59 (over-predicts at 30–49, under-predicts at 50–59). There is only one source in this evaluation (`simulated_cohort`); results are split by source as soon as another source has 10-year outcomes (D-051).

## 5. What drives the predictions (Cox, contributions to the CVD log-hazard)

Age (largest), current smoking, systolic BP, HDL (protective), urban residence (lower risk, from the PURE rural > urban ratio), diabetes, total cholesterol, male sex, BP treatment. Statin use has almost no effect because only 5 % of people with high cholesterol take one (assumption, docs/26 §5.7).

## 6. Problems found during P15 and fixed

1. **Controls dropped at the 10-year mark:** people still event-free at the end of follow-up have time exactly 10.0, and an early version excluded them from the controls. AUC came out at 0.58 against a C-index of 0.77. Fixed, and covered by a test.
2. **Dummy calibration slope:** a model that gives everyone the same risk has no slope. An early version printed a meaningless number; it is now reported as undefined.
3. **C-index speed:** replaced by an exact O(n log n) version, proven equal to the pairwise definition by a test.

## 7. Limits

All limits of the cohort carry over (gate_k.md §5): assumption-level parameters, no diastolic BP, BMI or glucose, and about 30 % dropout. The model is a teaching and research artefact. It is never shown as a personal prediction on Home (OQ-15, D-052).

## 7a. Addendum: predictions from later visits (T-15.7, owner request after approval, 2026-10-18)

The same pipeline was rerun from the year-1 and year-5 visits. It uses that visit's measurements and predicts the rest of the 10 years. People keep the split decided at baseline. Year 10 is the end of follow-up, so nothing after it can be predicted or checked.

| From | Window | Test people | Model (rule-selected) | C-index | O/E | Error vs true risk |
|---|---|---|---|---|---|---|
| Year-1 visit | 9 years | 88,104 | Cox | 0.778 (0.772–0.782) | 1.001 (0.978–1.026) | 1.02 points |
| Year-5 visit | 5 years | 71,682 | Cox | 0.784 (0.777–0.792) | 0.992 (0.960–1.019) | 0.79 points |

There is no WHO comparison for these, because WHO predicts exactly 10 years. Each test split was read once (gate L5). Details: [evaluation_L1.md](evaluation_L1.md), [evaluation_L5.md](evaluation_L5.md). This addendum was added after the owner approved Gate L, so it is presented again in the P16 report.

## 8. Gate L checklist

| Item | Status |
|---|---|
| L1 tests (splits, leakage, person-years, metrics, models, pipeline) | MET |
| L2 test split read once | MET |
| L3 model verified by SHA-256 and matches the evaluation | MET |
| L4 owner approval of this record | MET (2026-10-18) |
| L5 landmark models evaluated once (addendum) | MET |

Files: [evaluation.md](evaluation.md) · [evaluation.json](evaluation.json) · [model_card.md](model_card.md) · [model_comparison.json](model_comparison.json). Config: `configs/cohort_model.yaml` (SHA-256 `3659a7317b1ed82a…`).

**Owner approval:** project owner, 2026-10-18 ("I approve the gate L")
