# Landmark model from the year-5 visit — 5-year risk (T-15.7)

> Simulated cohort (1,000,000 people, parameters from published Indian studies). Results describe simulated people, not real patients (D-048).

Model `20261018-064036-cox-L5` — **Cox proportional hazards (cause-specific)**. Test split read once: 71,682 people, 2,824 first MI or stroke.

## Model selection on the validation split (T-15.2)

| Model | Integrated Brier | Brier 5 y | AUC 5 y | C-index | O/E | Slope |
|---|---|---|---|---|---|---|
| Dummy (same risk for everyone) | 0.024085 | 0.040415 | 0.5 | 0.5 | 0.9928 | None |
| Cox proportional hazards (cause-specific) **(selected)** | 0.022967 | 0.038004 | 0.7814 | 0.7763 | 0.9914 | 0.9768 |
| Discrete-time logistic regression | 0.022965 | 0.037997 | 0.7814 | 0.7763 | 0.9887 | 0.9823 |
| Discrete-time XGBoost | 0.022879 | 0.03783 | 0.7869 | 0.7818 | 0.9929 | 0.9815 |

Rule: lowest validation integrated Brier; within 1%, the simplest. Calibration split: intercept 0.0128, slope 1.0098; recalibrated: no (within the configured band).

## Test split (estimate, 95 % bootstrap interval)

| Measure | Selected model |
|---|---|
| C-index (Wolbers, 5 y) | 0.7844 (0.7768–0.7919) |
| AUC at 5 years | 0.7893 (0.7816–0.7971) |
| Observed / expected | 0.9919 (0.9599–1.0191) |
| Calibration slope | 1.0218 (0.9888–1.0584) |
| Mean absolute error vs true risk | 0.0079 (0.0078–0.0079) |
| Integrated Brier score | 0.022696 |

True risk (the estimand): mean 0.0423; 20 simulated paths per person, median Monte Carlo SE 0.00117. The dummy model's error vs true risk is 0.0358.

## Calibration at 5 years (test)

| Risk group | People | Predicted | Observed (Aalen–Johansen) |
|---|---|---|---|
| 1 | 7,169 | 0.0041 | 0.0028 |
| 2 | 7,168 | 0.0072 | 0.0055 |
| 3 | 7,168 | 0.0106 | 0.0082 |
| 4 | 7,168 | 0.0148 | 0.0149 |
| 5 | 7,168 | 0.0204 | 0.0184 |
| 6 | 7,168 | 0.0283 | 0.0293 |
| 7 | 7,168 | 0.0390 | 0.0409 |
| 8 | 7,168 | 0.0545 | 0.0569 |
| 9 | 7,168 | 0.0809 | 0.0815 |
| 10 | 7,169 | 0.1630 | 0.1607 |

No WHO comparison here: the WHO engine predicts exactly 10 years, and this window is 5 years.

## Subgroups (test)

| By | Group | People | Events | C-index | AUC 5 y | O/E | MAE vs truth |
|---|---|---|---|---|---|---|---|
| sex | female | 22,077 | 685 | 0.7919 | 0.7961 | 1.0055 | 0.0066 |
| sex | male | 49,605 | 2,139 | 0.7791 | 0.7845 | 0.9879 | 0.0084 |
| residence | rural | 46,595 | 1,982 | 0.787 | 0.7932 | 1.0017 | 0.0079 |
| residence | urban | 25,087 | 842 | 0.7758 | 0.778 | 0.9685 | 0.0078 |
| age_band | 30-49 | 25,469 | 231 | 0.7315 | 0.7301 | 0.8541 | 0.0026 |
| age_band | 50-59 | 16,868 | 463 | 0.7133 | 0.7135 | 1.031 | 0.0052 |
| age_band | 60+ | 29,345 | 2,130 | 0.694 | 0.7013 | 1.0001 | 0.014 |
| source | simulated_cohort | 71,682 | 2,824 | 0.7844 | 0.7893 | 0.9919 | 0.0079 |

## Illustrative thresholds (reporting only — no threshold is used to decide anything)

| Predicted 5-y risk ≥ | Share of people | Sensitivity | Specificity |
|---|---|---|---|
| 10% | 10.4% | 39.3% | 90.9% |
| 20% | 2.0% | 12.5% | 98.5% |

## What drives the predictions (5,000 test people; contributions to the CVD log-hazard / log-odds)

| Feature | Mean absolute contribution | Direction |
|---|---|---|
| age | 0.7085 | raises risk |
| hdl_mmol | 0.268 | lowers risk |
| diabetes | 0.2155 | raises risk |
| sbp | 0.19 | raises risk |
| current_smoker | 0.1859 | raises risk |
| urban | 0.1513 | lowers risk |
| total_cholesterol_mmol | 0.1139 | raises risk |
| male | 0.1099 | raises risk |
| bp_treated | 0.0576 | raises risk |
| statin | 0.0013 | raises risk |
