# 05 · Machine-Learning Methodology

> **Authority:** problem formulation, splits, preprocessing, models, tuning, metrics, calibration, thresholds and final evaluation. Dataset facts: [02](02_DATASET_RESEARCH.md). Feature rules: [04](04_DATA_ARCHITECTURE.md). Decisions: [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).
> **No results exist yet.** Every number in this document is a design parameter, not an outcome.

---

## 1. Problem formulation

| Item | Definition |
|---|---|
| Prediction target | `reported_heart_disease` = 1 if the NFHS-5 respondent reports heart disease, 0 if not (D-28; exact item at T-2.2). **This ML model classifies an existing condition; future risk comes from the WHO engine ([25](25_FUTURE_RISK_ENGINE.md)).** |
| Task type | Binary classification of an **existing, self-reported** condition (Task A) |
| Unit of analysis | One NFHS-5 individual interview (woman 15–49 or man 15–54) |
| Intended "prediction time" | Time of interview — the model describes association at one point in time; there is no forecast horizon |
| Features | Final list in `configs/feature_schema.yaml` (candidates in [04 §5](04_DATA_ARCHITECTURE.md)) |
| Label availability | Rows with a valid yes/no heart-disease answer |
| Training population | NFHS-5 women + men in the train split (stratified by sex × target; cluster-aware option: group by PSU) |
| Evaluation population | Held-out test split (same population); held-out-states check |
| Intended use | Education and methodology demonstration: explore how a model trained on survey data associates profiles with a reported CHD/MI history; demonstrate data quality, calibration, reliability and explanation practices |
| Excluded uses | Diagnosis, screening, triage, treatment decisions, insurance/employment decisions, estimating an individual's future risk, use as evidence that someone is healthy |

## 2. Why accuracy is not enough (plain language)

If roughly 1 in 12 respondents report CHD/MI (actual prevalence UNKNOWN until profiling), a model that always answers "no" is about 92 % accurate and completely useless. HeartGuard therefore judges models on probability quality (log loss, Brier score, calibration), ranking ability (ROC-AUC, PR-AUC) and trade-offs at explicit thresholds.

## 3. Data splitting (D-05)

```mermaid
flowchart TB
  PF[Processed model frame<br/>labelled rows only] --> S{Stratified split<br/>by respondent_file × target<br/>seed = config.split_seed}
  S --> TR[Train 70%]
  S --> VA[Validation 10%]
  S --> CA[Calibration 10%]
  S --> TE[Test 10%<br/>locked]
  TR -->|CV tuning, fit pipeline| M[Candidate models]
  VA -->|compare, early stopping,<br/>calibration choice, threshold| SEL[Selected model]
  CA -->|fit calibrator only| CAL[Calibrated model]
  TE -->|once, after freeze| FE[Final evaluation]
```

- Split assignments are computed once and saved to `data/processed/split_assignments.parquet` (record key → split). Every experiment reads the same file — models are never compared on different partitions.
- **Group-aware splitting:** not possible across years (no person ID). Within a year each record is one person.
- **Held-out-states check (P1, T-6.5):** before the main split, a seeded, region-balanced ~20 % of states/UTs is set aside; the selected configuration is refitted on the remaining states and evaluated on the held-out states to show geographic generalization. Reported separately as "geographic generalization", not as external validation.
- **Optional sensitivity (P2):** leave-states-out evaluation by grouping on `_STATE`.
- **Guard:** if any split has < 1,000 positives, switch to 5-fold stratified CV on train+validation for selection (D-05 change condition).

## 4. Preprocessing

All learned steps are inside one scikit-learn `Pipeline` (`features.preprocessing.build_preprocessor`) fitted on **train only** and serialized with the model.

| Feature type | Logistic Regression | Random Forest / XGBoost |
|---|---|---|
| Categorical / binary | One-hot with explicit "Not reported" level; `handle_unknown="error"` (unknown levels are blocked earlier by input validation) | Same one-hot (keeps one contract and SHAP feature names consistent) |
| Ordinal (age group, education, income) | One-hot (no linearity assumption) | Ordinal codes acceptable; PROVISIONAL — use one-hot unless benchmark shows memory issues |
| `bmi` | Median imputation + missing indicator + standard scaling | Median imputation + missing indicator (no scaling) |

- **Feature selection:** none beyond the documented schema (avoids selection leakage). Optional L1 LR analysis is reported for insight only.
- **Feature order:** the fitted preprocessor's `get_feature_names_out()` is stored in the manifest; inference verifies it.

## 5. Candidate models (D-10)

| Model | Role | Starting configuration (to be tuned) |
|---|---|---|
| Logistic Regression | Interpretable baseline | `penalty="l2"`, `solver="lbfgs"` or `"saga"`, `C` tuned on log-scale grid {0.01 … 10}, `max_iter` ≥ 1000 |
| Random Forest | Non-linear baseline | `n_estimators` 300, `min_samples_leaf` ≥ 50, `max_features="sqrt"`, `max_samples` 0.3 (memory/time), `n_jobs=-1` |
| XGBoost | Advanced candidate | `tree_method="hist"`, `objective="binary:logistic"`, `eval_metric="logloss"`, early stopping on validation |

A "majority-class" and a "prevalence" dummy model are always reported as reference points.

## 6. Class imbalance

1. Measure prevalence per year and split (unweighted and weighted). Do not assume imbalance.
2. Default: **no resampling and no class weights**, because both distort predicted probabilities and the app's primary output is a probability.
3. Experiment (recorded, not default): `class_weight="balanced"` / `scale_pos_weight`, followed by recalibration on the calibration split. Accepted only if it improves validation log loss after recalibration.
4. Any resampling would happen inside training folds only. Validation, calibration and test sets are never resampled.

