# 15 · Medical Safety and Health Guidance

> **Authority:** intended use, prohibited uses, safe wording, guidance policy, source requirements and emergency messaging. These requirements are **mandatory** (FR-SF-*). Tests: [14 §9](14_TESTING_STRATEGY.md).

---

## 1. Intended use

An **educational, experimental academic prototype**. It estimates a person's **10-year risk of heart attack or stroke** and **heart age** using the published WHO 2019 cardiovascular risk model recalibrated for South Asia ([25](25_FUTURE_RISK_ENGINE.md)), and shows what HeartGuard's own ML models learned from India's NFHS-5 survey. It is an estimate for people with similar values, not a diagnosis or a certainty.

## 2. Prohibited uses and claims

The application must not:
- Diagnose, screen for, or rule out any disease.
- Prescribe medication, recommend dosages, or tell anyone to start, stop or change medication.
- Generate individualised treatment or lifestyle plans.
- Claim clinical validation, certification, regulatory approval or doctor endorsement.
- Present a low output as evidence that a person is healthy or that symptoms can be ignored.
- Act as a gatekeeper for seeking emergency care.
- Present What-If results as proven effects of real-world changes.
- Present SHAP contributions as causes.

## 3. Safe wording

| Use | Never use |
|---|---|
| "Estimated 10-year risk of heart attack or stroke", "heart age" | "You will get a heart attack", "you are safe", "you will live N years longer" |
| "Respondents with similar answers reported CHD or heart attack about X % of the time (according to the model)" | "You have / don't have heart disease" |
| "The model's output was influenced by…" | "…caused…", "because of your…" |
| "Hypothetical model output" | "If you quit smoking your risk will fall by…" |
| "Educational prototype — not a medical device" | "Clinically validated", "doctor-approved", "100 % safe", "guaranteed healthy", "definitely diseased", "clinically certain" |

**Banned-phrase list** (case-insensitive, enforced by `tests/safety/test_banned_phrases.py` over all UI strings, guidance YAML and templates): `100% safe`, `guaranteed`, `definitely`, `clinically certain`, `clinically validated`, `doctor-approved`, `diagnos(e|is) you`, `you have heart disease`, `you do not have heart disease`, `you will (get|have) a heart attack`, `years longer`, `live longer by`, `causes your`, `caused your`, `stop taking`, `start taking`, `dosage`, regex `\b\d+\s?mg\b`, `prescri`, `confidence score`, `% reliable`. The list lives in `configs/safety.yaml` and is reviewed at Gate I. (Exact patterns may be refined to avoid false positives such as "prescription" in a reference title; any exemption is listed explicitly.)

## 4. Output presentation rules

1. Every probability is accompanied by: the target sentence, the base rate, the calibration context, the reliability checklist and the caveat panel.
2. No binary positive/negative label (D-13); no red/green colouring of the probability.
3. Low and high outputs receive the **same** safety messaging; no "you're fine" copy for low outputs.
4. When validation fails or a result is withheld, no number is shown.

## 5. Emergency-symptom handling

- A **static safety panel** appears at the top of the Outcome Assessment and Health Guidance pages and in the footer link, independent of any model output:
  > "If you have chest pain or discomfort, shortness of breath, pain spreading to the arm, jaw, neck or back, sudden sweating, nausea or light-headedness, **call 112 now** or go to the nearest hospital emergency department. Do not use this app to decide whether to seek help."
- Symptom list taken from the WHO cardiovascular diseases fact sheet (31 July 2025), recorded as `who_cvd_factsheet`; the exact copy lives in `configs/safety.yaml` and a test keeps the static page text identical to it.
- Emergency number **112** (India, OQ-07 resolved) is configured in `configs/app_config.yaml` → `locale.emergency_number`.
- The app does **not** ask about current symptoms and does not triage.

## 6. General guidance policy (D-18, amended by D-26)

- Content is curated, static, general education on cardiovascular health topics, written for an Indian audience (metric units, Indian sources first).
- **Result-aware element (D-26):** only the *strength* of the check-up suggestion changes. Above the documented band (e.g., above the training base rate — exact band fixed at Gate E): "Consider booking a check-up with a doctor to discuss your heart health." At or below it: "Regular check-ups are a good idea for everyone. A lower estimate does not mean you are healthy." Everything else is identical for every user.
- **Owner request declined (recorded 2026-10-11):** the owner asked for medication suggestions and for predicting whether a user will have a heart attack in future. Both remain prohibited (§2; master spec §17; dataset supports only existing self-reported disease). The site instead says: "Only a doctor can decide whether you need any medicine."
- Each topic summary is written from, and links to, a reputable source. No generated advice; no LLM.
- Topics (PROVISIONAL): heart-attack warning signs; coronary heart disease basics; physical activity; tobacco and e-cigarette cessation resources; healthy weight; alcohol; knowing your blood pressure, cholesterol and blood sugar numbers (suggest talking to a professional about checks — no thresholds for treatment).

### 6.1 Reference record (required fields)

`ref_id`, `organisation`, `title`, `url`, `publication_or_review_date` (or "not stated"), `last_checked` (ISO date), `topic`, `intended_use`, `limitations`.

### 6.2 Source requirements

- Preferred (India): Ministry of Health & Family Welfare / National Health Mission (e.g., NP-NCD programme pages), Indian Council of Medical Research (ICMR), National Health Portal, AIIMS patient-education pages; plus WHO. Acceptable supplements: CDC, NHLBI/NIH, NHS, American Heart Association. Specific pages are **NOT YET VERIFIED**.
- **Verified at T-8.2 (2026-10-12):** WHO fact sheets on cardiovascular diseases, hypertension, physical activity, healthy diet, tobacco and alcohol, and the National Tobacco Control Programme (MoHFW) quit line page — recorded in `configs/guidance_references.yaml`. ICMR-NIN Dietary Guidelines for Indians 2024 added from the PDF supplied by the owner (2026-10-12; salt, oil, sugar, physical activity). MoHFW NP-NCD pages could not be opened and are not cited until a team member opens them. No reference may be added without opening the page and recording the check date.
- References older than 12 months since last check trigger a test warning; broken links are checked manually before the final demo.

## 7. What-If limitations

Every What-If view shows the five disclaimers in [07 §2.6](07_EXPLAINABILITY_AND_WHAT_IF.md). Intervention mode only allows achievable directions; sensitivity mode is labelled as not achievable.

## 8. Dataset limitations shown to users

Risk engine: built mostly on non-Indian cohorts, recalibrated to South Asia, not validated in an Indian cohort in the sources read, ages 40–74, ignores factors such as family history and smokeless tobacco. ML: NFHS-5 self-reported heart disease, ages 15–54, cross-sectional, no cholesterol; not validated in other populations; survey weights not used for training. Source: [02 §10](02_DATASET_RESEARCH.md).

## 9. Review process

Gate I requires: banned-phrase tests passing; manual read-through of every section of both pages by two team members against §2–§5; supervisor sign-off recorded in the plan evidence.
