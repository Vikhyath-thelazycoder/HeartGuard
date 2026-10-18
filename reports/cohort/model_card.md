# Model card — 10-year cohort model

> Simulated cohort (1,000,000 people, parameters from published Indian studies). Not for clinical use. Shown only on the Model & Data page and in the report, never on Home (OQ-15, D-052).

| Item | Value |
|---|---|
| Version | `20261018-062527-cox` |
| Model | Cox proportional hazards (cause-specific) |
| Predicts | Probability of a first heart attack or stroke within 10 years, with death from other causes competing |
| Inputs (baseline visit) | age, sbp, total_cholesterol_mmol, hdl_mmol, male, urban, current_smoker, diabetes, bp_treated, statin |
| Training data | Simulated Indian cohort, train split 700,000 people; selection on validation (100,000), calibration on calibration (100,001) |
| Test result | C-index 0.7770 (0.7714–0.7824); AUC 10 y 0.7813 (0.7748–0.7876); O/E 1.0061 (0.9863–1.0278); error vs true risk 0.0104 (0.0104–0.0105) |
| Known truth | Every simulated person's true 10-year risk is known; the model's average error against it is reported above |
| Comparator | WHO 2019 South Asia laboratory model on the same people aged 40–74 (see evaluation.md) |

## Predictions from later visits (landmark models, T-15.7)

Using the measurements of a later visit, these models predict the risk over the rest of the 10 years for people still followed at that visit. Year 10 is the end of follow-up, so there is nothing after it to predict or check.

| From | Window | Test people | Model | C-index | O/E | Error vs true risk |
|---|---|---|---|---|---|---|
| Year 1 visit | next 9 years | 88,104 | Cox proportional hazards (cause-specific) | 0.7776 (0.7720–0.7818) | 1.0005 (0.9775–1.0256) | 0.0102 (0.0101–0.0102) |
| Year 5 visit | next 5 years | 71,682 | Cox proportional hazards (cause-specific) | 0.7844 (0.7768–0.7919) | 0.9919 (0.9599–1.0191) | 0.0079 (0.0078–0.0079) |

## Intended use
Research and teaching: showing how a 10-year prediction model is built, validated against a known truth, and compared with the WHO engine on Indian-like data.

## Not intended for
Deciding anything about a real person. The cohort is simulated from published Indian figures and stated assumptions (docs/26 §5); real cohorts can differ.

## Limits
- Parameters at assumption level: diabetes prevalence, MI : stroke split of new events, risk-factor correlations, statin use, dropout, treatment effect (docs/26 §5).
- Not simulated: diastolic BP, BMI, glucose, smokeless tobacco.
- About 30 % dropout over 10 years, handled by censoring weights.
- The generator uses the INTERHEART / INTERSTROKE relative risks, so a model that recovers them is expected to do well. The WHO engine was built on other cohorts and is an independent comparator.
