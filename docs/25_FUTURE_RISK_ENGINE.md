# 25 · Future Risk Engine (WHO 2019 CVD risk model, South Asia)

> **Authority:** the component that produces HeartGuard's main user-facing output — a genuine **10-year future risk of heart attack or stroke** — plus heart age, factor contributions and What-If values. Added 2026-10-11 after the owner required future prediction with blood pressure and cholesterol for Indian users (D-28, D-29). Data-driven ML on Indian survey data is specified in [02 §11](02_DATASET_RESEARCH.md) and [05](05_ML_METHODOLOGY.md).
> **Status (2026-10-12):** engine implemented (`heartguard.risk.who_cvd`) and reproduces all 2,100 published South Asia chart cells exactly. Open: heart-age reference profile source (OQ-12) before Gate R closes.

---

## 1. Why this component exists

A machine-learning model can only predict the future if it is trained on people who were followed over time. No public Indian dataset with follow-up of heart attacks was found ([02 §11](02_DATASET_RESEARCH.md)). The **WHO 2019 cardiovascular risk model** was built from long-term cohorts and is designed to estimate future risk, recalibrated for 21 world regions, including South Asia. HeartGuard uses it as the future-risk engine, and uses its own ML models (trained on Indian NFHS-5 data) for the data-science part of the project.

## 2. Source facts

| Fact | Value | Status |
|---|---|---|
| Paper | Kaptoge S. et al., "World Health Organization cardiovascular disease risk charts: revised models to estimate risk in 21 global regions", *Lancet Global Health* 2019;7:e1332–e1345, DOI 10.1016/S2214-109X(19)30318-3 (PMC7025029) | VERIFIED |
| Outcome | 10-year risk of fatal and non-fatal cardiovascular disease (myocardial infarction and stroke); CHD and stroke modelled separately then combined | VERIFIED |
| Laboratory model inputs | Age, sex, smoking status, **systolic blood pressure**, history of diabetes, **total cholesterol** | VERIFIED |
| Non-laboratory model inputs | Age, sex, smoking status, systolic blood pressure, **BMI** (instead of cholesterol and diabetes) | VERIFIED |
| Derivation data | Emerging Risk Factors Collaboration: 85 cohorts, 376,177 participants, 19,333 events; ages 40–80, no prior CVD | VERIFIED |
| External validation | 19 cohorts, 1,096,061 people, 25,950 events; Harrell's C 0.685–0.833 (no Indian cohort listed in the summary read) | VERIFIED (summary); India-specific validation NOT FOUND |
| Recalibration | To 21 GBD regions using GBD 2017 MI/stroke incidence and NCD-RisC risk-factor averages | VERIFIED |
| India's region | South Asia (GBD region) — appendix 1 country-to-region table (PDF p 40) | VERIFIED (T-7.0a) |
| Coefficients | Log HRs: appendix 1 Table 1.6 (PDF p 12); baseline 10-year survival: Table 2 (MI 0.954 men / 0.989 women; stroke 0.985 / 0.989). Stored in `configs/who_cvd_coefficients.yaml` | VERIFIED: extracted from the PDF text, identical to the independent CRAN package WHORiskCalculator 1.0.0, and consistent with every HR in main-paper Table 2 (tested). Table 2's BMI HRs are per 5 kg/m² despite the "per 1 kg/m²" label |
| Chart age range | Charts cover ages 40–74 (appendix 2); models derived on 40–80 | VERIFIED |
| Licence | CC BY 4.0 (article) | VERIFIED |
| Recalibration method | Per region, sex and outcome: `θ' = 1 − exp(−exp(scale1 + scale2 · ln(−ln(1 − θ))))` (appendix 1 Figure 1.3); CVD = 1 − (1 − p_MI)(1 − p_stroke) | VERIFIED |
| South Asia rescaling factors | **Not published as numbers.** Derived by fitting to the published South Asia charts (appendix 2, PDF pp 15, 37) with `tools/who_cvd/derive_south_asia_scales.py`; chart cells computed at age band start + 2.5, SBP 110/130/150/170/190, cholesterol 3.5–7.5 mmol/L, BMI 17.5–37.5 | DERIVED; reproduces **all 1,400 lab and 700 non-lab cells exactly** (D-35) |
| CRAN package WHORiskCalculator 1.0.0 | Coefficients correct, but its "simplified recalibration" ignores regional risk-factor levels and its incidence table is unsourced | NOT USED for risk numbers |

## 3. What the engine computes

