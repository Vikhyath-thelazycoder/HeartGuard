# Landmark model from the year-1 visit — 9-year risk (T-15.7)

> Simulated cohort (1,000,000 people, parameters from published Indian studies). Results describe simulated people, not real patients (D-048).

Model `20261018-063924-cox-L1` — **Cox proportional hazards (cause-specific)**. Test split read once: 88,104 people, 5,177 first MI or stroke.

## Model selection on the validation split (T-15.2)

| Model | Integrated Brier | Brier 9 y | AUC 9 y | C-index | O/E | Slope |
|---|---|---|---|---|---|---|
| Dummy (same risk for everyone) | 0.034088 | 0.062319 | 0.5 | 0.5 | 0.9976 | None |
| Cox proportional hazards (cause-specific) **(selected)** | 0.031896 | 0.057235 | 0.7811 | 0.7761 | 0.9991 | 0.9875 |
| Discrete-time logistic regression | 0.031888 | 0.057212 | 0.7813 | 0.7763 | 0.9935 | 0.9993 |
| Discrete-time XGBoost | 0.03177 | 0.056975 | 0.7844 | 0.7794 | 1.0 | 0.9946 |

Rule: lowest validation integrated Brier; within 1%, the simplest. Calibration split: intercept -0.0196, slope 0.9981; recalibrated: no (within the configured band).

## Test split (estimate, 95 % bootstrap interval)

| Measure | Selected model |
|---|---|
| C-index (Wolbers, 9 y) | 0.7776 (0.7720–0.7818) |
| AUC at 9 years | 0.7827 (0.7770–0.7875) |
| Observed / expected | 1.0005 (0.9775–1.0256) |
| Calibration slope | 1.0093 (0.9764–1.0319) |
| Mean absolute error vs true risk | 0.0102 (0.0101–0.0102) |
| Integrated Brier score | 0.031919 |

True risk (the estimand): mean 0.0667; 20 simulated paths per person, median Monte Carlo SE 0.00303. The dummy model's error vs true risk is 0.0537.

## Calibration at 9 years (test)

| Risk group | People | Predicted | Observed (Aalen–Johansen) |
|---|---|---|---|
| 1 | 8,811 | 0.0069 | 0.0047 |
| 2 | 8,810 | 0.0120 | 0.0086 |
| 3 | 8,810 | 0.0175 | 0.0149 |
| 4 | 8,811 | 0.0247 | 0.0226 |
| 5 | 8,810 | 0.0344 | 0.0374 |
| 6 | 8,810 | 0.0475 | 0.0495 |
| 7 | 8,811 | 0.0646 | 0.0716 |
| 8 | 8,810 | 0.0887 | 0.0879 |
| 9 | 8,810 | 0.1278 | 0.1281 |
| 10 | 8,811 | 0.2419 | 0.2381 |

No WHO comparison here: the WHO engine predicts exactly 10 years, and this window is 9 years.

## Subgroups (test)

| By | Group | People | Events | C-index | AUC 9 y | O/E | MAE vs truth |
|---|---|---|---|---|---|---|---|
| sex | female | 26,721 | 1,198 | 0.7818 | 0.7866 | 0.9933 | 0.0083 |
| sex | male | 61,383 | 3,979 | 0.7727 | 0.778 | 1.003 | 0.011 |
| residence | rural | 57,277 | 3,564 | 0.78 | 0.7868 | 0.9906 | 0.01 |
| residence | urban | 30,827 | 1,613 | 0.7717 | 0.7728 | 1.0206 | 0.0105 |
| age_band | 30-49 | 37,590 | 609 | 0.7391 | 0.7382 | 0.9166 | 0.0038 |
| age_band | 50-59 | 19,603 | 1,049 | 0.6907 | 0.6914 | 1.0807 | 0.0094 |
| age_band | 60+ | 30,911 | 3,519 | 0.6758 | 0.6838 | 0.9893 | 0.0183 |
| source | simulated_cohort | 88,104 | 5,177 | 0.7776 | 0.7827 | 1.0005 | 0.0102 |

## Illustrative thresholds (reporting only — no threshold is used to decide anything)

| Predicted 9-y risk ≥ | Share of people | Sensitivity | Specificity |
|---|---|---|---|
| 10% | 21.2% | 56.7% | 81.2% |
| 20% | 6.0% | 25.2% | 95.3% |

## What drives the predictions (5,000 test people; contributions to the CVD log-hazard / log-odds)

| Feature | Mean absolute contribution | Direction |
|---|---|---|
| age | 0.7333 | raises risk |
| current_smoker | 0.2019 | raises risk |
| sbp | 0.197 | raises risk |
| hdl_mmol | 0.1914 | lowers risk |
| diabetes | 0.1565 | raises risk |
| urban | 0.1445 | lowers risk |
| total_cholesterol_mmol | 0.1148 | raises risk |
| male | 0.0981 | raises risk |
| bp_treated | 0.0511 | raises risk |
| statin | 0.0003 | raises risk |
