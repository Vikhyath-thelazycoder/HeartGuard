# 07 · Explainability and What-If Analysis

> **Authority:** SHAP design (D-16), explanation wording, What-If scenario engine (D-17). Components: `heartguard.explainability.shap_analysis`, `heartguard.simulation.what_if`, `heartguard.services.scenario_service`.

---

## Part 1 — Explainability

### 1.1 What SHAP tells you (plain language)

SHAP splits the model's score for one person into contributions from each input, relative to the model's average score over a reference ("background") sample. A positive contribution means "this answer moved the model's score up compared with the average respondent"; negative means down. It describes **how the model behaves**, not how the body works. A large contribution does not mean the feature causes heart disease.

### 1.2 Explainer choice

| Model | Explainer | Background | Output scale |
|---|---|---|---|
| Logistic Regression | `shap.LinearExplainer` | 1,000-row stratified sample of train (stored in artifact) | Log-odds of the uncalibrated model |
| Random Forest / XGBoost | `shap.TreeExplainer` (`feature_perturbation="interventional"` with the same background, or tree-path dependent if benchmark requires — record choice) | Same | Log-odds (XGBoost margin) / probability for RF (record which) |

- **Calibration note:** SHAP explains the *uncalibrated* model score. Sigmoid and isotonic calibration are monotone, so the direction of contributions is preserved, but magnitudes are not in probability units. The UI says: "Contributions are shown on the model's internal score scale, not as percentage points of probability." (D-16)
- **One-hot aggregation:** contributions of one-hot columns belonging to the same original feature are summed so users see one row per question (e.g., "Smoking status: every day").
- **Additivity check:** for each local explanation, base value + Σ contributions must equal the model's raw score within 1e-4 (test).

### 1.3 Global explanations (Model Laboratory)

- Mean |SHAP| per original feature on a fixed **5,000-row stratified validation sample** (not test), precomputed offline into `artifacts/models/<v>/shap_global.json`.
- Optional beeswarm-style distribution chart (Chart.js, Model & Data page) from the same file.
- Model comparison: global importance for LR (standardised coefficients + SHAP) vs the selected tree model, shown side by side with the caveat that importance rankings differ between models and are not causal rankings.

### 1.4 Local explanations (Outcome Assessment)

- Computed on demand for the single validated input (benchmark latency in T-7.4).
- Display: top 5 contributions by absolute value + "all other answers combined"; direction shown with ▲/▼ symbols **and** text ("raised the score", "lowered the score") — never colour alone.
- Plain-language template: "Compared with the average survey respondent in the reference sample, your answer **{feature} = {value}** {raised|lowered} the model's score."
- Always shown with: model version, scale note, and the sentence "These are associations the model learned from survey data. They do not show that any answer causes or prevents heart disease."

### 1.5 Explanation safety rules

| Allowed | Not allowed |
|---|---|
| "The model's output was influenced by these answers." | "This factor caused your heart disease." |
| "raised / lowered the model's score" | "increases / decreases your risk" |
| "associated in the survey data" | "if you change this, your risk will drop" |

Banned phrases are enforced by a safety test over all user-visible strings ([15](15_MEDICAL_SAFETY_AND_GUIDANCE.md), [14](14_TESTING_STRATEGY.md)).

### 1.6 Failure behaviour

SHAP errors raise `ExplanationError`; the prediction is still displayed with "Explanation unavailable for this result" and the error is logged without inputs.

---

## Part 2 — What-If Simulator

### 2.1 Purpose

Let users see how the **model's output** changes when a supported answer is changed, using exactly the same pipeline and model version. It is a lens on model behaviour, not a forecast of what would happen to a person.

### 2.2 Modes (D-17)

| Mode | Features (PROVISIONAL, final list at Gate B) | Allowed changes | Label |
|---|---|---|---|
| **Intervention scenarios** | `smoking_status`, `ecig_current` (if included), `physical_activity_any`, weight → `bmi`, `heavy_drinking` | Only directions that are achievable: smoking *every day/some days → former* (never → "never", which is not achievable for a current/former smoker); inactive → active; heavy → not heavy; weight change bounded so BMI stays in valid range and change ≤ 25 % of current weight | "Hypothetical change to a modifiable answer" |
| **Sensitivity analysis** | All other features (age group, sex, diabetes, other conditions, education/income if used) | Any valid category | "How the model responds — these are not changes a person can make" (shown in a visually separate panel with its own disclaimer) |

### 2.3 Scenario structure

`ScenarioResult` fields ([03 §5.1](03_SYSTEM_ARCHITECTURE.md)): `scenario_id`, `model_version`, `mode`, `changed_features` (names + old/new values), validation result, `base_probability`, `modified_probability`, `delta_pp`, `relative_change` (only when base ≥ 0.01; shown under "technical details"), `created_at` (session only, not persisted), `notes` (disclaimers). No original-input reference is stored beyond the session (D-09).

### 2.4 Scenario validation

1. Feature is in the mode's allowed list.
2. New value is permitted (and direction allowed in intervention mode).
3. Modified input passes the full input-validation contract.
4. Reliability checks are run on the modified input; an `outside_support` modified input is not compared.
5. Base input object is deep-copied; a test asserts the base is unchanged after the scenario.
6. Both outputs are computed by `AssessmentService` with the same `LoadedModel`; `model_version` and pipeline hash must match or the scenario fails with `ScenarioValidationError`.

### 2.5 Interpreting differences

| Base | Modified | Absolute difference | Shown as | Relative change (technical) |
|---|---|---|---|---|
| 0.08 | 0.12 | 0.04 | "+4.0 percentage points (8.0 % → 12.0 %)" | +50 % |
| 0.12 | 0.08 | −0.04 | "−4.0 percentage points (12.0 % → 8.0 %)" | −33 % |

Never write "4 % increase" for a 4-percentage-point change. Values are shown to one decimal place. Differences smaller than 0.5 percentage points are described as "little or no change in the model's output".

### 2.6 Mandatory disclaimers (every What-If view)

1. This is a hypothetical model output.
2. The model is not a causal simulator.
3. The result does not show what would happen if you actually made this change.
4. The survey data contain confounding and reverse causation (for example, people often change habits *after* a heart diagnosis).
5. This is not a treatment or lifestyle recommendation. Talk to a health professional about your own health.

### 2.7 Tests

Original input unchanged; disallowed feature/direction rejected; supported scenario processed; same model version enforced; preprocessing identical (same pipeline object id/hash); Δ maths and percentage-point formatting; relative change hidden when base < 0.01; disclaimers present in the API response and rendered section (frontend test); banned causal phrases absent.