| Output | Definition | Shown as |
|---|---|---|
| **10-year risk** | Model-estimated probability of a heart attack or stroke in the next 10 years for a person with these values, South Asia recalibration | "Estimated 10-year risk of heart attack or stroke: **18 %**" (one decimal internally, whole number displayed) |
| **Heart age** | The age at which a person of the same sex with **reference values** (non-smoker, no diabetes, SBP 125 mmHg, total cholesterol 4.66 mmol/L = 180 mg/dL, BMI 22.5 kg/m² — the Framingham heart-age "normal" profile, D'Agostino et al., Circulation 2008;117:743-53, as quoted in BMJ Open 2013 PMC3808785 and PMC4211033, PMC9596311; OQ-12, corrected 2026-10-18) has the same 10-year risk | "Your heart age: **63 years** (you are 50)" |
| **Risk-factor contributions** | Each factor's share of the linear predictor relative to the reference profile (exact for a proportional-hazards model) | "What is raising your risk most: high blood pressure (152 mmHg), smoking, cholesterol 6.4 mmol/L" |
| **What-If** | Re-compute risk and heart age with changed values | "If BP were 130: risk 18 % → 12 %, heart age 63 → 57" |
| **Applicability check** | Inputs within the model's derivation range (age 40–74/80, SBP/cholesterol ranges) | Outside range → no risk number, explanation shown |

**Not computed (and why):**
- *"You will / will not have a heart attack"* — a risk model gives probabilities, never certainties.
- *Life expectancy or "years of life gained"* — the model does not estimate survival or lifespan; inventing such numbers would be false. Heart age is the validated-style "real number" alternative.
- *Medication advice* — prohibited (master spec §17).

## 4. Units and inputs

| Input | Unit in form | Model unit | Rules |
|---|---|---|---|
| Age | years | years | 40–74 for risk (other ages: explain "risk model applies to ages 40–74"; the ML section still works for 18+ within NFHS ranges) |
| Sex | male / female | — | required |
| Smoking / tobacco | current smoker yes/no | binary | Indian context: smokeless tobacco is common; the WHO model uses smoking only — copy explains this |
| Systolic BP | mmHg | mmHg | 70–270 valid; < 90 or > 200 plausibility warning; a "don't know" option switches to "BP unknown — please get it measured" (no risk number without SBP) |
| Total cholesterol | mg/dL (Indian lab reports) | mmol/L (÷ 38.67) | 70–500 mg/dL valid; "don't know" → non-laboratory model using BMI |
| Diabetes | yes / no | binary | lab model only |
| Height, weight | cm, kg | BMI | for non-lab model and for the ML section |

## 5. Implementation contract

`heartguard.risk.who_cvd`:
- `compute_risk(inputs: RiskInput, region="south_asia", model="lab"|"nonlab") -> RiskResult(ten_year_risk, model_used, contributions, applicable, notes)`
- `heart_age(inputs) -> float | None` (bisection over age 40–74/80 on the reference profile)
- `what_if(base: RiskInput, changes: dict) -> RiskComparison(risk_before, risk_after, delta_pp, heart_age_before, heart_age_after)`
- Coefficients stored in `configs/who_cvd_coefficients.yaml` with source page/table references and a checksum test.

## 6. Verification (Gate R)

Status 2026-10-12: items 1–3 done (`tests/risk/test_who_cvd.py`: checksum, Table 2 cross-check, 2,100 chart cells, monotonicity, applicability, contributions, heart-age inverse consistency, What-If). Item 4 (wording) follows with the safety harness (T-8.1) and UI copy (T-9.5).


1. Transcribe coefficients and baseline survival from the paper/appendix/code (two people independently; diff must be empty).
2. Reproduce **at least 20 cells of the published South Asia chart** (lab and non-lab) — computed category must match the chart's risk band for every cell.
3. Unit tests: monotonicity (risk increases with SBP, cholesterol, age, smoking, diabetes), unit conversion, applicability limits, heart-age inverse consistency (risk(heart_age, reference) ≈ risk(user)).
4. Safety tests on all wording.

## 7. Limitations (shown on Model & Data and in the result's "about this estimate")

Built mostly from non-Indian cohorts and recalibrated to South Asia using regional averages; not validated in an Indian cohort in the sources read; ignores family history, smokeless tobacco, kidney disease and other factors; requires measured BP (and ideally cholesterol); for adults 40–74 without existing heart disease or stroke; an estimate for a group of similar people, not a certainty for one person.
