# Model card — HeartGuard `20261017-195729-logistic-regression`

> Generated from `artifacts/models/20261017-195729-logistic-regression/manifest.json` and `reports/` files. Sections marked ✍ need human review before Gate E.

## 1. Model purpose ✍
HeartGuard's NFHS-5 machine-learning model estimates how likely an Indian respondent with these values is to report *already having* heart disease. The user-facing 10-year risk comes from the separate WHO 2019 South-Asia engine. This model is **not a diagnostic tool** and not a future-risk estimate.

## 2. Target
- NFHS-5 item `s728e` (women) / `sm627e` (men): currently has heart disease; yes = 1, no = 0; "don't know" excluded.
- Binary, self-reported, cross-sectional.

## 3. Intended users
Students, faculty evaluators, developers and researchers, and users exploring a labelled educational prototype.

## 4. Dataset
- NFHS-5 women 724,115 + men 101,839 records; dataset version `nfhs5-v1`.
- Retained labelled rows: 821,915; exclusions: target_dont_know 4,039.
- Split `f35896c3529888a4` (seed 20261017): train 575,340 (0.7446% positive), validation 82,192 (0.7446% positive), calibration 82,191 (0.7446% positive), test 82,192 (0.7446% positive).
- Features (schema v1): sex, age_years, systolic_bp_mean, diastolic_bp_mean, random_glucose, bmi, smokes_tobacco, uses_smokeless_tobacco, drinks_alcohol, has_diabetes, has_hypertension.

## 5. Training methodology
- Algorithm `logistic_regression`; hyperparameters `{"C": 0.3}`.
- Tuning: 7 configurations, 3-fold CV on a subsample; comparison by 5-fold out-of-fold log loss on train + validation (cv_train_validation, D-046).
- Final fit on 657,532 rows; seed 20261019.

| Candidate | Log loss | ROC-AUC | PR-AUC | Brier |
|---|---:|---:|---:|---:|
| logistic_regression (selected) | 0.04038 | 0.7284 | 0.0369 | 0.00728 |
| random_forest | 0.04003 | 0.7330 | 0.0494 | 0.00724 |
| xgboost | 0.03999 | 0.7337 | 0.0511 | 0.00722 |
| dummy_prevalence | 0.04390 | 0.4999 | 0.0074 | 0.00739 |

## 6. Metrics (test set, evaluated once)
Evaluated 2026-10-17 on 82,192 rows (612 positive); bootstrap 1000 resamples.

| Metric | Value | 95% CI |
|---|---:|---|
| Log loss | 0.0401 | 0.0395 – 0.0408 |
| Brier score | 0.0073 | 0.0072 – 0.0073 |
| Brier skill | 0.0167 | 0.0107 – 0.0226 |
| ROC-AUC | 0.7269 | 0.7041 – 0.7503 |
| PR-AUC | 0.0420 | 0.0345 – 0.0533 |
| ECE | 0.0007 | 0.0005 – 0.0013 |
| Accuracy (0.5) | 0.9926 | 0.9926 – 0.9926 |
| Sensitivity (T_youden) | 0.5507 | 0.5114 – 0.5899 |
| Specificity (T_youden) | 0.7776 | 0.7746 – 0.7804 |
| Precision (T_youden) | 0.0182 | 0.0170 – 0.0195 |

Majority-class accuracy (always 'no'): 0.9926.
Survey-weighted: Brier 0.00731, ROC-AUC 0.7484.
Held-out states [4, 7, 11, 16, 21, 23, 28, 30, 35]: ROC-AUC 0.7330, log loss 0.03964 on 129,839 rows. Refitted without these states' rows; scored on all of their rows. Geographic generalization within NFHS-5, not external validation.

## 7. Calibration
Method `none`, fitted on the calibration split only; development ECE before/after 0.00059 / 0.00059.

| Threshold | Value | Sensitivity | Specificity | Precision |
|---|---:|---:|---:|---:|
| T_youden | 0.0070 | 0.562 | 0.775 | 0.018 |
| T_sens80 | 0.0048 | 0.800 | 0.481 | 0.011 |
| 0.5 | 0.5000 | 0.000 | 1.000 | — |

Experimental cut-offs from development predictions (D-13). They illustrate trade-offs only and are never used to label anyone in the app.

