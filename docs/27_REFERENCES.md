# 27 · References

> **Authority:** one list of every published source HeartGuard relies on: what each one gave the project, where it is used, and how well it was checked. Add new sources here in the same format whenever a phase reads one. Detailed numbers stay in the documents named in the "Used in" column. Created 2026-10-18 (owner request).

**Check levels:** **V** = read in the primary source (full text, official table/file, or PubMed abstract). **S** = only seen in a summary, review or press report; never used as a model parameter without a note. **A** = no source found; an explicit assumption ([26 §5](26_SIMULATED_COHORT_RESEARCH.md)).

**Where the numbers are used:** [configs/cohort_simulation.yaml](../configs/cohort_simulation.yaml) cites these sources for every cohort parameter; [configs/who_cvd_coefficients.yaml](../configs/who_cvd_coefficients.yaml) for the risk engine.

**Evidence files** (machine-readable extracts with source-file checksums): [evidence/P13_srs_2016_20_nqx.json](evidence/P13_srs_2016_20_nqx.json), [evidence/P13_ncdrisc_india.json](evidence/P13_ncdrisc_india.json), [evidence/P2_dhs_access_and_terms.md](evidence/P2_dhs_access_and_terms.md).

## 1. Risk engine and heart age

| Source | What it gave HeartGuard | Used in | Level |
|---|---|---|---|
| Kaptoge S, Pennells L, De Bacquer D, et al. (WHO CVD Risk Chart Working Group). World Health Organization cardiovascular disease risk charts: revised models to estimate risk in 21 global regions. *Lancet Glob Health* 2019;7:e1332-45. doi:10.1016/S2214-109X(19)30318-3 ([PMC7025029](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7025029/)); CC BY 4.0 | Coefficients, baseline survival, South Asia recalibration; the 10-year risk shown to users | [configs/who_cvd_coefficients.yaml](../configs/who_cvd_coefficients.yaml), [25](25_FUTURE_RISK_ENGINE.md) | V |
| WHORiskCalculator 1.0.0 (CRAN package) | Independent cross-check of the transcribed coefficients (identical to 7 decimals) | T-7.0a | V |
| D'Agostino RB Sr, Vasan RS, Pencina MJ, et al. General cardiovascular risk profile for use in primary care: the Framingham Heart Study. *Circulation* 2008;117:743-53. doi:10.1161/CIRCULATIONAHA.107.699579 | Heart-age definition and "normal" reference profile (SBP 125, total cholesterol 180 mg/dL = 4.66 mmol/L, non-smoker, no diabetes); paper itself was blocked, values confirmed by the five papers below | heart-age reference, Gate R3 | V (via quotes) |
| Mind the gap: difference between Framingham heart age and real age increases with age in HIV-positive individuals. *BMJ Open* 2013;3:e003245 ([PMC3808785](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3808785/)) | Quotes the reference profile: SBP 125, TC 180 mg/dL, HDL 45 mg/dL, non-smoker, non-diabetic | Gate R3 | V |
| Web-based self-assessment health tools: who are the users and what is the impact of missing input information? *J Med Internet Res* 2014 ([PMC4211033](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4211033/)) | Same profile (SBP 130 at 60+); TC 200 mg/dL in models without HDL | Gate R3 | V |
| Comparison between carotid distensibility-based vascular age and risk-based vascular age in middle-aged adults (2022, [PMC9410254](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9410254/)) | Same profile | Gate R3 | V |
| Ten-year cardiovascular risk estimation through the Framingham Risk Score among commercial motor vehicle drivers (2025, [PMC12020569](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12020569/)) | Same profile | Gate R3 | V |
| Predicted heart age profile across 41 countries (2022, [PMC9596311](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9596311/)); Predicted excess cardiovascular age … Latin American country (2026, [PMC13411265](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC13411265/)) | BMI 22.5 kg/m² for the BMI-based (non-laboratory) heart age | heart-age reference | V |
| Yang Q, et al. Vital Signs: predicted heart age and racial disparities in heart age among U.S. adults at the state level. *MMWR* 2015;64(34):950-8 ([CDC](https://www.cdc.gov/mmwr/preview/mmwrhtml/mm6434a6.htm)) | Ideal range (non-smoker, SBP ≤ 120, BMI < 25, no diabetes) | background for Gate R3 | V |
| Canadian Cardiovascular Society FRS chart 2017 ([PDF](https://ccs.ca/wp-content/uploads/2020/12/FRS_eng_2017_fnl1.pdf)); MSD Manuals Framingham 2008 calculator ([men](https://www.msdmanuals.com/medical-calculators/Framingham08_M-en.htm)) | Framingham points/heart-age tables and men's coefficients, used to test candidate reference profiles | Gate R3 | V |

## 2. Data sources

| Source | What it gave HeartGuard | Used in | Level |
|---|---|---|---|
| International Institute for Population Sciences (IIPS) and ICF. National Family Health Survey (NFHS-5), India 2019-21. Mumbai: IIPS; distributed by The DHS Program ([dhsprogram.com](https://dhsprogram.com/)) | Women's, men's and household files for the ML model (P2–P6); survey ages per sex (women 15–49, men 15–54) | [configs/dataset_sources.yaml](../configs/dataset_sources.yaml), [02](02_DATASET_RESEARCH.md) | V |
| World Bank Microdata Library, catalog 4482 | Published record counts for NFHS-5 files (Gate A) | dataset_sources.yaml | V |

## 3. Simulated cohort parameters (P13, details in [26](26_SIMULATED_COHORT_RESEARCH.md))

### 3.1 Death

| Source | What it gave | Used in | Level |
|---|---|---|---|
| Office of the Registrar General & Census Commissioner, India. SRS based Abridged Life Tables 2016-20 ([PDF](https://censusindia.gov.in/nada/index.php/catalog/44377/download/48050/SRS-Abridged_Life_Tables_2016-2020.pdf)) | 5-year all-cause death probability (nqx) by age, sex and rural/urban; 162 rows checked against lx | 26 §4.6a | V |
| Ke C, Gupta R, Xavier D, et al. (Million Death Study). Divergent trends in ischaemic heart disease and stroke mortality in India from 2000 to 2015. *Lancet Glob Health* 2018;6:e914-23 ([PMC6942542](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6942542/)) | CVD share of deaths (men 34.3 %, women 28.6 % at 30–69); IHD : stroke death split; probability of dying from IHD/stroke at 30–69 | 26 §4.2, §4.6b | V |
| India State-Level Disease Burden Initiative CVD Collaborators. *Lancet Glob Health* 2018 ([IHME](https://www.healthdata.org/research-article/changing-patterns-cardiovascular-diseases-and-their-risk-factors-states-india)) | Overall CVD share of deaths (~28 %), replaced by the Million Death Study values | 26 §4.6 | S |

### 3.2 Risk-factor levels and prevalence

| Source | What it gave | Used in | Level |
|---|---|---|---|
| NCD Risk Factor Collaboration. Worldwide trends in blood pressure from 1975 to 2015. *Lancet* 2017;389:37-55 ([data](https://ncdrisc.org/data-downloads-blood-pressure.html)) | Mean SBP by age and sex, India 2015 | 26 §4.1a | V |
| NCD Risk Factor Collaboration. Repositioning of the global epicentre of non-optimal cholesterol. *Nature* 2020;582:73-77 ([data](https://www.ncdrisc.org/data-downloads-cholesterol.html)) | Mean total, HDL and non-HDL cholesterol by age and sex, India 2018 | 26 §4.1a | V |
| NCD Risk Factor Collaboration. Worldwide trends in hypertension prevalence and progress in treatment and control from 1990 to 2019. *Lancet* 2021;398:957-80 ([data](https://ncdrisc.org/data-downloads-hypertension.html)) | Hypertension prevalence, diagnosed, treated, controlled by age and sex, India 2019 | 26 §4.1a, §4.4 | V |
| Anjana RM, Unnikrishnan R, Deepa M, et al. Metabolic non-communicable disease health report of India: the ICMR-INDIAB national cross-sectional study. *Lancet Diabetes Endocrinol* 2023;11:474-89 (PMID [37301218](https://pubmed.ncbi.nlm.nih.gov/37301218/)) | Diabetes 11.4 %, prediabetes 15.3 %, hypertension 35.5 %, obesity 28.6 / 39.5 %, dyslipidaemia 81.2 % | 26 §4.1 | V (abstract) |
| Joshi SR, Anjana RM, Deepa M, et al. Prevalence of dyslipidemia in urban and rural India: the ICMR-INDIAB study. *PLoS One* 2014;9:e96808 ([PMC4016101](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4016101/)) | Cholesterol and HDL means and SDs (158 ± 40, 39 ± 12 mg/dL); SBP SDs | 26 §4.1, §4.1a | V |
| ICMR-INDIAB national lipid analysis (press report, [Madhyamam](https://madhyamamonline.com/lifestyle/health/nearly-9-in-10-indian-adults-have-abnormal-cholesterol-levels-says-icmr-study-1538706)); [Down To Earth summary](https://www.downtoearth.org.in/news/health/india-s-diabetes-epidemic-just-got-more-grim-lancet-report-reveals-why-89946); [NMJI lessons](https://nmji.in/lessons-learnt-from-the-icmrindiab-study) | High TC 22.1 %, low HDL 66.8 %, high LDL 49.4 % (paper not found) | 26 §4.1 | S |
| Global Adult Tobacco Survey 2 (GATS-2) India 2016-17, MoHFW ([fact sheet](https://mohfw.gov.in/sites/default/files/GATS-2%20FactSheet.pdf)) | Smoking men 19.0 %, women 2.0 %; smokeless 29.6 / 12.8 %; GATS-1 → 2 trend | 26 §4.1, §4.5 | V |
| Prabhakaran D, et al. (CARRS) 2017 ([PMC5560901](https://pmc.ncbi.nlm.nih.gov/articles/PMC5560901)); [Emory CARRS](https://diabetes.emory.edu/research/carrs-cohort.html) | Hypertension at baseline and incidence (82.6 / 1,000 PY); follow-up completion (dropout) | 26 §4.1, §4.2, §4.6 | V |

### 3.3 Incidence

| Source | What it gave | Used in | Level |
|---|---|---|---|
| Joseph P, Kutty VR, Mohan V, et al. Cardiovascular disease, mortality, and their associations with modifiable risk factors in a multi-national South Asia cohort: a PURE substudy. *Eur Heart J* 2022;43:2831-40 (PMID [35731159](https://pubmed.ncbi.nlm.nih.gov/35731159/)) | CVD incidence rural 5.41 / urban 4.73, men 6.42 / women 3.91 per 1,000 PY; PAFs | 26 §4.2 | V (abstract) |
| Dagenais GR, Leong DP, Rangarajan S, et al. (PURE). Variations in common diseases, hospital admissions, and deaths in middle-aged adults in 21 countries. *Lancet* 2020;395:785-94 (PMID [31492501](https://pubmed.ncbi.nlm.nih.gov/31492501/)) | CVD incidence 7.1 (LIC) / 6.8 (MIC) per 1,000 PY — calibration target | 26 §4.2 | V (abstract) |
| Leong DP, Yusuf R, Iqbal R, et al. (PURE). The burden of cardiovascular events according to cardiovascular risk profile (PURE). *Lancet Glob Health* 2025;13:e1406-14 (PMID [40712612](https://pubmed.ncbi.nlm.nih.gov/40712612/)) | Event rates 4.1 / 17.7 / 40.8 per 1,000 PY in WHO 2019 lab risk groups < 10 %, 10–< 20 %, ≥ 20 % | 26 §4.2; P15 comparison | V (abstract) |
| Stroke incidence in India: systematic review. *Int J Stroke* 2021 ([PMC8821978](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8821978/)) | Stroke incidence 108–172 per 100,000 per year | 26 §4.2 | V |
| Narayan KMV, et al. Incidence and pathophysiology of diabetes in South Asian adults (CARRS / MASALA). *BMJ Open Diab Res Care* 2021 ([AKU](https://scholars.aku.edu/en/publications/incidence-and-pathophysiology-of-diabetes-in-south-asian-adults-l/)) | Diabetes incidence men 26.0, women 31.9 per 1,000 PY (45+) | 26 §4.2 | V |
| Dannenberg AL, Garrison RJ, Kannel WB. Incidence of hypertension in the Framingham Study. *AJPH* 1988 ([PMC1350281](https://pmc.ncbi.nlm.nih.gov/articles/PMC1350281)) | Hypertension incidence by age and sex | 26 §4.5 | V |

### 3.4 Relative risks

| Source | What it gave | Used in | Level |
|---|---|---|---|
| Yusuf S, Hawken S, Ounpuu S, et al. (INTERHEART). Effect of potentially modifiable risk factors associated with myocardial infarction in 52 countries. *Lancet* 2004;364:937-52 (PMID [15364185](https://pubmed.ncbi.nlm.nih.gov/15364185/)) | MI odds ratios: smoking 2.87, ApoB/ApoA1 3.25, hypertension 1.91, diabetes 2.37, psychosocial 2.67, etc. | 26 §4.3a | V (abstract) |
| Joshi P, Islam S, Pais P, et al. Risk factors for early myocardial infarction in South Asians compared with individuals in other countries. *JAMA* 2007;297:286-94 (PMID [17227980](https://pubmed.ncbi.nlm.nih.gov/17227980/)) | South Asian ORs similar to other regions; first MI at 53.0 vs 58.8 years; higher ApoB/ApoA1 and diabetes. Table 3 (paywalled) not read | 26 §4.3a | V (abstract) |
| O'Donnell MJ, Chin SL, Rangarajan S, et al. (INTERSTROKE). Global and regional effects of potentially modifiable risk factors associated with acute stroke in 32 countries. *Lancet* 2016;388:761-75 (PMID [27431356](https://pubmed.ncbi.nlm.nih.gov/27431356/)) | Stroke odds ratios: hypertension 2.98, smoking 1.67, diabetes 1.16, ApoB/ApoA1 1.84, etc. | 26 §4.3a | V (abstract); S for India-specific size |

### 3.5 Treatment

| Source | What it gave | Used in | Level |
|---|---|---|---|
| Lee J, et al. (LASI 2017-18). *PLoS Med* 2021 ([PMC8425529](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8425529/)) | Hypertension aware 54.4 %, treated 50.8 %, controlled 28.8 % (45+) | 26 §4.4 | V |
| National NCD Monitoring Survey 2017-18 ([PMC10156594](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10156594/)) | Hypertension aware 27.9 %, treated 14.5 %, controlled 12.6 % (18–69) | 26 §4.4 | V |
| Yusuf S, Islam S, Chow CK, et al. (PURE). Use of secondary prevention drugs for cardiovascular disease in the community. *Lancet* 2011;378:1231-43 (PMID [21872920](https://pubmed.ncbi.nlm.nih.gov/21872920/)) | Statins after CHD/stroke: 3.3 % in low-income countries; urban 19.9 % vs rural 11.6 % | 26 §4.4 | S for India |
| Marcus ME, et al. Use of statins for the prevention of cardiovascular disease in 41 low-income and middle-income countries. *Lancet Glob Health* 2022;10:e369-79 ([PMC8896912](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8896912/)) | Confirms no Indian data in that study, so primary-prevention statin use is an assumption | 26 §4.4, §5.7 | V |

### 3.6 Risk-factor change over time

| Source | What it gave | Used in | Level |
|---|---|---|---|
| Ji H, et al. *JAMA Cardiol* 2020 ([summary](https://pace-cme.org/news/faster-rates-of-bp-elevation-with-aging-in-women-vs-men/2455617)); Wills AK, et al. *PLoS Med* 2011 ([PDF](https://discovery-pp.ucl.ac.uk/1314494/1/journal.pmed.1000440.pdf)) | BP rises faster with age in women; superseded for India by NCD-RisC (§3.2) | 26 §4.5 | S |

## 4. Methods

| Source | What it gave | Used in |
|---|---|---|
| Morris TP, White IR, Crowther MJ. Using simulation studies to evaluate statistical methods (ADEMP). *Stat Med* 2019 ([PMC6492164](https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164)) | Plan and report the cohort study as Aims, Data-generating mechanisms, Estimands, Methods, Performance | 26 §1–6 |
| Synthea / PySynthea ([arXiv 2606.28346](https://arxiv.org/pdf/2606.28346)); Meeker et al., *JAMIA Open* 2022, doi:10.1093/jamiaopen/ooac067 | Synthetic patient lifecycles (state machines) | 26 §4.7 |
| Joint modelling of several risk factors over time for microsimulation (review, [arXiv 2609.15353](https://arxiv.org/pdf/2609.15353)) | Correlated risk-factor trajectories | 26 §4.7 |
| Synthetic cardiovascular data for teaching ([bioRxiv 232611](https://www.biorxiv.org/content/10.1101/232611.full.pdf)) | Example of a labelled simulated CVD dataset | 26 §4.7 |

## 5. Related work: IEEE papers (added 2026-10-22, owner request)

Cited in [academic report §1.1](../reports/academic_report.md) as refs 17–29, for context only; no number from them is used as a model parameter. Each title, author list, venue and DOI was checked on OpenAlex (all DOIs have IEEE's 10.1109 prefix); their findings were read only in abstracts or search summaries, so they are level **S**.

| Source | What it gave HeartGuard | Used in | Level |
|---|---|---|---|
| Mohan S, Thirumalai C, Srivastava G. Effective heart disease prediction using hybrid machine learning techniques. *IEEE Access* 2019;7:81542-54. doi:10.1109/ACCESS.2019.2923707 | Most-cited baseline: hybrid random forest + linear model, 88.7 % accuracy on UCI | report §1.1 [17] | S |
| Ghosh P, Azam S, Jonkman M, et al. Efficient prediction of cardiovascular disease using ML algorithms with Relief and LASSO feature selection techniques. *IEEE Access* 2021;9:19304-26. doi:10.1109/ACCESS.2021.3053759 | Feature selection; bagging/boosting on combined UCI datasets | report §1.1 [18] | S |
| Rahim A, Rasheed Y, Azam F, et al. An integrated machine learning framework for effective prediction of cardiovascular diseases. *IEEE Access* 2021;9:106575-88. doi:10.1109/ACCESS.2021.3098688 | Handling missing values and class imbalance before modelling | report §1.1 [19] | S |
| Ali L, Niamat A, Khan JA, et al. An optimized stacked SVM based expert system for the effective prediction of heart failure. *IEEE Access* 2019;7:54007-14. doi:10.1109/ACCESS.2019.2909969 | Classical-ML comparison (stacked SVMs) | report §1.1 [20] | S |
| Harikarthik SK, et al. Heart disease prediction using XGBoost and random forest models. ICMCSI 2024. doi:10.1109/ICMCSI61536.2024.00009 | XGBoost vs random forest | report §1.1 [21] | S |
| Naveen S, et al. Effective heart disease prediction framework using random forest and logistic regression. ViTECoN 2023. doi:10.1109/ViTECoN58111.2023.10157078 | Logistic regression as a baseline | report §1.1 [22] | S |
| Chen Y-H, Wu C. Improving heart disease diagnosis via a voting ensemble approach. AVSS 2025. doi:10.1109/AVSS65446.2025.11149905 | Ensembles | report §1.1 [23] | S |
| Sethi A, Dharmavaram S, Somasundaram SK. Explainable AI (XAI) approach to heart disease prediction. AIIoT 2024. doi:10.1109/AIIoT58432.2024.10574635 | Explainable model behind a user interface | report §1.1 [24] | S |
| Madhusai B, et al. Explainable AI for cardiovascular health: a SHAP-based framework. ICPCT 2025. doi:10.1109/ICPCT64145.2025.10940403 | SHAP on XGBoost / random forest | report §1.1 [25] | S |
| Nowrin NA, et al. Harnessing machine learning to forecast cardiovascular disease risk with explainable AI. QPAIN 2025. doi:10.1109/QPAIN66474.2025.11172267 | Risk forecasting on Framingham data with SHAP and LIME | report §1.1 [26] | S |
| Gadde A, Chintala S. Comprehensive study on heart disease prediction and risk stratification using XAI. ICISCN 2025. doi:10.1109/ICISCN64258.2025.10934680 | Survey of XAI methods (SHAP, LIME, PDP); risk tiers | report §1.1 [27] | S |
| Jesmin Mofi S, Madhavan K, Pavithra S. AI and ML in cardiovascular risk prediction: a comprehensive review of models and validation. ICDSAAI 2025. doi:10.1109/ICDSAAI65575.2025.11011725 | Open problems: external validation, replicability, bias across populations | report §1.1 [28] | S |
| Prakoso SD, Permanasari AE, Pratama AR. Heart disease prediction using ML: a systematic literature review. ICITACEE 2023. doi:10.1109/ICITACEE58587.2023.10277209 | UCI data in 25 of 32 studies; random forest most common | report §1.1 [29] | S |

## 6. Searched, nothing usable found (2026-10-18)

- IEEE paper using NFHS data for heart disease, hypertension or diabetes (searched 2026-10-22) → none found; noted as a gap HeartGuard fills (report §1.1).
- IEEE paper on probability calibration of heart-risk models (searched 2026-10-22) → none found.
- Published correlation matrix of BMI, SBP, glucose and lipids for Indian adults → assumption (a), [26 §5.3](26_SIMULATED_COHORT_RESEARCH.md).
- National mean blood glucose by age and sex → diabetes generated as a status from prevalence ([26 §5.8](26_SIMULATED_COHORT_RESEARCH.md)).
- India-specific MI : stroke split of incident events → the Million Death Study death split is used ([26 §5.2](26_SIMULATED_COHORT_RESEARCH.md)).
- Nationally representative primary-prevention statin use in India → assumption ([26 §5.7](26_SIMULATED_COHORT_RESEARCH.md)).

Health-guidance pages shown to users are listed separately, with their check dates, in [configs/guidance_references.yaml](../configs/guidance_references.yaml).

## 7. IoT monitoring (P18, added 2026-11-19)

| Source | What it gave HeartGuard | Used in | Level |
|---|---|---|---|
| R-IOT-1 Royal College of Physicians. National Early Warning Score (NEWS) 2: standardising the assessment of acute-illness severity in the NHS. London: RCP, 2017. https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/ | Highest-score bands used as danger-sign limits: HR ≤ 40 or ≥ 131 bpm, SpO₂ (scale 1) ≤ 91 %, systolic BP ≤ 90 mmHg | [28 §6.1](28_IOT_LIVE_MONITORING.md) | V (chart reproduced by NHS trusts, checked 2026-11-19) |
| R-IOT-2 World Health Organization. Pulse Oximetry Training Manual. Geneva: WHO, 2011. | SpO₂ < 90 % is a clinical emergency; ≤ 94 % needs quick assessment | [28 §6.1](28_IOT_LIVE_MONITORING.md) | S (secondary reproduction read; original to be checked) |
| R-IOT-3 American Heart Association. Understanding blood pressure readings. https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings | Hypertensive crisis: systolic ≥ 180 and/or diastolic ≥ 120 mmHg | [28 §6.1](28_IOT_LIVE_MONITORING.md) | S (well-known category; page to be re-checked) |
| R-IOT-4 Bourke AK, O'Brien JV, Lyons GM. Evaluation of a threshold-based tri-axial accelerometer fall detection algorithm. *Gait & Posture* 2007;26(2):194–199. doi:10.1016/j.gaitpost.2006.09.012 | Threshold-on-resultant-acceleration fall detection method; the threshold value itself is set by HeartGuard's own trials (T-18.10) | [28 §6.1](28_IOT_LIVE_MONITORING.md) | S (abstract read) |