## 7. Metrics

| Metric | Why | Role |
|---|---|---|
| Log loss | Proper scoring rule for probabilities | **Primary selection criterion** (D-11) |
| Brier score (+ Brier skill vs prevalence model) | Probability accuracy, interpretable | Primary report |
| Calibration curve (quantile bins, n = 10), calibration intercept & slope, ECE | Agreement of probabilities with observed rates | Primary report |
| ROC-AUC | Ranking ability, prevalence-independent | Secondary |
| PR-AUC (average precision) | Ranking for the rarer positive class | Secondary |
| Sensitivity, specificity, precision, F1, confusion matrix at reported thresholds | Trade-offs | Secondary |
| Accuracy | Requested by brief; shown next to the majority-class baseline | Informational only |

Weighted versions (survey weights, D-06) of Brier, ROC-AUC and calibration are reported as secondary.

**Expected calibration error (ECE)** here = Σ over bins (n_bin / N) × |mean predicted − observed rate|, with quantile bins; reported with its bin definition.

## 8. Hyperparameter tuning (XGBoost, RF, LR)

- **Search:** `RandomizedSearchCV`, 3-fold stratified CV on a stratified **subsample of train** (default 200,000 rows; benchmark first), `scoring="neg_log_loss"`, `n_iter` = 30 for XGBoost, 10 for RF, LR uses a 7-point `C` grid. Refit the best configuration on the full train split.
- **XGBoost search space:** `n_estimators` up to 2000 with early stopping (validation, 50 rounds); `max_depth` {3–8}; `learning_rate` log-uniform [0.01, 0.3]; `subsample` [0.6, 1.0]; `colsample_bytree` [0.5, 1.0]; `min_child_weight` {1, 5, 10, 50}; `reg_alpha` log-uniform [1e-3, 10]; `reg_lambda` log-uniform [1e-2, 10].
- Search spaces, budgets, seeds and durations are written to `reports/experiments/<run_id>/search.json`.
- **Budget rule:** if a single XGBoost fit on full train exceeds 10 minutes on the reference laptop (benchmark), reduce the subsample or `n_iter` and record the change.

## 9. Model selection

1. Compute validation metrics for all fitted candidates (same split file, same preprocessor contract).
2. Select by lowest validation log loss; tie-break (< 1 % relative difference) in favour of the simpler model (LR > RF > XGBoost) for interpretability.
3. Freeze: write the selected configuration to `configs/model_config.yaml` → `selected_model` with justification.

## 10. Calibration (D-12)

1. Plot validation reliability curves for the selected (uncalibrated) model.
2. Fit candidate calibrators on the **calibration split**: none, sigmoid (Platt), isotonic — using `CalibratedClassifierCV(estimator=FrozenEstimator(model))` or equivalent prefit calibration (exact API to match the installed scikit-learn version, verified in T-6.1).
3. Choose by **validation** log loss and ECE (calibrator not fitted on validation).
4. Report calibration before and after on validation, and final calibration on test.
5. State in the model card that calibration improves probability agreement *in this survey population* only; it does not make the model clinically valid.

## 11. Threshold selection (D-13)

- Thresholds are chosen on **validation** probabilities of the calibrated model:
  - **T_youden:** maximises sensitivity + specificity − 1.
  - **T_sens80:** lowest threshold achieving ≥ 80 % sensitivity (illustrates a screening-style trade-off).
- Both are reported with sensitivity, specificity, precision and confusion matrices. The 0.5 threshold is reported for comparison only.
- Thresholds are **experimental**, not clinical decision thresholds, and are **not used to label users** in the app.

## 12. Final evaluation

Performed once by `heartguard evaluate final --model-version <v>` after the configuration, calibrator and thresholds are frozen.

Report (`reports/final_evaluation/<model_version>/`):
- Test-set definition, size, positives/negatives, prevalence (unweighted + weighted).
- All metrics in §7 with **95 % bootstrap confidence intervals** (1,000 resamples of the test set, stratified by target; seed recorded).
- Confusion matrices at T_youden, T_sens80, 0.5.
- Calibration curve with bin counts.
- Subgroup metrics (sex, age group, race/ethnicity, education, survey year): ROC-AUC, Brier, calibration-in-the-large; suppressed if a subgroup has < 100 positives (OQ-10).
- Held-out-states check results.
- Known limitations and distribution-shift notes; statement that no external validation was performed (unless P3 is done).

## 13. Model limitations (carried into the model card)

Self-reported target (≈ 1 % prevalence — strong imbalance); cross-sectional design with reverse causation; Indian population aged 15–54 only (older adults not covered); no cholesterol; survey weighting not used in training; missing BP/cholesterol information; potential residual confounding; the model's associations are not causal effects; not validated outside BRFSS.

## 14. Computational plan (benchmark requirements, not guarantees)

| Workload | Plan | Recorded in |
|---|---|---|
| Ingestion of both years | Chunked, column-selected | T-2.3 benchmark (time, peak RSS) |
| LR fit on full train | Expected minutes | T-5.x experiment log |
| RF fit | Limited `max_samples`, leaf size | T-5.x |
| XGBoost search | Subsampled CV | T-5.x |
| SHAP global | 5,000-row validation sample | T-7.4 |
| Single inference + SHAP | Benchmark target set after measurement (NFR-PERF-02) | T-7.x |
