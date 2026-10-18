# 10-year cohort model — final evaluation (T-15.5)

> Simulated cohort (1,000,000 people, parameters from published Indian studies). Results describe simulated people, not real patients (D-048).

Model `20261018-062527-cox` — **Cox proportional hazards (cause-specific)**. Test split read once: 99,999 people, 5,772 first MI or stroke.

## Model selection on the validation split (T-15.2)

| Model | Integrated Brier | Brier 10 y | AUC 10 y | C-index | O/E | Slope |
|---|---|---|---|---|---|---|
| Dummy (same risk for everyone) | 0.035722 | 0.066499 | 0.5 | 0.5 | 0.9991 | None |
| Cox proportional hazards (cause-specific) **(selected)** | 0.033405 | 0.061028 | 0.7781 | 0.7733 | 1.0042 | 0.9778 |
| Discrete-time logistic regression | 0.033397 | 0.061004 | 0.7782 | 0.7735 | 0.9971 | 0.9915 |
| Discrete-time XGBoost | 0.033283 | 0.060767 | 0.7802 | 0.7753 | 1.0049 | 0.9831 |

Rule: lowest validation integrated Brier; within 1%, the simplest. Calibration split: intercept 0.0003, slope 1.0041; recalibrated: no (within the configured band).

## Test split (estimate, 95 % bootstrap interval)

| Measure | Selected model |
|---|---|
| C-index (Wolbers, 10 y) | 0.7770 (0.7714–0.7824) |
| AUC at 10 years | 0.7813 (0.7748–0.7876) |
| Observed / expected | 1.0061 (0.9863–1.0278) |
| Calibration slope | 1.0103 (0.9793–1.0382) |
| Mean absolute error vs true risk | 0.0104 (0.0104–0.0105) |
| Integrated Brier score | 0.033363 |

True risk (the estimand): mean 0.0714; 20 simulated paths per person, median Monte Carlo SE 0.00355. The dummy model's error vs true risk is 0.0569.

## Calibration at 10 years (test)

| Risk group | People | Predicted | Observed (Aalen–Johansen) |
|---|---|---|---|
| 1 | 10,000 | 0.0075 | 0.0039 |
| 2 | 10,000 | 0.0129 | 0.0115 |
| 3 | 10,000 | 0.0189 | 0.0151 |
| 4 | 10,000 | 0.0267 | 0.0269 |
| 5 | 9,999 | 0.0373 | 0.0378 |
| 6 | 10,000 | 0.0514 | 0.0542 |
| 7 | 10,000 | 0.0699 | 0.0756 |
| 8 | 10,000 | 0.0951 | 0.0997 |
| 9 | 10,000 | 0.1362 | 0.1370 |
| 10 | 10,000 | 0.2544 | 0.2488 |

## WHO 2019 South Asia engine vs the selected model, same 77,773 people (40-74 at baseline (WHO chart range)) (T-15.4)

| Measure | WHO 2019 South Asia | Selected model |
|---|---|---|
| C-index (Wolbers, 10 y) | 0.7238 (0.7176–0.7286) | 0.7373 (0.7317–0.7427) |
| AUC at 10 years | 0.7282 (0.7217–0.7343) | 0.7425 (0.7365–0.7488) |
| Observed / expected | 1.1228 (1.0924–1.1510) | 1.0145 (0.9873–1.0393) |
| Calibration slope | 1.0759 (1.0386–1.1105) | 0.9745 (0.9454–1.0040) |
| Mean absolute error vs true risk | 0.0247 (0.0245–0.0250) | 0.0124 (0.0123–0.0125) |

## Subgroups (test)

| By | Group | People | Events | C-index | AUC 10 y | O/E | MAE vs truth |
|---|---|---|---|---|---|---|---|
| sex | female | 30,059 | 1,325 | 0.7834 | 0.786 | 0.9995 | 0.0085 |
| sex | male | 69,940 | 4,447 | 0.7713 | 0.7762 | 1.0091 | 0.0112 |
| residence | rural | 64,868 | 3,964 | 0.7796 | 0.786 | 0.9926 | 0.0102 |
| residence | urban | 35,131 | 1,808 | 0.7708 | 0.7704 | 1.0334 | 0.0108 |
| age_band | 30-49 | 44,574 | 716 | 0.7327 | 0.7315 | 0.9047 | 0.004 |
| age_band | 50-59 | 22,011 | 1,243 | 0.6811 | 0.6818 | 1.0988 | 0.0108 |
| age_band | 60-74 | 33,414 | 3,813 | 0.6725 | 0.6817 | 0.9899 | 0.0187 |
| source | simulated_cohort | 99,999 | 5,772 | 0.777 | 0.7813 | 1.0061 | 0.0104 |

## Illustrative thresholds (reporting only — no threshold is used to decide anything)

| Predicted 10-y risk ≥ | Share of people | Sensitivity | Specificity |
|---|---|---|---|
| 10% | 23.2% | 59.6% | 79.4% |
| 20% | 7.0% | 26.9% | 94.6% |

## What drives the predictions (5,000 test people; contributions to the CVD log-hazard / log-odds)

| Feature | Mean absolute contribution | Direction |
|---|---|---|
| age | 0.7334 | raises risk |
| current_smoker | 0.2035 | raises risk |
| sbp | 0.1944 | raises risk |
| hdl_mmol | 0.1681 | lowers risk |
| urban | 0.1433 | lowers risk |
| diabetes | 0.1431 | raises risk |
| total_cholesterol_mmol | 0.1202 | raises risk |
| male | 0.0976 | raises risk |
| bp_treated | 0.0489 | raises risk |
| statin | 0.0001 | lowers risk |
