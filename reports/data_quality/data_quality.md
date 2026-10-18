# Data-quality report — nfhs5-v1

Feature schema v1 (approved) · generated 2026-10-17 18:09 UTC

**Usable labelled records: 821,915** — D-045: no fixed record-count target; every usable labelled record is used. Only rows whose heart-disease answer is missing or 'don't know' (or whose interview was incomplete) are excluded.

## Counts

| Stage | Women | Men | Total |
|---|---:|---:|---:|
| records extracted | 724,115 | 101,839 | 825,954 |
| excluded: target_dont_know | 3,559 | 480 | 4,039 |
| usable labelled records | 720,556 | 101,359 | 821,915 |

## Target: currently has heart disease

| Group | Yes | No | Yes % | Yes % (survey-weighted) |
|---|---:|---:|---:|---:|
| all | 6,120 | 815,795 | 0.745 | 0.76 |
| women | 5,331 | 715,225 | 0.74 | 0.719 |
| men | 789 | 100,570 | 0.778 | 1.051 |

## Values set to missing during cleaning

| Field | File | Reason | Count |
|---|---|---|---:|
| bmi | men | flagged | 144 |
| bmi | women | flagged | 796 |
| diastolic_bp_1 | men | bp_inconsistent | 62 |
| diastolic_bp_1 | men | bp_pair_incomplete | 14 |
| diastolic_bp_1 | men | implausible | 157 |
| diastolic_bp_1 | women | bp_inconsistent | 645 |
| diastolic_bp_1 | women | bp_pair_incomplete | 239 |
| diastolic_bp_1 | women | implausible | 1,139 |
| diastolic_bp_2 | men | bp_inconsistent | 27 |
| diastolic_bp_2 | men | bp_pair_incomplete | 13 |
| diastolic_bp_2 | men | implausible | 78 |
| diastolic_bp_2 | women | bp_inconsistent | 284 |
| diastolic_bp_2 | women | bp_pair_incomplete | 190 |
| diastolic_bp_2 | women | implausible | 680 |
| diastolic_bp_3 | men | bp_inconsistent | 24 |
| diastolic_bp_3 | men | bp_pair_incomplete | 14 |
| diastolic_bp_3 | men | implausible | 117 |
| diastolic_bp_3 | women | bp_inconsistent | 239 |
| diastolic_bp_3 | women | bp_pair_incomplete | 208 |
| diastolic_bp_3 | women | implausible | 894 |
| has_cancer | men | dont_know | 490 |
| has_cancer | women | dont_know | 3,556 |
| has_chronic_respiratory | men | dont_know | 453 |
| has_chronic_respiratory | women | dont_know | 2,754 |
| has_diabetes | men | dont_know | 1,116 |
| has_diabetes | women | dont_know | 8,227 |
| has_hypertension | men | dont_know | 820 |
| has_hypertension | women | dont_know | 5,645 |
| has_kidney_disease | men | dont_know | 479 |
| has_kidney_disease | women | dont_know | 3,988 |
| has_thyroid_disorder | men | dont_know | 463 |
| has_thyroid_disorder | women | dont_know | 4,920 |
| height_cm | men | implausible | 34 |
| height_cm | men | not_present | 4,576 |
| height_cm | men | other | 195 |
| height_cm | men | refused | 966 |
| height_cm | women | implausible | 80 |
| height_cm | women | not_present | 16,312 |
| height_cm | women | other | 702 |
| height_cm | women | refused | 6,499 |
| random_glucose | men | implausible | 7 |
| random_glucose | men | not_tested | 136 |
| random_glucose | men | other | 29 |
| random_glucose | men | refused | 1,325 |
| random_glucose | men | top_coded | 25 |
| random_glucose | women | implausible | 112 |
| random_glucose | women | not_tested | 1,120 |
| random_glucose | women | other | 233 |
| random_glucose | women | refused | 10,391 |
| random_glucose | women | top_coded | 112 |
| systolic_bp_1 | men | bp_inconsistent | 62 |
| systolic_bp_1 | men | bp_pair_incomplete | 150 |
| systolic_bp_1 | men | implausible | 21 |
| systolic_bp_1 | men | other | 3 |
| systolic_bp_1 | men | refused | 20 |
| systolic_bp_1 | men | technical_problem | 10 |
| systolic_bp_1 | women | bp_inconsistent | 645 |
| systolic_bp_1 | women | bp_pair_incomplete | 1,094 |
| systolic_bp_1 | women | implausible | 285 |
| systolic_bp_1 | women | other | 33 |
| systolic_bp_1 | women | refused | 137 |
| systolic_bp_1 | women | technical_problem | 42 |
| systolic_bp_2 | men | bp_inconsistent | 27 |
| systolic_bp_2 | men | bp_pair_incomplete | 76 |
| systolic_bp_2 | men | implausible | 15 |
| systolic_bp_2 | men | other | 1 |
| systolic_bp_2 | men | refused | 2 |
| systolic_bp_2 | men | technical_problem | 4 |
| systolic_bp_2 | women | bp_inconsistent | 284 |
| systolic_bp_2 | women | bp_pair_incomplete | 664 |
| systolic_bp_2 | women | implausible | 206 |
| systolic_bp_2 | women | other | 8 |
| systolic_bp_2 | women | refused | 22 |
| systolic_bp_2 | women | technical_problem | 16 |
| systolic_bp_3 | men | bp_inconsistent | 24 |
| systolic_bp_3 | men | bp_pair_incomplete | 109 |
| systolic_bp_3 | men | implausible | 22 |
| systolic_bp_3 | men | refused | 1 |
| systolic_bp_3 | men | technical_problem | 1 |
| systolic_bp_3 | women | bp_inconsistent | 239 |
| systolic_bp_3 | women | bp_pair_incomplete | 854 |
| systolic_bp_3 | women | implausible | 248 |
| systolic_bp_3 | women | other | 2 |
| systolic_bp_3 | women | refused | 19 |
| systolic_bp_3 | women | technical_problem | 19 |
| weight_kg | men | implausible | 17 |
| weight_kg | men | not_present | 4,576 |
| weight_kg | men | other | 178 |
| weight_kg | men | refused | 960 |
| weight_kg | men | unlinked | 0 |
| weight_kg | women | implausible | 37 |
| weight_kg | women | not_present | 16,312 |
| weight_kg | women | other | 659 |
| weight_kg | women | refused | 6,457 |

