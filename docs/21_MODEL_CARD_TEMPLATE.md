# 21 · Model Card Template

> Filled automatically by `heartguard report model-card --model-version <v>` from the manifest and reports, then reviewed by a human. Sections marked ✍ require written review. **Never fill a field by hand with a number that is not in a report file.**

---

# Model card — HeartGuard `{model_version}`

## 1. Model purpose ✍
HeartGuard's NFHS-5 ML model: estimates how likely an Indian respondent with these measured values reports having heart disease (existing condition). The user-facing future risk comes from the separate WHO engine ([25](25_FUTURE_RISK_ENGINE.md)), documented there. Not a diagnostic tool.

## 2. Target
- Definition: NFHS-5 self-reported heart disease item `{target_variable}` (yes = 1, no = 0; other answers excluded).
- Type: binary, self-reported, lifetime, cross-sectional.

## 3. Intended users
Students, faculty evaluators, developers, researchers, and users exploring a labelled educational prototype.

## 4. Dataset
- Sources: NFHS-5 women (`{n_raw_women}` raw) + men (`{n_raw_men}` raw); dataset version `{dataset_version}`.
- Retained labelled rows: `{n_retained}`; exclusions by reason: `{exclusions_table}`.
- Split `{split_id}`: train `{n_train}`, validation `{n_val}`, calibration `{n_cal}`, test `{n_test}`; prevalence per split `{prevalence_table}`.
- Features: `{feature_list}` (schema `{feature_schema_version}`).

## 5. Training methodology
Algorithm `{algorithm}`; hyperparameters `{hyperparameters}`; tuning `{tuning_summary}`; selection criterion: validation log loss; candidates compared: `{candidate_table}`.

## 6. Metrics (test set, evaluated once on `{final_eval_date}`)
Table of log loss, Brier, ROC-AUC, PR-AUC, sensitivity/specificity/precision at T_youden and T_sens80, accuracy vs majority baseline — each with 95 % bootstrap CI. Weighted metrics (secondary). Held-out-states check.

## 7. Calibration
Method `{calibration_method}` (fitted on calibration split); validation ECE before/after `{ece_before}` / `{ece_after}`; test calibration curve and bin table.

## 8. Limitations ✍
Self-report and recall error; undiagnosed disease labelled negative; cross-sectional associations and reverse causation (list features with reverse-causation notes); Indian respondents aged 15–54 only (no older adults); unweighted training; no cholesterol (not collected); no external validation `{or: external validation results}`.

## 9. Population considerations ✍
Subgroup metrics table (sex, age group, residence, wealth quintile, region) with suppressed groups listed; discussion of observed differences without causal claims.

## 10. Known risks ✍
Misinterpretation as personal risk; use for ages outside 15–54; over-reliance on low outputs; What-If misread as intervention effect.

## 11. Prohibited interpretations
Not a diagnosis; not future risk; SHAP ≠ causes; What-If ≠ intervention effect; thresholds are experimental, not clinical; calibration does not imply clinical validity.

## 12. Provenance
Git commit `{git_commit}`; artifact hashes `{artifact_hashes}`; library versions `{library_versions}`.
