# 26 · Simulated Indian cohort — research and parameter sources

> **Authority:** the published evidence behind the simulated 10-year Indian cohort (P13–P16, D-048). Every generator parameter must trace to a row in §4 or be listed as an assumption in §5. Version 1 · 2026-10-18 · status: RESEARCH (parameters to be frozen at Gate K).

---

## 1. Why a simulated cohort

HeartGuard's ML model is trained on NFHS-5, which is cross-sectional. It can describe *current* reported heart disease, but cannot learn *future* events (D-28).

No public, individual-level Indian follow-up cohort is available today:

- LASI Wave 2 fieldwork was planned for 2024–25, with no public release announced ([IIPS LASI](https://www.iipsindia.ac.in/lasi)).
- CARRS and PURE data are not openly downloadable.

A **simulation study** is the standard way to build and test a longitudinal prediction pipeline before real follow-up data exist. Because the data-generating mechanism is known, we can measure whether a model recovers the truth (bias, calibration, discrimination). This is the key advantage over any observational dataset ([Morris, White & Crowther 2019, *Stat Med* 38:2074](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164)).

The study is planned and reported with their **ADEMP** structure: Aims, Data-generating mechanisms, Estimands, Methods, Performance measures.

**Labelling rule (D-048):** the cohort is described as a *"simulated cohort (10 lakh people, parameters from published Indian studies)"* in one neutral line wherever its results appear: the Model & Data page, the report and the model card. It is never presented as a real study and never cited as evidence about real people. It may be merged with real survey rows only with a `source` tag on every row, and results are reported by source (D-51).

## 2. Aims (ADEMP-A)

1. Generate at least 10,00,000 (10 lakh) Indian adults (size and men:women ratio from config, default 70:30; D-50) followed for 10 years, with visits at years 0, 1, 5 and 10.
   - Risk factors evolve between visits.
   - First heart attack or stroke, death from other causes and dropout are recorded with their timing.
2. Make the cohort realistic: baseline prevalences, incidence rates and relative risks should match published Indian / South Asian figures within stated tolerances (Gate K).
3. Train and evaluate models that predict a **first cardiovascular event within 10 years** from baseline (and from later visits). Compare them with the known truth and with the WHO 2019 South Asia engine.

## 3. Proposed cohort design (data-generating mechanism outline, ADEMP-D)

| Item | Proposal | Basis |
|---|---|---|
| Size | ≥ 10,00,000 people (config `cohort.size`) | Owner request; large enough for stable subgroup metrics |
| Baseline age | 30–74 (WHO charts cover 40–74; 30–39 adds the early-onset band typical of South Asians) | INTERHEART: first MI 53.0 y in South Asia vs 58.8 y elsewhere ([Joshi et al. JAMA 2007](https://jamanetwork.com/journals/jama/article-abstract/205159)) |
| Sex | men:women **70:30** by default (config `cohort.sex_ratio`; owner allows 60:40–70:30) | Owner decision D-50 (2026-10-18). Not census-like, so targets are compared per sex and pooled figures are sex-standardised |
| Residence | urban / rural, ~35 / 65 | Census-like; ICMR-INDIAB urban > rural for metabolic NCDs |
| Visits | year 0 (baseline), 1, 5, 10. The same `person_id` is kept across visits, and each visit re-measures BP, lipids, glucose, BMI and habits | Owner request; mirrors CARRS (annual event follow-up, biennial measurements) ([Emory CARRS](https://diabetes.emory.edu/research/carrs-cohort.html)) |
| Outcomes | first MI, first stroke (fatal or non-fatal), event year (continuous time), death from other causes, dropout (last seen year) | Standard cohort outcomes; competing risks and censoring |
| Event mechanism | Discrete-time hazard per year: baseline Indian incidence × relative risks from INTERHEART / cohort literature, using the *current* (time-varying) risk factors | Not the WHO equations, so the WHO engine is an **independent comparator** rather than the answer key (avoids circularity) |
| Correlation | Risk factors are drawn jointly (e.g. BMI ↔ BP ↔ glucose ↔ lipids), with age and sex trends | Real factors cluster; independent draws would be unrealistic |
| Treatment | Hypertension awareness and treatment rates; treated BP lower on later visits | National cascade studies (§4.4) |

Planned columns (one row per person per visit):

- **Identity and visit:** person_id, visit_year, age, sex, residence, region
- **Measurements:** systolic and diastolic BP, total cholesterol, HDL, fasting glucose, BMI, waist
- **Habits:** smoking, smokeless tobacco, alcohol, physical activity
- **Conditions and treatment:** diabetes, hypertension, on BP medicine, on statin, family history of premature CVD
- **Outcomes:** event_type, event_time, death_other_time, dropout_time, last_seen_year

## 4. Published parameters found (version 1)

Evidence level: **V** = read in a primary source or its abstract; **S** = secondary (press or summary), check against the primary before freezing; **G** = gap, value not yet found.

### 4.1 Baseline prevalence (adults)

| Parameter | Value | Source | Level |
|---|---|---|---|
| Diabetes | 11.4 % (20+ y); prediabetes 15.3 % | ICMR-INDIAB, Anjana et al., *Lancet Diabetes Endocrinol* 2023; 113,043 adults, 31 states/UTs ([summary](https://www.downtoearth.org.in/news/health/india-s-diabetes-epidemic-just-got-more-grim-lancet-report-reveals-why-89946), [ICMR-INDIAB lessons, NMJI](https://nmji.in/lessons-learnt-from-the-icmrindiab-study)) | V (abstract checked on PubMed, PMID 37301218, 2026-10-18) |
| Hypertension | 35.5 % (JNC-8) | ICMR-INDIAB 2023 (same) | V (abstract checked on PubMed, PMID 37301218, 2026-10-18) |
| Generalised / abdominal obesity | 28.6 % / 39.5 % (Asia-Pacific cut-offs) | ICMR-INDIAB 2023 | V (abstract checked on PubMed, PMID 37301218, 2026-10-18) |
| Dyslipidaemia (any) | 81.2 % (NCEP ATP III) | ICMR-INDIAB 2023; abstract gives 14,895 of 18,492 tested (of 25,647 eligible for lipids) | V (abstract checked on PubMed, PMID 37301218, 2026-10-18) |
| High total cholesterol ≥ 200 mg/dL | 22.1 %; low HDL 66.8 %; high LDL 49.4 % (23,665 with lipids) | ICMR-INDIAB national lipid analysis ([press](https://madhyamamonline.com/lifestyle/health/nearly-9-in-10-indian-adults-have-abnormal-cholesterol-levels-says-icmr-study-1538706)); Phase I: 13.9 % / 72.3 % / 11.8 % ([PMC4016101](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4016101/)) | S (national lipid paper not found; press only) / V (Phase I) |
| Current smoking | men 19.0 %, women 2.0 % | GATS-2 India 2016–17, 74,037 adults 15+ ([MoHFW fact sheet](https://mohfw.gov.in/sites/default/files/GATS-2%20FactSheet.pdf)) | V |
| Smokeless tobacco | men 29.6 %, women 12.8 % | GATS-2 (same) | V |
| Hypertension at CARRS baseline | men ~30 %, women ~27 % (Delhi, Chennai, Karachi) | Prabhakaran et al. 2017 ([PMC5560901](https://pmc.ncbi.nlm.nih.gov/articles/PMC5560901)) | V |

#### 4.1a Risk-factor means by age and sex, India (NCD-RisC, transcribed 2026-10-18, T-13.2)

Modelled national estimates from the NCD Risk Factor Collaboration, extracted by script from their public CSV files (India rows only; checksums in [evidence/P13_ncdrisc_india.json](evidence/P13_ncdrisc_india.json)). SBP: mean, mmHg, 2015 (*Lancet* 2017;389:37-55). Total and HDL cholesterol: mean, mmol/L, 2018 (*Nature* 2020;582:73-77). Hypertension: prevalence (SBP ≥ 140, DBP ≥ 90 or on treatment) and the share of people with hypertension who are treated / controlled, 2019 (*Lancet* 2021;398:957-80; the file stops at 75–79). Level **V**.

| Age | SBP men | SBP women | TC men | TC women | HDL men | HDL women | Hypertension men (treated / controlled) | Hypertension women (treated / controlled) |
|---|---|---|---|---|---|---|---|---|
| 30–34 | 123.2 | 117.2 | 4.18 | 4.07 | 0.94 | 1.04 | 19 % (8 / 4 %) | 11 % (14 / 10 %) |
| 35–39 | 124.2 | 119.8 | 4.29 | 4.19 | 0.94 | 1.04 | 22 % (11 / 5 %) | 16 % (19 / 12 %) |
| 40–44 | 125.5 | 122.9 | 4.38 | 4.31 | 0.95 | 1.04 | 26 % (14 / 7 %) | 22 % (24 / 15 %) |
| 45–49 | 127.6 | 126.6 | 4.41 | 4.43 | 0.95 | 1.04 | 30 % (19 / 9 %) | 29 % (30 / 17 %) |
| 50–54 | 130.4 | 130.5 | 4.41 | 4.54 | 0.95 | 1.04 | 34 % (25 / 11 %) | 36 % (35 / 19 %) |
| 55–59 | 133.3 | 134.2 | 4.38 | 4.62 | 0.96 | 1.05 | 39 % (30 / 13 %) | 42 % (39 / 21 %) |
| 60–64 | 135.8 | 137.3 | 4.33 | 4.63 | 0.96 | 1.05 | 44 % (35 / 15 %) | 47 % (42 / 21 %) |
| 65–69 | 137.8 | 139.7 | 4.28 | 4.58 | 0.97 | 1.06 | 47 % (39 / 17 %) | 52 % (45 / 21 %) |
| 70–74 | 139.2 | 141.4 | 4.22 | 4.53 | 0.97 | 1.06 | 51 % (42 / 18 %) | 57 % (47 / 21 %) |
| 75–79 | 140.2 | 142.5 | 4.17 | 4.52 | 0.97 | 1.06 | 54 % (44 / 20 %) | 63 % (48 / 22 %) |
| 80–84 | 140.8 | 143.2 | 4.13 | 4.59 | 0.98 | 1.07 | — | — |

**Spread (SD) within an age-sex group** is not in NCD-RisC. ICMR-INDIAB phase 1 (4 states, n = 2,042, adults ≥ 20) gives total cholesterol 158 ± 40 mg/dL (≈ 4.09 ± 1.03 mmol/L; urban 167 ± 43, rural 154 ± 38) and HDL 39 ± 12 mg/dL (≈ 1.01 ± 0.31 mmol/L) ([Joshi et al., *PLoS One* 2014, PMC4016101](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4016101/), Table 3), and SBP SDs of 10–24 mmHg across state subgroups (Table 1). Planned use: cholesterol SD 1.0 mmol/L and HDL SD 0.3 mmol/L (V, all ages pooled); SBP SD ≈ 18 mmHg (S, pooled from subgroup SDs).

**Still open:** mean and SD of blood glucose by age and sex (NCD-RisC publishes diabetes prevalence, not age-specific glucose means).

### 4.2 Incidence (people free of the condition at baseline)

| Parameter | Value | Source | Level |
|---|---|---|---|
| CVD incidence, South Asia (PURE substudy, 33,583 adults) | 5.41 (rural) vs 4.73 (urban) per 1,000 person-years; men 6.42 vs women 3.91 | Joseph et al., *Eur Heart J* 2022;43:2831-40, PMID 35731159; CVD = 35.5 % of deaths; largest PAFs for CVD: hypertension 13.1 %, high non-HDL 11.1 %, diabetes 8.9 % ([St John's](https://www.stjohns.in/publications/cardiovascular-disease-mortality-and-their-associations-with-modifiable-risk-factors-in-a-multi-national-south-asia-cohort-a-pure-substudy)) | V (abstract checked 2026-10-18) |
| CVD event or death, rural Tamil Nadu (6,026 adults) | 4.6 per 1,000 person-years | Indian rural cohort (cited with PURE results above) | S (primary paper not identified; not used for calibration) |
| CVD incidence by risk profile (PURE, 26 countries) | 4.1 / 17.7 / 40.8 per 1,000 PY (low / intermediate / high risk) | Leong DP, Yusuf R, Iqbal R, et al. (PURE), *Lancet Glob Health* 2025;13:e1406-14, PMID 40712612; groups are **WHO 2019 laboratory risk** < 10 %, 10–< 20 %, ≥ 20 %; 41 % of events occur in the low-risk group ([St John's](https://www.stjohns.in/publications/the-burden-of-cardiovascular-events-according-to-cardiovascular-risk-profile-in-adults-from-high-income-middle-income-and-low-income-countries-pure-a-cohort-study)) | V (abstract checked 2026-10-18) |
| Stroke incidence, India | 108–172 per 100,000 per year (crude); young (18–49) Ludhiana 46 per 100,000 | Systematic review, *Int J Stroke* 2021 ([PMC8821978](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8821978/)) | V |
| Hypertension incidence | 82.6 per 1,000 PY (≈ 1 in 6 over 2 years) | CARRS ([PMC5560901](https://pmc.ncbi.nlm.nih.gov/articles/PMC5560901)) | V |
| Diabetes incidence (45+) | men 26.0, women 31.9 per 1,000 PY (age-standardised) | CARRS / MASALA comparison, Narayan et al., *BMJ Open Diab Res Care* 2021 ([AKU](https://scholars.aku.edu/en/publications/incidence-and-pathophysiology-of-diabetes-in-south-asian-adults-l/)) | V |
| MI vs stroke split — **deaths**, ages 30–69 (2015) | Ischaemic heart disease share of IHD + stroke deaths: men 73.8 % (613k : 218k), women 65.3 % (295k : 157k); rural/urban similar (men 73.9 / 73.5 %, women 64.0 / 68.8 %) | Ke C, Gupta R, Xavier D, Prabhakaran D, Mathur P, et al. (Million Death Study), *Lancet Glob Health* 2018;6:e914-23 ([PMC6942542](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6942542/)), Table 1 | V (deaths) |
| MI vs stroke split — **incident events** | no Indian incidence split found (PURE 2020 and the South Asia substudy report total CVD only); covered by assumption §5.2 (death split, ±10 points) | — | A (§5.2) |
| CVD incidence (first CVD event, ages 35–70), PURE | 7.1 per 1,000 person-years in low-income and 6.8 in middle-income countries (4.3 in high-income) | Dagenais et al. (PURE), *Lancet* 2020;395:785-94, PMID 31492501 (abstract) | V (calibration target) |
| Probability of dying at 30–69 (2015, no other causes) | IHD: men 13.1 %, women 6.6 %; stroke: men 5.0 %, women 3.9 % | Ke C, Gupta R, Xavier D, Prabhakaran D, Mathur P, et al. (Million Death Study), *Lancet Glob Health* 2018;6:e914-23 ([PMC6942542](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6942542/)), text | V (calibration target) |

### 4.3 Relative risks for first MI / CVD

| Factor | Value | Source | Level |
|---|---|---|---|
| ApoB/ApoA1 (lipids) | OR 1.59 per SD; PAR 54 %; consistent across ethnic groups | INTERHEART ([Yusuf et al. 2004](https://cadiresearch.org/?p=369); [Joshi et al. JAMA 2007](https://jamanetwork.com/journals/jama/article-abstract/205159)) | V |
| Smoking, diabetes, hypertension | similar relative associations in South Asians and others; South Asians have more elevated ApoB/ApoA1 (43.8 % vs 31.8 %) and diabetes (9.5 % vs 7.2 %) | Joshi et al. JAMA 2007 | V (ORs to transcribe from the paper) |
| Hazard ratios per risk factor | log HRs per unit of age, SBP, cholesterol, diabetes, smoking, BMI and their age interactions | WHO 2019 CVD Risk Chart Working Group, *Lancet Glob Health* 2019 (already in `configs/who_cvd_coefficients.yaml`) | V; used only for cross-checks, not as the generator (§3) |

#### 4.3a Odds ratios for first MI and first stroke (checked against PubMed abstracts 2026-10-18, T-13.2)

**Why global values apply to India:** Joshi et al. (*JAMA* 2007;297:286-94, PMID 17227980; 1,732 South Asian cases, 2,204 controls) found *"similar relative associations … in South Asians compared with individuals from other countries"* for current and former smoking, ApoB/ApoA1, waist-to-hip ratio, hypertension, diabetes, psychosocial factors, exercise and fruit/vegetable intake. The combined OR for all 9 factors was 123.3 in South Asians vs 125.7 elsewhere. South Asians differ in *levels*, not *effects*: first MI at 53.0 vs 58.8 years, raised ApoB/ApoA1 in 43.8 % vs 31.8 % of controls, diabetes in 9.5 % vs 7.2 %. Level **V** (abstract). The South Asia-specific ORs are in the paper's Table 3, which is paywalled and was not read.

| Factor | MI: INTERHEART OR (Yusuf et al., *Lancet* 2004;364:937-52, PMID 15364185) | Stroke: INTERSTROKE OR (O'Donnell et al., *Lancet* 2016;388:761-75, PMID 27431356) |
|---|---|---|
| Current smoking (vs never) | 2.87 | 1.67 |
| Hypertension (history, or ≥ 140/90 for stroke) | 1.91 | 2.98 |
| Diabetes | 2.37 | 1.16 |
| ApoB/ApoA1 (top vs lowest) | 3.25 (quintile) | 1.84 (tertile) |
| Abdominal obesity / waist-to-hip ratio | as printed in the abstract: 1.12 top vs lowest tertile, 1.62 middle vs lowest (a middle tertile above the top is unusual; check the full paper's table before use) | 1.44 (top vs lowest tertile) |
| Psychosocial stress | 2.67 | 2.20 |
| Regular physical activity | 0.86 | 0.60 |
| Daily fruit and vegetables / healthy diet | 0.70 | 0.60 (top vs lowest tertile of diet score) |
| Alcohol | 0.91 (regular) | 2.09 (high or heavy episodic) |

**How the generator may use them:** these are case-control odds ratios for categories, adjusted for the other factors. For first events (rare per year) an OR approximates a relative risk. Continuous factors (SBP, cholesterol) need a per-unit effect: convert the categorical OR using the published category cut-offs, or use per-unit hazard ratios from cohort data. That choice is made in T-13.3. INTERSTROKE reports regional differences in OR size. The South Asian values are only in its figures, so the global values are level **S** for India. Level **V** for MI (Joshi 2007 confirms similarity).

### 4.4 Treatment cascade

| Parameter | Value | Source | Level |
|---|---|---|---|
| Hypertension, adults 45+ (LASI 2017–18) | aware 54.4 %, treated 50.8 %, controlled 28.8 % | Lee et al., *PLoS Med* 2021 ([PMC8425529](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8425529/)) | V |
| Hypertension, adults 18–69 (NNMS 2017–18) | aware 27.9 %, treated 14.5 %, controlled 12.6 % | National NCD Monitoring Survey ([PMC10156594](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10156594/)) | V |
| Statin use, **secondary** prevention (people with prior CHD or stroke, ages 35–70) | low-income PURE countries 3.3 %; lower-middle-income 69.3 % received *no* secondary-prevention drug; all PURE: urban 19.9 % vs rural 11.6 % | Yusuf et al. (PURE), *Lancet* 2011;378:1231-43, PMID 21872920 (abstract) | S — India's PURE income group and India-only rate not verified |
| Statin use, **primary** prevention | no nationally representative Indian estimate found; the 41-country LMIC statin study (Marcus et al., *Lancet Glob Health* 2022, PMC8896912) states it *could not include India* | — | A — assumption needed (see §5) |
| Hypertension treated / controlled by age and sex | §4.1a (NCD-RisC 2019) | *Lancet* 2021;398:957-80 | V |

### 4.5 Risk-factor change over time

| Parameter | Value | Source | Level |
|---|---|---|---|
| SBP with age | stable to ~45 y, then +5–8 mmHg per decade in middle age; faster in women from age 30 | Baltimore Longitudinal Study of Aging; Ji et al. *JAMA Cardiol* 2020 ([summary](https://pace-cme.org/news/faster-rates-of-bp-elevation-with-aging-in-women-vs-men/2455617)); UK life-course cohorts ([Wills et al. PLoS Med 2011](https://discovery-pp.ucl.ac.uk/1314494/1/journal.pmed.1000440.pdf)) | superseded by §4.1a (NCD-RisC India, V) |
| Hypertension incidence by age (Framingham) | 3.3 → 6.2 % per 2 years (men), 1.5 → 8.6 % (women), ages 30–39 → 70–79 | Dannenberg, Garrison & Kannel, *AJPH* 1988 ([PMC1350281](https://pmc.ncbi.nlm.nih.gov/articles/PMC1350281)) | V |
| Tobacco trend | smoking 14.0 → 10.7 %, smokeless 25.9 → 21.4 % (GATS-1 → GATS-2, 7 years) | GATS-2 | V |

### 4.6 Competing death and dropout

| Parameter | Value | Source | Level |
|---|---|---|---|
| Non-CVD mortality by age, sex, residence | nqx from SRS abridged life tables 2016–20 minus the CVD share (~28 % of deaths, GBD 2016) | [SRS Abridged Life Tables 2016–20](https://censusindia.gov.in/nada/index.php/catalog/44377/download/48050/SRS-Abridged_Life_Tables_2016-2020.pdf) (transcribed, §4.6a); India State-Level Disease Burden Initiative, *Lancet Glob Health* 2018 ([IHME](https://www.healthdata.org/research-article/changing-patterns-cardiovascular-diseases-and-their-risk-factors-states-india)) | V (nqx §4.6a; CVD share by sex/residence §4.6b, V for 30–69) |
| Dropout | CARRS: 12,504 of 16,287 completed 2-year follow-up (≈ 77 %); 21,864 people / 176,536 PY in later follow-up | [PMC5560901](https://pmc.ncbi.nlm.nih.gov/articles/PMC5560901); [Emory CARRS](https://diabetes.emory.edu/research/carrs-cohort.html) | V |

#### 4.6a All-cause death probability by age (SRS 2016–20, transcribed 2026-10-18, T-13.2)

5-year probability of dying (nqx) from the official SRS Abridged Life Tables 2016–20, India table. Extracted from the PDF text and checked against the table's own survivor column (162/162 rows consistent). Machine-readable copy with the PDF checksum: [evidence/P13_srs_2016_20_nqx.json](evidence/P13_srs_2016_20_nqx.json). At 85+ everyone eventually dies (nqx = 1); the simulation needs ages up to 84 (baseline 30–74 + 10 years).

| Age | Men total | Men rural | Men urban | Women total | Women rural | Women urban |
|---|---|---|---|---|---|---|
| 30–35 | 0.01065 | 0.01203 | 0.00817 | 0.00683 | 0.00792 | 0.00494 |
| 35–40 | 0.01485 | 0.01647 | 0.01208 | 0.00857 | 0.00966 | 0.00658 |
| 40–45 | 0.02192 | 0.02446 | 0.01746 | 0.01292 | 0.01465 | 0.00985 |
| 45–50 | 0.03041 | 0.03307 | 0.02564 | 0.01854 | 0.01982 | 0.01623 |
| 50–55 | 0.04384 | 0.04710 | 0.03830 | 0.03236 | 0.03643 | 0.02579 |
| 55–60 | 0.07543 | 0.08482 | 0.06006 | 0.05414 | 0.05826 | 0.04653 |
| 60–65 | 0.10280 | 0.11077 | 0.08822 | 0.07696 | 0.08144 | 0.06816 |
| 65–70 | 0.15529 | 0.16402 | 0.13787 | 0.12325 | 0.12798 | 0.11303 |
| 70–75 | 0.22645 | 0.24429 | 0.18984 | 0.18746 | 0.19864 | 0.16274 |
| 75–80 | 0.30815 | 0.32571 | 0.26973 | 0.26852 | 0.27822 | 0.24619 |
| 80–85 | 0.43718 | 0.46685 | 0.37381 | 0.40252 | 0.42954 | 0.34632 |

Annual probability for the yearly simulation step: 1 − (1 − nqx)^(1/5). These are **all-cause** rates; the generator removes the CVD part (non-CVD death = all-cause minus CVD deaths), and the CVD share by age is the open item in §7.

#### 4.6b CVD share of all deaths (to derive non-CVD death, T-13.2)

| Group (2015) | CVD deaths / all deaths | Share | Source | Level |
|---|---|---|---|---|
| Men 30–69 | 857k / 2,501k | 34.3 % | Ke C, Gupta R, Xavier D, Prabhakaran D, Mathur P, et al. (Million Death Study), *Lancet Glob Health* 2018;6:e914-23 ([PMC6942542](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6942542/)), Table 1 | V |
| Women 30–69 | 473k / 1,653k | 28.6 % | same | V |
| Rural men / urban men 30–69 | 589/1,844 · 268/657 | 31.9 % · 40.8 % | same | V |
| Rural women / urban women 30–69 | 337/1,255 · 136/398 | 26.9 % · 34.2 % | same | V |
| Men / women outside 30–69 (all ages ≥ 15 minus 30–69) | 449/1,986 · 379/1,997 | 22.6 % · 19.0 % | derived from the same table | S (mixes ages 15–29 with 70+; ill-defined causes are 18 % of deaths over 70 in MDS) |

Non-CVD death probability = all-cause nqx (§4.6a) × (1 − CVD share). 5-year age-specific shares are in the MDS appendix (not machine-readable); the 30–69 / outside split above is used unless that appendix is transcribed.

### 4.7 Methods literature

| Topic | Source |
|---|---|
| Planning and reporting simulation studies (ADEMP) | Morris, White & Crowther, *Stat Med* 2019 ([PMC6492164](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164)) |
| Synthetic patient lifecycles (state machines, modules) | Synthea / PySynthea ([arXiv 2606.28346](https://arxiv.org/pdf/2606.28346)); Meeker et al., *JAMIA Open* 2022 (doi 10.1093/jamiaopen/ooac067) |
| Joint modelling of several risk factors over time for microsimulation | Review ([arXiv 2609.15353](https://arxiv.org/pdf/2609.15353)) |
| Synthetic cardiovascular data for teaching | [bioRxiv 232611](https://www.biorxiv.org/content/10.1101/232611.full.pdf) |
| Clinical synthetic data for CVD risk factors | García-Vicente et al., LNCS 2022 (doi 10.1007/978-3-031-23905-2_6) |

## 5. Assumptions (no published value yet; to be justified or replaced before Gate K)

1. **SBP over age.** *Replaced 2026-10-18:* the age pattern now comes from NCD-RisC (§4.1a, V), which rises faster in women, as expected. Still an assumption: treated hypertensives lose 10 mmHg on average when treatment starts.
2. **MI/stroke split of first events.** *Updated 2026-10-18:* no Indian incidence split was found. The assumption now uses the Indian **death** split (§4.2, Million Death Study): MI 74 % / stroke 26 % in men, 65 % / 35 % in women. This holds if case fatality is similar for both; sensitivity: ±10 points.
3. **Correlation matrix.** *Searched 2026-10-18:* no published Indian correlation matrix for BMI, SBP, glucose and lipids was found. Options for the owner at T-13.4: (a) moderate literature-style values (e.g. BMI–SBP and BMI–glucose r ≈ 0.2–0.3) as an assumption, plus a sensitivity run with weaker and stronger correlations; or (b) estimate the BMI–SBP–glucose correlations from NFHS-5's measured values. Option (b) needs an exception to D-048 ("parameters not from NFHS-5"), and NFHS-5 has no lipids anyway. Recommended: (a). **Owner chose (a) on 2026-10-18 (D-053).**
4. **Dropout.** About 10 % in year 1, then about 3 % per year, higher in urban young men.
5. **Quitting tobacco.** About 2 % of current users per year.
6. **Event hazard.** Proportional, multiplicative relative risks with no interactions, apart from age × factor attenuation as in the WHO model.
7. **Primary-prevention statin use.** No Indian national estimate exists (§4.4). Assume 5 % of people with high cholesterol take a statin, lowering total cholesterol by about 1 mmol/L; sensitivity 0–15 %.
8. **Blood glucose.** No national age-specific glucose means were found (§4.1a). Diabetes is generated as a yes/no status from published prevalence by age and sex, not from simulated glucose values.

## 6. Estimands, methods and performance (ADEMP-E/M/P), for P15

- **Estimand:** each person's true probability of a first CVD event within 10 years of baseline (known from the generator).
- **Methods compared:**
  - Cox proportional hazards
  - discrete-time logistic regression (person-period)
  - XGBoost (survival objective)
  - the WHO 2019 South Asia engine, as an external comparator
- **Event handling:** censoring by dropout and competing death are handled explicitly (cause-specific hazards; Aalen–Johansen for observed risk).
- **Later visits (T-15.7):** landmark models predict from the year-1 and year-5 visits over the remaining 9 and 5 years. Year 10 is the end of follow-up. Results are in reports/cohort/evaluation_L1.md and evaluation_L5.md.
- **Performance:**
  - Harrell's / Uno's C
  - time-dependent AUC at 10 years
  - calibration-in-the-large and slope; observed vs predicted by decile
  - integrated Brier score
  - **truth recovery:** mean absolute error between predicted and true 10-year risk
  - Monte Carlo error reported for every measure

## 7. Open items before parameters are frozen (Gate K)

1. ~~Transcribe SRS 2016–20 nqx for ages 30–85 by sex and residence (§4.6).~~ Done 2026-10-18 (§4.6a). CVD share of deaths by sex and residence for ages 30–69 added from the Million Death Study (§4.6b); 70+ is approximate (S).
2. Read the full ICMR-INDIAB 2023 paper for mean and SD of SBP, total cholesterol, HDL and glucose by age and sex. Read the ICMR-INDIAB lipid paper for the definitive dyslipidaemia figures (§4.1 has conflicting press numbers). *Mostly done 2026-10-18:* SBP, total and HDL cholesterol means by age and sex, plus the hypertension treatment cascade by age, are in §4.1a (NCD-RisC); SDs from ICMR-INDIAB 2014. The 2023 ICMR-INDIAB paper is not open access. Glucose means by age are still open.
3. Transcribe the South Asian ORs from Joshi et al. JAMA 2007 Table 3 (§4.3). *Done 2026-10-18 (§4.3a):* Joshi 2007 shows South Asian ORs are similar to global ones, so the INTERHEART (MI) and INTERSTROKE (stroke) ORs are used; Table 3 itself is paywalled and unread.
4. Find an India-specific MI : stroke incidence split and statin-use rates (§4.2, §4.4). *Statins 2026-10-18:* secondary prevention from PURE (S); primary prevention has no Indian source and becomes an explicit assumption. *Partly done 2026-10-18:* the split for **deaths** is in §4.2 (Million Death Study); the split for incident events and statin use are still open.
5. ~~Owner approval of §3 design and §5 assumptions.~~ Approved 2026-10-18 (T-13.4, docs/22 §2a).
6. *Searched 2026-10-18:* no published Indian risk-factor correlation matrix (§5.3) and no national glucose means by age (§5.8). Both become explicit assumptions with sensitivity runs.
7. *Done 2026-10-18:* S rows re-checked against PubMed abstracts. ICMR-INDIAB 2023 prevalences and both PURE incidence papers were upgraded to V. Two rows stay S (national lipid paper not found; rural Tamil Nadu source not identified) and are not used for calibration. PURE secondary-prevention statins stay S.

## 8. Data-generating mechanism (T-13.3, 2026-10-18)

Every number used below is in [configs/cohort_simulation.yaml](../configs/cohort_simulation.yaml) with its `source` and check `level` (V verified, S summary only, A assumption, D design choice). The loader (`heartguard.config.cohort_config`) rejects the file if a value has no source, an evidence table's SHA-256 has changed, the size is under 10 lakh, or men are not the majority (D-050). Large tables are read from `docs/evidence/` and never retyped.

**1. People.** Draw `cohort.size` people. Sex follows `sex_share` (default men 70 : women 30) and residence follows `residence_share`. Baseline age is drawn with equal numbers in each 5-year band of 30–74, so every age band has enough people for the per-age checks. Each person gets a `person_id` and the row tag `source = simulated_cohort` (D-051).

**2. Baseline values.**
- SBP, total cholesterol and HDL: normal around the NCD-RisC mean for the person's age band and sex (§4.1a), with the configured SDs. Total cholesterol gets an urban–rural difference of 0.34 mmol/L, centred so that the population mean is unchanged.
- The three values and a latent diabetes score are drawn jointly through a Gaussian copula with the D-053 correlation matrix.
- Diabetes is "yes" when the latent score exceeds a threshold set by age. The odds double per 10 years, with the overall 30–74 prevalence at 15 % (§5.8, A).
- Current smoking is drawn by sex (GATS-2).
- Hypertension = SBP ≥ 140 or treated. Among people with hypertension, the treated share by age and sex follows NCD-RisC 2019. Treated people's SBP is 10 mmHg lower (§5.1).
- Tables use `men`/`women` (NCD-RisC) and `male`/`female` (SRS); the generator maps them.

**3. Each year (discrete-time step).**
- SBP and lipids move with the age curve: the change in the NCD-RisC mean from one band to the next, spread over the band's years, plus a personal random walk (SD 4 mmHg and 0.2 mmol/L, A).
- Smokers quit with probability 2 % a year; nobody starts (A).
- New diabetes arises at the CARRS rate (men 26.0, women 31.9 per 1,000 PY at 45+, half of that below 45).
- New hypertension starts treatment so that the treated share keeps tracking the cascade.
- 5 % of people with total cholesterol ≥ 6.2 mmol/L start a statin, which lowers it by 1 mmol/L (§5.7, A).

**4. First MI or stroke (cause-specific hazards).** For each person-year:
- *h*<sub>MI</sub> = *k*<sub>MI, sex, residence</sub> · *a*(age, sex, residence) · Π RR<sub>MI</sub>
- *h*<sub>stroke</sub> = *k*<sub>stroke, sex, residence</sub> · *a*(age, sex, residence) · Π RR<sub>stroke</sub>

where:
- *a*(age, sex) is the age shape of CVD death, i.e. annualised SRS nqx × the Million Death Study CVD share. This assumes case fatality is flat with age (A).
- The MI share (men 0.74, women 0.65; §5.2) sets how the calibrated total splits between the two causes.
- RR are the INTERHEART / INTERSTROKE values for current smoking, hypertension, diabetes and lipids.
- The lipid RR uses the TC/HDL ratio (ApoB/ApoA1 is not simulated). The top-vs-bottom quintile (MI) or tertile (stroke) OR is spread log-linearly across the groups.
- *k* is solved separately for each cause, sex and residence. Incidence at ages 35–70 then matches PURE South Asia by sex (men 6.42, women 3.91 per 1,000 PY), the configured MI share holds, and PURE's rural : urban ratio (5.41 / 4.73 = 1.14) holds within each sex.
- The ratio is imposed because the Million Death Study's higher urban CVD death share would otherwise make urban incidence higher, the opposite of PURE's directly measured incidence (found in the 2026-10-18 pilot). The absolute rural and urban rates sit above PURE's because the cohort is 70 % men.
- Calibration repeats a 2-lakh pilot 4 times with the latest levels. A single pass is biased by depletion: at a high guessed hazard, high-risk people leave early. That bias was +12 % for men in the pilot.

Event time is uniform within the year. A CVD death with no earlier event counts as a fatal first event.

**5. Competing events.**
- Non-CVD death each year = 1 − (1 − nqx × (1 − CVD share))<sup>1/5</sup>, by age band, sex and residence. The CVD share is from the Million Death Study for ages 30–69; 70+ is approximate (S).
- Dropout is 10 % in year 1 and then 3 % a year, × 1.5 for urban men under 45 (A).
- After a first event, death or dropout, that person's follow-up ends.

**6. Output.**
- A person-visit table: values measured at years 0, 1, 5 and 10 while the person is still followed.
- A person-outcome table: first event type and time, death time, last-seen year.
- A manifest: seed, config SHA-256, row counts and output hashes (T-14.2).

**7. Checks before use (T-14.4, Gate K).** Generated values are compared with the published targets listed in `validation.targets`, per sex (D-050). The tolerance is ±10 % relative. Relative-risk recovery fits a Cox model on the generated data and checks that it returns the configured RRs. The whole check is re-run with the correlations at ×0.5 and ×1.5 (D-053) and the MI share at ±0.10.
