# Gate B — Data validation, cleaning, harmonization and quality (P3, T-3.5)

**Decision: PASSED** — approved by the project owner on 2026-10-17 ("go according to the
instructions… what I need are the final Phase 3 reports and Phase 4, Phase 5…").

Full report: [data_quality.md](data_quality.md) (machine version `data_quality.json`, served to
the Model & Data page) · leakage audit: `leakage_audit.json`.

## What was approved

| Item | Approved |
|---|---|
| Feature schema | v1, status `approved` (`configs/feature_schema.yaml`) |
| Usable labelled records | **821,915** (720,556 women, 101,359 men) — all used (D-045) |
| Row exclusions | 4,039 `target_dont_know` only (0.49 %, below the 5 % guard); totals reconcile exactly |
| Value cleaning | DHS non-answer codes → missing with reasons; weight/height/BMI scaled; physiologically impossible values → missing (no outlier removal); BP pairs with diastolic ≥ systolic → missing |
| Harmonization | Women's and men's codes mapped to one meaning (bidis, cigarettes); men's gutkha `mv463g`; men's height/weight/BMI linked from the household member file (101,839 of 101,839 men matched) |
| Model features (11, in order) | sex, age_years, systolic_bp_mean, diastolic_bp_mean, random_glucose, bmi, smokes_tobacco, uses_smokeless_tobacco, drinks_alcohol, has_diabetes, has_hypertension |
| Not features | keys and survey design; state, residence, education, wealth (subgroup checks only, OQ-05); other conditions (sensitivity only); medication and treatment items (excluded at extraction) |

## Leakage checklist

| Check | Result |
|---|---|
| L1 target / post-outcome items | pass (automated) |
| L2 identifier / design / analysis-only columns | pass (automated) |
| L3 single-feature ROC-AUC ≥ 0.90 | pass — highest is age at 0.64 |
| L4 no feature asked only after a heart diagnosis | **signed** — the condition list and the BP/glucose measurements cover every respondent; the heart-treatment follow-up is excluded |
| L5 preprocessing fitted on train only | carried to P4 (tests) |
| L6 test split used once | carried to P5/P6 (tests + audit log) |
| L7 reverse-causation register | **signed** — notes per feature in `leakage_audit.json`, carried into the model card; the app never presents a behaviour as protective |

## Carried forward

- Split guard (docs/05 §3): about 612 positives per 10 % split (< 1,000), so model selection uses
  5-fold stratified cross-validation on train + validation (D-046).
- The website form must supply the 11 features; fields it lacks today (diastolic BP, glucose,
  alcohol, diagnosed hypertension) become optional inputs in P7, with "not reported" handled by
  the model's missing-value indicators.