## Links

- nfhs5_household_pr → nfhs5_men_mr: linked, 101,839 of 101,839 rows matched

## Model features (all respondents)

| Feature | Missing % | Mean | Median | 1st–99th pct | Share yes |
|---|---:|---:|---:|---|---:|
| sex {'female': 720556, 'male': 101359} | 0.0 |  |  |  |  |
| age_years | 0.0 | 30.617 | 30.0 | 15.0–50.0 |  |
| systolic_bp_mean | 3.78 | 117.089 | 116.0 | 90.0–161.0 |  |
| diastolic_bp_mean | 3.78 | 77.806 | 77.5 | 58.0–104.5 |  |
| random_glucose | 4.94 | 111.625 | 107.0 | 76.0–216.0 |  |
| bmi | 3.72 | 22.307 | 21.73 | 15.01–35.35 |  |
| smokes_tobacco | 0.0 |  |  |  | 0.0294 |
| uses_smokeless_tobacco | 0.0 |  |  |  | 0.0789 |
| drinks_alcohol | 0.0 |  |  |  | 0.0482 |
| has_diabetes | 0.88 |  |  |  | 0.0175 |
| has_hypertension | 0.54 |  |  |  | 0.044 |

## Leakage audit

| Check | Kind | Status | Detail |
|---|---|---|---|
| L1 Target and post-outcome items are not features | automated | **pass** | no feature maps to the heart-disease item, its treatment follow-up or any excluded item |
| L2 Identifier, design and analysis-only columns are not features | automated | **pass** | no key, survey-design, state, residence, education or wealth column is a feature |
| L3 No single feature reaches ROC-AUC >= 0.9 | automated | **pass** | highest single-feature AUC: 0.6446 |
| L4 No feature is asked only after a heart diagnosis | manual | **pending** | Review at Gate B: the condition list (s728a-g / sm627a-g) is asked of every respondent, BP and glucose are measured for every eligible respondent; the only heart follow-up (s728eb / sm627eb, treatment) is excluded. |
| L5 Preprocessing is fitted on the training split only | automated | **pending** | Enforced by P4 tests: every learned transformer lives inside the sklearn Pipeline. |
| L6 The test split is used once | automated | **pending** | Enforced by P5/P6 tests and the final-evaluation audit log. |
| L7 Reverse-causation register | manual | **pending** | Review the notes per feature at Gate B; they are carried into the model card. |

Single-feature ROC-AUC: sex 0.5028, age_years 0.6446, systolic_bp_mean 0.5422, diastolic_bp_mean 0.553, random_glucose 0.5418, bmi 0.5698, smokes_tobacco 0.5131, uses_smokeless_tobacco 0.5216, drinks_alcohol 0.5086, has_diabetes 0.5607, has_hypertension 0.6256

### Reverse-causation notes (L7)

- **systolic_bp_mean**: Measured after any diagnosis: heart and BP medicines can lower it in cases (medication items are excluded but their effect remains).
- **diastolic_bp_mean**: As systolic: treatment after diagnosis can lower measured values.
- **random_glucose**: Non-fasting and measured after any diagnosis: treatment and diet changes can lower it in cases.
- **bmi**: Weight can change after diagnosis (illness or advice to lose weight).
- **smokes_tobacco**: People told they have heart disease are usually advised to stop smoking, so current smoking can be lower among cases than before diagnosis; the association is understated and must not be read as 'smoking protects'.
- **uses_smokeless_tobacco**: Same as smoking: advice to quit after diagnosis can weaken the association.
- **drinks_alcohol**: People with heart disease may stop drinking after diagnosis; the association can be reversed or weakened.
- **has_diabetes**: A known cause of heart disease; diagnosis is also more likely with more contact with health services (detection bias).
- **has_hypertension**: A known cause of heart disease, but also more likely to be diagnosed in people already seeing a doctor for their heart (detection bias).

## Limitations

- The target is self-reported current heart disease (how common it is now), not a 10-year incidence; the model describes association, not personal future risk.
- Ages covered: women 15-49, men 15-54. Results do not describe older adults.
- Behaviour and measurements are recorded after any diagnosis (reverse causation; see the leakage audit's L7 notes).
- Glucose is a random (non-fasting) finger-prick value; 499 means 499 mg/dL or more.
- Men were interviewed in a subsample of households (about 1 in 7 respondents is a man).