## 8. Limitations ✍
- Self-reported current heart disease: undiagnosed disease is counted as 'no' and the model describes how common the condition is now, not anyone's future risk.
- Cross-sectional survey: behaviours and measurements were recorded after any diagnosis (reverse causation); associations are not causes.
- Indian women aged 15-49 and men aged 15-54 only; not valid for older adults.
- No cholesterol in NFHS-5. Training is unweighted; weighted results are secondary.
- No external validation; the held-out-states check measures geographic generalization within NFHS-5 only.
- Reverse-causation notes (L7):
  - **systolic_bp_mean**: Measured after any diagnosis: heart and BP medicines can lower it in cases (medication items are excluded but their effect remains).
  - **diastolic_bp_mean**: As systolic: treatment after diagnosis can lower measured values.
  - **random_glucose**: Non-fasting and measured after any diagnosis: treatment and diet changes can lower it in cases.
  - **bmi**: Weight can change after diagnosis (illness or advice to lose weight).
  - **smokes_tobacco**: People told they have heart disease are usually advised to stop smoking, so current smoking can be lower among cases than before diagnosis; the association is understated and must not be read as 'smoking protects'.
  - **uses_smokeless_tobacco**: Same as smoking: advice to quit after diagnosis can weaken the association.
  - **drinks_alcohol**: People with heart disease may stop drinking after diagnosis; the association can be reversed or weakened.
  - **has_diabetes**: A known cause of heart disease; diagnosis is also more likely with more contact with health services (detection bias).
  - **has_hypertension**: A known cause of heart disease, but also more likely to be diagnosed in people already seeing a doctor for their heart (detection bias).

## 9. Population considerations ✍
| Subgroup | Rows | Positives | ROC-AUC | Brier | Mean predicted − observed |
|---|---:|---:|---:|---:|---:|
| sex: female | 72,056 | 533 | 0.7196 | 0.00722 | -0.00003 |
| sex: male | 10,136 | 79 | withheld (< 100 positives) | | |
| age: 15-24 | 27,082 | 111 | 0.6487 | 0.00399 | -0.00016 |
| age: 25-34 | 24,736 | 160 | 0.6556 | 0.00634 | -0.00044 |
| age: 35-44 | 19,985 | 202 | 0.6970 | 0.00988 | -0.00015 |
| age: 45-54 | 10,389 | 139 | 0.7509 | 0.01300 | 0.00178 |
| residence: urban | 20,620 | 161 | 0.7588 | 0.00754 | 0.00020 |
| residence: rural | 61,572 | 451 | 0.7157 | 0.00717 | -0.00006 |
| education level: no education | 18,017 | 169 | 0.7183 | 0.00908 | -0.00020 |
| education level: primary | 9,532 | 84 | withheld (< 100 positives) | | |
| education level: secondary | 42,720 | 301 | 0.7161 | 0.00689 | -0.00032 |
| education level: higher | 11,923 | 58 | withheld (< 100 positives) | | |
| wealth index: poorest | 16,826 | 111 | 0.6900 | 0.00649 | 0.00022 |
| wealth index: poorer | 18,393 | 149 | 0.7300 | 0.00783 | -0.00100 |
| wealth index: middle | 17,137 | 149 | 0.6744 | 0.00853 | -0.00118 |
| wealth index: richer | 15,954 | 114 | 0.7507 | 0.00701 | 0.00060 |
| wealth index: richest | 13,882 | 89 | withheld (< 100 positives) | | |
| region: central | 19,470 | 99 | withheld (< 100 positives) | | |
| region: east | 13,351 | 120 | 0.7331 | 0.00867 | -0.00149 |
| region: north | 16,671 | 135 | 0.7066 | 0.00791 | -0.00055 |
| region: northeast | 11,417 | 125 | 0.6959 | 0.01079 | -0.00266 |
| region: south | 12,946 | 99 | withheld (< 100 positives) | | |
| region: west | 8,337 | 34 | withheld (< 100 positives) | | |

Differences between groups are described, not explained; they are not causal.

## 10. Known risks ✍
Misreading the output as personal future risk; use outside ages 15–54; false reassurance from a low value; reading What-If changes as treatment effects.

## 11. Prohibited interpretations
Not a diagnosis. Not future risk. SHAP values are not causes. What-If is not an intervention effect. Thresholds are experimental, not clinical. Calibration does not imply clinical validity.

## 12. Provenance
- Git commit `none`; created 2026-10-17 19:57 UTC.
- Artifact SHA-256: `model.joblib` fd5fefaef3677f72…, `reference_profile.json` e707794904a6c3c2…, `shap_background.npy` ce1bc544059dc05b…, `shap_global.json` 274e595bde53043d…
- Libraries: python 3.11.17, platform macOS-26.7.1-arm64-arm-64bit, numpy 2.4.6, pandas 3.0.6, scikit-learn 1.9.1, xgboost 3.2.0
