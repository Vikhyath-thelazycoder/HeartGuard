# 06 · Reliability and Uncertainty

> **Authority:** input validity, plausibility, distribution compatibility, uncertainty communication and withholding rules (D-14, D-15). Components: `heartguard.reliability.*` ([03](03_SYSTEM_ARCHITECTURE.md)).

---

## 1. Why HeartGuard has no "confidence score"

A single number such as "91 % reliable" mixes different questions — *is the input valid? is it typical? are the model's probabilities trustworthy? how variable is the estimate?* — into a figure nobody can interpret or check. HeartGuard answers each question separately and says plainly when it cannot answer one.

| Concept | Question | Level | How HeartGuard handles it | UI effect |
|---|---|---|---|---|
| A. Input validity | Is the input structurally valid and within allowed values? | Per input | Pydantic contract + cross-field rules | **Blocking**: field errors, no prediction |
| B. Input plausibility | Is the value believable for its definition? | Per input | Soft rules (`configs/plausibility_rules.yaml`) | **Warning**: "please confirm"; prediction allowed |
| C. Distribution compatibility | Does the profile resemble the training data? | Per input | Support checks vs training reference profile | `supported` → none; `sparse_support` → warning; `outside_support` → **withhold** |
| D. Model probability | What does the model output? | Per input | Calibrated probability | Shown with base rate |
| E. Calibration | Do probabilities match observed rates? | Model-level | Validation/test calibration curve | "Among test respondents with estimates near X %, Y % reported CHD/MI (n = N)" |
| F. Prediction uncertainty | How variable is this estimate? | Per input | **Not available in v1** (D-15) | "Not available in this version" text |

## 2. A — Input validity (blocking)

Rules generated from `configs/feature_schema.yaml`:
- Type, allowed category, numeric range (height 100–220 cm, weight 25–250 kg, systolic BP 70–270 mmHg, diastolic 40–150 mmHg, total cholesterol 70–500 mg/dL, random glucose 40–600 mg/dL — PROVISIONAL, aligned with NFHS-5 documentation and [25 §4](25_FUTURE_RISK_ENGINE.md) at T-3.2), required fields.
- BMI is computed from height and weight as weight (kg) / height (m)² and must fall in [12, 100) (same as training cleaning, [04 §8](04_DATA_ARCHITECTURE.md)).
- Cross-field rules only where defensible from the codebook (e.g., heavy-drinking definition depends on sex — the form asks drinks per week and derives the flag with CDC's rule, or asks the flag directly; decided at T-3.2).
- Optional fields accept "Prefer not to say" → mapped to the "Not reported" level the model was trained with.
- Invalid input never reaches preprocessing or the model.

## 3. B — Plausibility (warning)

| Rule (PROVISIONAL) | Example message |
|---|---|
| BMI < 15 or > 60 | "This BMI is unusual. Please check height and weight units." |
| Weight or height at the extremes of the allowed range | "Please confirm this value." |
| BMI entered while user indicates pregnancy (only if the form asks) | "BMI during pregnancy is not comparable with the survey's definition." |

Plausibility warnings never block a prediction and never claim the person is medically abnormal.

## 4. C — Distribution compatibility

Methods (computed offline from the **train split** and stored as `artifacts/models/<v>/reference_profile.json`; contains aggregate counts only):

1. **Numeric support:** `bmi` outside the training 0.5th–99.5th percentile → `sparse_support`; outside training min–max → `outside_support`.
2. **Category support:** a category observed in < 0.1 % of training rows → `sparse_support`.
3. **Joint profile support:** number of training rows with the *same categorical answers* (all categorical features). If < 20 → `sparse_support`; if 0 → `sparse_support` with stronger wording (exact combinations can be legitimately unseen, so this alone never withholds).
4. **Population scope notice (static):** the ML model reflects NFHS-5 Indian respondents aged 15–54 and the risk engine applies to ages 40–74; the site always states this; applying it to other populations is a distribution shift that cannot be detected from the form values.

**Withholding rule:** only `outside_support` (method 1) withholds the probability. The result section explains: "This input lies outside the range of values the model was trained on, so the model's output would not be meaningful."

**Optional (P2) — Isolation Forest anomaly score** fitted on the preprocessed train split. Shown only as an additional `sparse_support` reason ("unusual combination of answers"). It is never treated as evidence of medical invalidity and never blocks a result. Its contamination parameter and the share of *test* rows it flags are reported so that users see how often it fires on ordinary respondents.

**Limits:** these checks detect unusual *feature values*, not whether the person belongs to a different population, not whether answers are truthful, and not whether the model is correct for them.

## 5. E — Calibration context (model-level)

For each assessment the app looks up the calibration bin (test-set quantile bins from the final evaluation report) that contains the probability and shows the observed rate and bin size. If the final evaluation has not been run (development build), the panel shows "Calibration not yet evaluated" and the probability is labelled "uncalibrated / unevaluated".

## 6. F — Prediction uncertainty

- v1 shows "Per-prediction uncertainty is not available in this version." plus the test-set bootstrap confidence intervals for *model-level* metrics in the Model Laboratory.
- Optional P2: bootstrap ensemble (e.g., 20 models trained on bootstrap resamples of train) → show the 5th–95th percentile range of probabilities, labelled "variation between similarly trained models (does not include label error or population shift)". Requires its own benchmark and tests before display.

## 7. Behaviour summary

```mermaid
flowchart TB
  IN[Form input] --> A{A. valid?}
  A -->|no| E1[Field errors<br/>no prediction]
  A -->|yes| B[B. plausibility findings]
  B --> C{C. support status}
  C -->|outside_support| W1[Withhold probability<br/>explain why]
  C -->|sparse_support| P1[Predict + prominent warning]
  C -->|supported| P2[Predict]
  P1 --> D[D/E. probability + calibration context]
  P2 --> D
  D --> F[F. 'uncertainty not available']
```

## 8. Tests (see [14 §6](14_TESTING_STRATEGY.md))

Structurally invalid input rejected; valid-but-unusual input predicted with warning; outside-support input withheld; missing reference profile → assessment disabled with clear message; detector failure (P2) → assessment proceeds without anomaly reason and logs the error; unsupported category rejected; no UI string contains a "confidence %" or "reliable %" pattern (safety test).
