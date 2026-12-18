# 02 · Dataset Research

> **Authority:** This document is the single source of truth for dataset facts, record counts, the target definition and the dataset strategy. Other documents link here instead of restating these facts.
> **Research date:** 2026-10-11. **Status of strategy:** PROVISIONAL until Gate A (see [16_IMPLEMENTATION_PLAN.md](16_IMPLEMENTATION_PLAN.md)) confirms the counts and variables against the downloaded files.
> **No data was downloaded, processed or modelled during this research.**
>
> **⚠ Revision 3 (2026-10-11) — owner requirement "Indian data only":** the U.S. BRFSS strategy in §1–§10 is **retired** (kept as the record of what was investigated). The current strategy is in **§11**: Indian NFHS-5 data for the ML models, plus the WHO 2019 South-Asia risk model for future-risk prediction ([25](25_FUTURE_RISK_ENGINE.md)). Where §1–§10 and §11 disagree, §11 wins.

---

## 1. Summary for readers in a hurry

| Question | Answer |
|---|---|
| Is there a single public, freely downloadable dataset with ≥ 500,000 records suited to heart-disease modelling? | **No.** The largest single-year candidate, BRFSS 2024, has **457,670** records (verified, CDC). |
| Can 500,000 records be reached defensibly? | **Yes, at the raw-record level**, by pooling **BRFSS 2023 (433,323) + BRFSS 2024 (457,670) = 890,993 raw records**. Both years use the same survey system, the same target derivation and CDC documents how to pool years. Whether ≥ 500,000 *usable labelled* records remain after exclusions is **NOT YET VERIFIED** — it must be measured in Gate A. |
| What does the target mean? | `_MICHD`: the respondent **reports ever having been told** they had **coronary heart disease (angina/CHD) or a heart attack (myocardial infarction)**. Self-reported, lifetime, cross-sectional. |
| Does it support future-risk prediction? | **No.** It supports **Task A — classification of existing, self-reported disease**. The original project title must not claim "risk prediction". See §6. |
| Recommended strategy | **Strategy B+C hybrid:** pooled, harmonized BRFSS 2023 + 2024 as the development dataset, with a **temporal generalization check** (train on 2023 → evaluate on 2024). An optional enriched-feature experiment on BRFSS 2023 alone (adds blood pressure / cholesterol awareness) is a separate experiment (Strategy D). |
| What must never be combined with it? | Kaggle derivatives of BRFSS (they *are* BRFSS rows — combining double-counts people), the UCI Heart Disease data (different target and features), and the Kaggle "cardio 70k" file (unknown provenance). |

---

## 2. Research methodology

1. Started from the project owner's suggested source (CDC BRFSS 2024 annual data page) and the research directions in the brief (government surveillance surveys, longitudinal cohorts, national health surveys, established ML repositories).
2. For each candidate, facts were taken from the **official publisher's page or documentation** wherever reachable. Where only secondary sources were reachable (for example Kaggle pages that require JavaScript), the fact is labelled **"secondary — not verified"**.
3. CDC PDFs (calculated-variable documentation, overview, weighting guide) were read by extracting their text locally; quotations below are taken from that text.
4. A fact is marked:
   - **VERIFIED** — read directly from the official source on 2026-10-11.
   - **SECONDARY** — reported by a non-authoritative source; must be re-checked.
   - **NOT VERIFIED** — unknown; the "how to verify" column explains the follow-up.
5. Every candidate is classified with the compatibility scale A–E from the brief (§5).

### Sources consulted

| ID | Source | URL |
|---|---|---|
| S1 | CDC — 2024 BRFSS Survey Data and Documentation | https://www.cdc.gov/brfss/annual_data/annual_2024.html |
| S2 | CDC — 2023 BRFSS Survey Data and Documentation | https://www.cdc.gov/brfss/annual_data/annual_2023.html |
| S3 | CDC — 2022 BRFSS Survey Data and Documentation | https://www.cdc.gov/brfss/annual_data/annual_2022.html |
| S4 | CDC — Calculated Variables in the 2024 BRFSS Data File (PDF, dated Aug 7 2025) | https://www.cdc.gov/brfss/annual_data/2024/pdf/2024-calculated-variables-version4-508.pdf |
| S5 | CDC — Calculated Variables in the 2023 BRFSS Data File (PDF) | https://www.cdc.gov/brfss/annual_data/2023/pdf/2023-calculated-variables-version4-508.pdf |
| S6 | CDC — 2024 Summary Matrix of Calculated Variables | https://www.cdc.gov/brfss/annual_data/2024/summary_matrix_24.html |
| S7 | CDC — BRFSS Overview 2024 (PDF) | https://www.cdc.gov/brfss/annual_data/2024/pdf/Overview_2024-508.pdf |
| S8 | CDC — Complex Sampling Weights and Preparing Module Data for Analysis 2024 (PDF) | https://www.cdc.gov/brfss/annual_data/2024/pdf/Complex-Sampling-Weights-and-Preparing-Module-Data-for-Analysis-2024-508.pdf |
| S9 | UCI ML Repository — Heart Disease | https://archive.ics.uci.edu/dataset/45/heart+disease |
| S10 | CDC NCHS — Public-Use Linked Mortality Files | https://www.cdc.gov/nchs/data-linkage/mortality-public.htm |
| S11 | NHLBI BioLINCC — Teaching datasets (Framingham) | https://biolincc.nhlbi.nih.gov/teaching/ |
| S12 | Kaggle — Heart Disease Health Indicators (BRFSS 2015, A. Teboul) | https://www.kaggle.com/datasets/alexteboul/heart-disease-health-indicators-dataset |
| S13 | Kaggle — Personal Key Indicators of Heart Disease (K. Pytlak) | https://www.kaggle.com/datasets/kamilpytlak/personal-key-indicators-of-heart-disease |
| S14 | OpenML mirror of Kaggle "cardio" 70k dataset | https://api.openml.org/d/45547 |
| S15 | UK Biobank (cohort description; secondary summaries) | https://www.ukbiobank.ac.uk/ |
| S16 | BRFSS core-section rotation table 2022–2027 (CDC-related ICR document, secondary) | https://omb.report/icr/202608-0920-005/doc/171807500.pdf |
| S17 | NCHS — Codebook for the 2019 Public-Use Linked Mortality Files (created 2022-04-28) | https://www.cdc.gov/nchs/data/datalinkage/public-use-linked-mortality-files-data-dictionary.pdf |
| S18 | NCHS — public-use linked mortality download folder | https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/ |
| S19 | NCHS — Data User Agreement (2024-09-17) | https://www.cdc.gov/nchs/data_access/restrictions.htm |
| S20 | NHANES 2017–2018 Blood Pressure (BPX_J) documentation | https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BPX_J.htm |
| S21 | BioLINCC — Framingham teaching dataset documentation (2021a) | https://biolincc.nhlbi.nih.gov/media/teachingstudies/FHS_Teaching_Longitudinal_Data_Documentation_2021a.pdf |
| S22 | Kaggle — "Framingham heart study dataset" (A. Bhardwaj); metadata via Kaggle's public API | https://www.kaggle.com/datasets/aasheesh200/framingham-heart-study-dataset |

---

## 3. Two prediction problems (why the target matters)

**Task A — existing / self-reported disease classification.** The label says whether a person *already has* (or reports having had) a condition at the time of data collection. A model trained on it estimates "how likely is it that a person with this profile is in the labelled-positive group?" It says nothing about what will happen in the future.

**Task B — future cardiovascular risk prediction.** The label is an event that happens *after* a defined prediction time, within a defined horizon (for example "first heart attack within 10 years"). This needs longitudinal data, a clear baseline time, follow-up, handling of people lost to follow-up (censoring) and protection against using information from after the baseline (temporal leakage).

**Why this matters for HeartGuard:** in a cross-sectional survey many "risk factors" are measured *after* the disease began. A person who had a heart attack may since have stopped smoking, started exercising, or been diagnosed with high blood pressure during follow-up care. A Task A model learns these associations, including reverse-direction ones. Its output must therefore be described as an association-based estimate for a *reported existing condition* — not as personal future risk.

---

## 4. Candidate datasets — detailed findings

### 4.1 CDC BRFSS 2024 (LLCP combined landline + cell file)

| Attribute | Finding | Status |
|---|---|---|
| Source / publisher | U.S. Centers for Disease Control and Prevention (CDC), Behavioral Risk Factor Surveillance System | VERIFIED (S1) |
| Official URL | https://www.cdc.gov/brfss/annual_data/annual_2024.html | VERIFIED |
| Download | SAS Transport: `/brfss/annual_data/2024/files/LLCP2024XPT.zip` (64.3 MB zip); ASCII: `LLCP2024ASC.zip` (41.5 MB); codebook zip; calculated-variables PDF | VERIFIED (S1) |
| Release | Data files dated **August 2025** | VERIFIED (S1) |
| Record count | **457,670** ("There are 457,670 records for 2024.") | VERIFIED (S1) |
| Variables | 345 in the XPT file; ASCII record length 2,111 | VERIFIED (S1) |
| Unit of observation | One completed telephone interview with one adult (18+) respondent | VERIFIED (S7: landline selects a random adult in household; cell reaches the adult answering) |
| Population / geography | Non-institutionalised U.S. adults with telephones; 49 states, DC, Guam, Puerto Rico, US Virgin Islands. **Tennessee is not included** in 2024 (insufficient data) | VERIFIED (S1, S7) |
| Sampling | Disproportionate stratified sample (DSS) for landline in 51 areas; simple random sample in GU/PR/VI; cell-phone sample; many states sample disproportionately by sub-state region | VERIFIED (S7) |
| Weighting | Iterative proportional fitting ("raking") on age×sex, race/ethnicity, education, marital status, region, tenure, phone source, etc. Final weight `_LLCPWT`; strata `_STSTR`; clusters `_PSU` | VERIFIED (S7, S8) |
| Self-report | "All responses are self-reported; the BRFSS does not conduct proxy interviews." | VERIFIED (S7) |
| Target | `_MICHD` (see §4.6) | VERIFIED (S4) |
| Missing-data codes | Most items use 7/77/777 (don't know) and 9/99/999 (refused / missing); skip patterns create structural missingness | VERIFIED (S7) |
| Public-file suppression | Sub-state geography, detailed race/ethnicity and ages above 80 are removed from public files | VERIFIED (S7) |
| Special 2024 note | CDC states the data set "has been modified to comply with President Trump's executive orders" and that removed questions can produce apparent inconsistencies | VERIFIED (S1) |
| Rotating-core content | **Hypertension Awareness and Cholesterol Awareness are not in the 2024 core** (asked in odd years). `_RFHYPE6` / `_RFCHOL3` are absent from the 2024 calculated-variable matrix | Matrix VERIFIED (S6); rotation table SECONDARY (S16) |
| License / terms | U.S. federal public-use survey data, free to download without registration. CDC's exact public-use terms were **NOT VERIFIED**; state agreements forbid re-identification and linkage. | NOT VERIFIED — read CDC BRFSS data-use statement before implementation (T-2.1) |
| Registration | None required for public files | VERIFIED (direct links on S1) |
| Repeated observations | No person identifier across years; each record is a separate interview. Within a year, records are identified by state + sequence number (`_STATE`, `SEQNO`) | Cross-year: inherent; within-year key NOT VERIFIED — confirm uniqueness in T-2.3 |
| Computational notes | ~457k rows × 345 columns read in full as float64 ≈ 1.3 GB in memory (estimate). Read only selected columns, in chunks, then persist as Parquet | Estimate — benchmark in T-2.3 |

### 4.2 CDC BRFSS 2023

| Attribute | Finding | Status |
|---|---|---|
| Record count | **433,323** ("There are 433,323 records for 2023.") | VERIFIED (S2) |
| Variables | 345 (XPT); ASCII record length 2,111 | VERIFIED (S2) |
| Release | Data files dated February 2025 (page) | VERIFIED (S2) |
| Target | `_MICHD`, derived identically from `CVDINFR4` and `CVDCRHD4` | VERIFIED (S5) |
| Extra content vs 2024 | Includes **Hypertension Awareness** (`_RFHYPE6` from `BPHIGH6`) and **Cholesterol Awareness** (`_RFCHOL3`, `_CHOLCH3` from `CHOLCHK3`, `TOLDHI3`) | VERIFIED (S5) |
| Everything else | Same survey system, design, weighting approach and self-report limitations as 2024 | Assumed same design family; confirm year-specific details in the 2023 overview during T-2.2 |

### 4.3 CDC BRFSS 2022 (reserve)

| Attribute | Finding | Status |
|---|---|---|
| Record count | **445,132** | VERIFIED (S3) |
| Variables | 326 (XPT); release November 2023 | VERIFIED (S3) |
| Role | Reserve: an additional temporal hold-out or a substitute if 2023 fails Gate A. Not part of the default strategy (keeps scope small). | Decision D-02 |

### 4.4 Other candidates

| Candidate | Key facts | Status |
|---|---|---|
| **Kaggle "Heart Disease Health Indicators" (BRFSS 2015, A. Teboul)** | 253,680 rows, 22 columns, target `HeartDiseaseorAttack` (0/1); 229,787 negative / 23,893 positive (≈ 9.4 %) | SECONDARY (S12 page not machine-readable; figures from mirrors and papers) |
| **Kaggle "Personal Key Indicators of Heart Disease" (K. Pytlak)** | Derived from BRFSS 2020 (and a 2022 update). 2020 version reported as 319,795 rows (a study reports 301,717 after dropping 18,078 identical rows). Target `HeartDisease` (2020) / `HadHeartAttack` & `HadAngina` (2022) | SECONDARY / NOT VERIFIED (S13 not machine-readable) |
| **UCI Heart Disease (Cleveland, Hungary, Switzerland, VA Long Beach)** | 303 instances in the processed Cleveland set; 13 clinical features (e.g., chest-pain type, resting BP, cholesterol, max heart rate, ST depression, thallium); target `num` = angiographic disease status (> 50 % narrowing); donated 1988; CC BY 4.0; has missing values | VERIFIED (S9) |
| **Kaggle "Cardiovascular Disease dataset" (cardio, ~70,000 rows)** | Binary `cardio` target; features age (days), height, weight, sex, systolic/diastolic BP, cholesterol, glucose, smoking, alcohol, activity. OpenML uploader notes **no information on where the data was collected** | Provenance NOT VERIFIABLE (S14) |
| **Framingham Heart Study teaching dataset (NHLBI BioLINCC)** | 4,434 participants; 11,627 person-exams; three exams ≈ 6 years apart (≈ 1956–1968); adjudicated CVD events with follow-up times; free on request; anonymised by permutation; secondary sources state it is **not appropriate for publication** | Counts SECONDARY (BioLINCC documentation); terms NOT VERIFIED (S11) |
| **NHANES 1999–2018 + NCHS public-use linked mortality file** | Cross-sectional exam + lab data (measured BP, cholesterol, HbA1c) linked to National Death Index; mortality status and underlying cause (heart disease = `UCOD_LEADING` 001); public files perturb follow-up time or cause of death for some records; adults only | Linkage facts VERIFIED/SECONDARY (S10); adult record count NOT VERIFIED |
| **NHIS 1986–2018 + NCHS public-use linked mortality file** | Large in-person household survey with self-reported CHD/angina/heart attack and mortality follow-up; questionnaire redesigned in 1997 and 2019 | Linkage VERIFIED (S10); sample-adult counts NOT VERIFIED |
| **UK Biobank** | ≈ 500,000 adults aged 40–69 recruited 2006–2010 in England, Scotland and Wales; outcomes via hospital, death, cancer and primary-care record linkage; access needs an approved application, a fee and a use agreement | SECONDARY (S15) |

---

## 5. Comparison matrix

Compatibility is assessed **relative to the recommended primary source (pooled BRFSS 2023+2024)** using the brief's scale: **A** directly compatible · **B** compatible after harmonization · **C** external validation only · **D** separate experiment only · **E** not suitable.

| Dataset | Source | Verified record count | Unit | Target | Existing vs future | Features | Population | License | Data quality | Compatibility | Main limitations | Suitability | Verification |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BRFSS 2024 | CDC (S1) | 457,670 | Adult interview | `_MICHD` | Existing, self-reported, lifetime | ~345 vars; demographics, behaviours, chronic conditions; **no BP/cholesterol awareness** | U.S. adults with phones; TN missing | Public-use (terms to confirm) | Official QA, documented missing codes, complex design | — (primary, part 2) | Self-report; cross-sectional; design weights; removed items | **High (primary)** | Count & target VERIFIED |
| BRFSS 2023 | CDC (S2) | 433,323 | Adult interview | `_MICHD` | Existing, self-reported, lifetime | ~345 vars incl. BP & cholesterol awareness | U.S. adults with phones | Public-use (terms to confirm) | As above | **B** with 2024 (same target; common features after mapping; suffix changes possible) | As above | **High (primary, part 1)** | Count & target VERIFIED |
| BRFSS 2022 | CDC (S3) | 445,132 | Adult interview | `_MICHD` (assumed) | Existing | 326 vars | U.S. adults with phones | Public-use | As above | **B** (reserve) | Older; not needed for 500k | Reserve | Count VERIFIED; target NOT VERIFIED |
| Kaggle BRFSS 2015 | Kaggle (S12) | 253,680 (secondary) | Adult interview (derived) | `HeartDiseaseorAttack` | Existing | 21 recoded features | U.S. 2015 | Kaggle-stated (not verified) | Pre-cleaned by third party; cleaning undocumented | **E** for combination (re-packaged BRFSS; undocumented processing); D as a teaching comparison at most | Third-party processing; older year | Not recommended | SECONDARY |
| Kaggle Pytlak 2020/2022 | Kaggle (S13) | ~319,795 (2020, secondary) | Adult interview (derived) | `HeartDisease` / `HadHeartAttack` | Existing | ~17–40 recoded | U.S. | Not verified | Third-party processing | **E** — *contains the same BRFSS respondents* as primary-year files; combining would double count | Duplication of source records | Not recommended | NOT VERIFIED |
| UCI Heart Disease | UCI (S9) | 303 (Cleveland processed) | Patient referred for angiography | `num` angiographic stenosis | Existing (clinically confirmed) | 13 clinical test features | 1980s referral patients, 4 sites | CC BY 4.0 | Small, missing values | **D** — different target, features and population | Tiny; selection bias; dated | Separate teaching experiment only (P3) | VERIFIED |
| Kaggle cardio 70k | Kaggle (S14) | ~70,000 (unverified) | Examination record | `cardio` | Unclear | 11 features | Unknown | Unknown | Known impossible values reported by users (not verified) | **E** — unknown provenance | Cannot audit | Not suitable | NOT VERIFIABLE |
| Framingham teaching | BioLINCC (S11) | 4,434 participants (secondary) | Participant / exam | Adjudicated CVD events with time | **Future** (longitudinal) | Measured clinical risk factors | Framingham, MA, 1950s–60s | Request; not for publication (secondary) | Anonymised by permutation | **D** — Task B experiment | Small, historical, permuted, not publishable | Future research (P3) | SECONDARY |
| NHANES + LMF | NCHS (S10) | NOT VERIFIED | Participant (exam) | Heart-disease death (time-to-event) | **Future** | Measured BP, labs | U.S. civilian non-institutionalised | Public-use | Perturbed cause/time in some records | **D** (Task B); **C** for Task A at most after harmonization | Mortality ≠ incident CHD; survival methods needed | Future research (P3) | Partially verified |
| NHIS + LMF | NCHS (S10) | NOT VERIFIED | Sample adult | Self-reported CHD (Task A) / death (Task B) | Both possible | Self-reported | U.S. | Public-use | Redesigns 1997, 2019 | **C** for Task A after harmonization; **D** for Task B | Different mode and wording from BRFSS | Optional external validation (P3) | Partially verified |
| UK Biobank | UK Biobank (S15) | ≈ 500,000 (secondary) | Participant | Linked incident CVD events | **Future** | Very rich | UK, aged 40–69, healthy-volunteer bias | Approved access + fee | High | **D** | Access approval, cost, time | Out of scope for a mini project | SECONDARY |

---

## 6. Target definition and title compatibility

### 6.1 Target (from S4 and S5, identical in 2023 and 2024)

`_MICHD` — "Calculated variable for respondents that have ever reported having coronary heart disease (chd) or myocardial infarction (mi)":

| Value | Meaning | Rule |
|---|---|---|
| 1 | Reported having MI or CHD | `CVDINFR4 = 1` **or** `CVDCRHD4 = 1` |
| 2 | Did not report having MI or CHD | `CVDINFR4 = 2` **and** `CVDCRHD4 = 2` |
| missing | Don't know, refused or missing on either item | `CVDINFR4` or `CVDCRHD4` in {7, 9, missing} |

`CVDINFR4` asks whether a health professional ever told the respondent they had a heart attack; `CVDCRHD4` asks about angina or coronary heart disease. Exact question wording must be copied from both years' codebooks in T-2.2.

| Property | Value |
|---|---|
| Type | Binary (modelled as 1 = reported, 0 = not reported) |
| Meaning | Existing / historical condition, **self-reported** ("ever told") |
| Clinically confirmed? | No |
| Misclassification | Yes — recall error, undiagnosed disease counted as negative, misunderstanding of terms |
| Observation period | Lifetime up to interview date |
| Leakage risk | Direct (the components `CVDINFR4`, `CVDCRHD4`) and indirect (cardiac-rehab items, post-diagnosis behaviour and care items) — see [04_DATA_ARCHITECTURE.md §6](04_DATA_ARCHITECTURE.md) |
| Same across 2023/2024? | Yes, identical derivation (VERIFIED) |

### 6.2 Title compatibility

The working title "Confidence-Aware Explainable Machine Learning for **Personalized Heart Disease Risk Assessment** and What-If Analysis" is **not compatible** with this target:
- "Risk assessment" implies a future event; `_MICHD` is an existing, self-reported condition.
- "Heart disease" is broader than CHD/MI (it would include heart failure, arrhythmia, valve disease).
- "Confidence-aware" suggests a single confidence score, which the brief forbids unless rigorously defined (see [06_RELIABILITY_AND_UNCERTAINTY.md](06_RELIABILITY_AND_UNCERTAINTY.md)).

**Proposed title (PROVISIONAL, open question OQ-01):**
*"HeartGuard: Reliability-Aware, Explainable Machine Learning for Estimating Self-Reported Coronary Heart Disease or Heart Attack, with What-If Analysis"*

**User-facing output wording:** "Estimated probability that a BRFSS respondent with a similar profile reported having been told they had coronary heart disease or a heart attack." Never "your risk of heart disease".

---

## 7. Record-count accounting

| Count | BRFSS 2023 | BRFSS 2024 | Pooled | Status |
|---|---|---|---|---|
| Total records in source files | 433,323 | 457,670 | **890,993** | VERIFIED (CDC pages) |
| Unique people | ≤ total; no cross-year person ID | ≤ total | Unknown; overlap across years is possible but unmeasurable | NOT VERIFIABLE (inherent) |
| Repeated observations within a year | Expected 0 (one interview per record) | Expected 0 | — | Verify key uniqueness (T-2.3) |
| Rows with missing target (`_MICHD` missing) | UNKNOWN | UNKNOWN | UNKNOWN | Measure in T-2.3 |
| Rows excluded by validation/cleaning | UNKNOWN | UNKNOWN | UNKNOWN | Measure in T-3.x |
| Rows retained for modelling | UNKNOWN | UNKNOWN | UNKNOWN | Report in data-quality report |
| Split sizes (train / validation / calibration / test) | — | — | 70 / 10 / 10 / 10 % of retained rows | Defined in [05_ML_METHODOLOGY.md](05_ML_METHODOLOGY.md) |

**Rules (non-negotiable):** never deduplicate on identical *feature values* (coarse categorical survey answers make identical rows normal — they are different people); never add Kaggle derivatives of the same survey; never oversample to inflate counts; report every count above in the data-quality report.

**Evidence from other studies** (secondary, for planning only): a 2015-BRFSS study reported 441,456 records falling to 332,008 after removing missing values; a 2022-derived Kaggle file reportedly falls to ≈ 246,000 rows with *complete cases*. **Complete-case analysis could therefore push the pooled count below 500,000.** HeartGuard will exclude only rows with a missing **target**, and handle missing **feature** values with documented imputation/"missing" categories inside the training pipeline, so that usable labelled rows stay as close to the raw total as is defensible.

---

## 8. Combination feasibility (BRFSS 2023 + 2024)

| Check | Finding | Result |
|---|---|---|
| Target equivalence | Identical `_MICHD` derivation in both years | ✅ VERIFIED |
| Feature equivalence | Annual-core items share variable names/wording; some calculated variables change suffix between years (e.g., heavy drinking `_RFDRHV9` in 2024 — the 2023 name must be checked). BP/cholesterol awareness exist only in 2023 | ⚠️ Harmonization map required (T-2.2) |
| Population | Same frame (U.S. adults with telephones); 2024 lacks Tennessee | ⚠️ Record as limitation; year indicator retained for analysis |
| Measurement / mode | Same CATI telephone interview | ✅ |
| Units / coding | Same coding conventions (7/9 don't know/refused); `_BMI5` stored ×100 | ✅ (verify in codebooks) |
| Collection period | Consecutive years | ✅ |
| Sampling / weights | Same design; CDC documents multi-year pooling by proportional weight adjustment: adjusted weight = `_LLCPWT(year) × n(year) / n(total)` (S8) | ✅ VERIFIED |
| Repeated persons | Not identifiable; independent annual samples | ⚠️ Inherent limitation, documented |
| Duplicates | Use `(_STATE, SEQNO, year)` key; never feature-value dedup | ✅ rule |
| License | Same publisher | ✅ (terms to confirm) |
| Distribution shift | Possible year effects (prevalence, removed 2024 items) | Measured by temporal check |
| Prevalence | UNKNOWN until profiling | Measure |

**Classification: B — compatible after harmonization**, using only features present with equivalent meaning in both years.

---

## 9. Strategy evaluation

| Strategy | For HeartGuard | Verdict |
|---|---|---|
| **A — one primary dataset** (BRFSS 2024 alone) | Simplest; 457,670 raw rows (< 500k); no BP/cholesterol | Viable fallback; misses size preference |
| **A′ — BRFSS 2023 alone** | 433,323 rows; richer features (BP, cholesterol awareness) | Used as **separate enriched experiment** (D) |
| **B — harmonized multi-source** (2023 + 2024) | 890,993 raw; same survey, same target; CDC-supported pooling | **Recommended development dataset** |
| **C — primary + external validation** | True external validation needs a *different* compatible source (e.g., NHIS) — costly harmonization. A **temporal** hold-out (train 2023 → test 2024) is cheap and informative | Temporal check **recommended (P1)**; NHIS external validation optional (P3) |
| **D — separate experiments** | Enriched BRFSS 2023 experiment; Task B on Framingham/NHANES as future research | Optional (P2/P3) |

---

## 10. Recommendation

| Item | Recommendation |
|---|---|
| **Primary** | Pooled BRFSS 2023 + 2024 public LLCP files; target `_MICHD`; harmonized common-core feature set (Strategy B). |
| **Generalization check** | Train on 2023 rows, evaluate on 2024 rows using the same pipeline (temporal check; P1). |
| **Alternative** | If harmonization fails Gate A/B: BRFSS 2024 alone (457,670 raw), stating the 500k preference as **unmet**. |
| **Optional experiments** | (P2) BRFSS 2023-only enriched model with `_RFHYPE6`/`_RFCHOL3`; (P3) NHIS Task A external validation; (P3) Framingham/NHANES Task B time-to-event study. |
| **Combination recommended?** | Only BRFSS years with each other. No Kaggle/UCI/cardio combinations. |
| **500k realistic?** | Raw: **yes (890,993, verified)**. Usable labelled: **likely but NOT VERIFIED**; decided at Gate A. If below 500k, the preference is recorded as unmet and no inflation is permitted. |
| **Why appropriate** | Official provenance, documented methodology, identical target across years, free access, large size, runs on a 16 GB laptop when columns are selected. |
| **Must verify before implementation (Gate A)** | (1) CDC data-use terms; (2) both codebooks: exact wording of `CVDINFR4`/`CVDCRHD4` and every candidate feature, with year-specific names; (3) record counts on download; (4) `_MICHD` missingness; (5) key uniqueness; (6) checksum of downloaded zips; (7) presence of `_LLCPWT`, `_STSTR`, `_PSU`. |
| **What could invalidate it** | Feature wording/coding differs between years; very high target missingness; CDC terms restricting use; large unexplained year shift; 2024 removals affecting candidate features. |

### Known limitations (to be shown in the app and the report)

1. Self-reported, lifetime diagnosis — not clinically confirmed; undiagnosed disease appears as negative.
2. Cross-sectional — associations, not causes; reverse causation (behaviour change after diagnosis) is likely.
3. U.S. telephone-survey population; Tennessee absent in 2024. **Applying the model to people outside the U.S. (including the project team's own context) is a population shift.**
4. Complex survey design — unweighted model metrics describe the *respondent sample*, not the U.S. population.
5. Public files suppress ages > 80 (top-coded) and detailed geography/race.


---

## 11. Revision 3 — Indian data strategy (current)

### 11.1 Requirement

The owner requires: Indian data only; blood pressure and cholesterol as inputs; a prediction of **future** heart-attack risk with the reasons behind it; What-If results in concrete numbers.

### 11.2 Findings

| Need | Indian / South-Asian source | Status |
|---|---|---|
| Future (10-year) heart-attack/stroke risk with BP and cholesterol | **WHO 2019 CVD risk model**, recalibrated to South Asia ([25](25_FUTURE_RISK_ENGINE.md)) | Published, CC BY 4.0, VERIFIED at summary level |
| Large Indian individual-level data to train our own ML models | **NFHS-5 (National Family Health Survey 2019–21, India)** | Counts SECONDARY; access via DHS Program registration |
| Public Indian cohort with follow-up of heart attacks (to train a future-prediction ML model) | None found. LASI Wave 1 (73,396 adults 45+) is a baseline; Wave 2 public release not confirmed | NOT FOUND |
| Indian dataset with measured cholesterol at scale, public | None found (NFHS-5 has no cholesterol; LASI blood-spot lipid variables unconfirmed) | NOT FOUND |

### 11.3 NFHS-5 candidate profile

| Attribute | Finding | Status |
|---|---|---|
| Publisher | International Institute for Population Sciences (IIPS), Mumbai, for the Ministry of Health & Family Welfare; distributed by The DHS Program | SECONDARY |
| Fieldwork | 2019–21 | SECONDARY |
| Size | 636,699 households; **724,115 women (15–49)**; **101,839 men (15–54)** → 825,954 individual interviews | Women/men counts match the file-level case counts (REC11 / MREC11) in the World Bank Microdata Library data dictionary, catalog 4482 (checked 2026-10-12); REC01 / MREC01 list 747,176 / 111,179 rows (likely including non-completed interviews, v015) — measured at Gate A |
| Sampling | Two-stage stratified cluster sample (villages / urban blocks); survey weights and cluster IDs provided | SECONDARY |
| Biomarkers | Blood pressure and random blood glucose measured (≈ 89 % of eligible women and 82 % of eligible men aged 15+); height and weight measured | SECONDARY |
| Target for ML | **Self-reported current heart disease**: women `s728e` "Currently has heart disease", men `sm627e` "Do you currently have Any heart disease?" (India-specific modules REC91 / MREC91). Follow-ups `s728eb` / `sm627eb` (sought treatment) are excluded as leakage | Variable names and labels VERIFIED in the public data dictionary (catalog 4482, 2026-10-12); codes confirmed from the delivered files at T-2.3 |
| Prevalence | ≈ 1 % among men 15–54 in one published analysis → strong class imbalance | SECONDARY |
| Cholesterol | Not collected | SECONDARY |
| Access | Free registration and project approval at dhsprogram.com (India Standard DHS 2019–21) — **owner action required (OQ-11)** | NOT YET VERIFIED |
| Unit of observation | Individual interview (woman or man) within a sampled household | SECONDARY |
| Limitation | Ages 15–54 only (women ≤ 49) — older adults, where heart disease is commoner, are not covered; self-report; cross-sectional | — |

### 11.4 Strategy (current, PROVISIONAL until Gate A)

1. **Future-risk engine (user's main result):** WHO 2019 lab model (SBP + total cholesterol), non-lab fallback (BMI) when cholesterol is unknown; South Asia calibration. Output: 10-year risk, heart age, contributions, What-If. No training by us; correctness verified against published charts (Gate R).
2. **ML models (academic core):** Logistic Regression, Random Forest and XGBoost trained on **NFHS-5 women + men** to classify **self-reported heart disease** from measured BP, random glucose, BMI, tobacco use (smoked and smokeless), alcohol, age, sex, diabetes/hypertension history and other listed conditions (final schema at Gate B). Shown as "What Indian survey data links with heart disease" (global explanations, data quality, model comparison) on the Model & Data page, and as a supporting card on Home.
3. **500,000 preference:** NFHS-5 raw individual interviews ≈ 825,954 (secondary) — **likely met at raw level**; usable labelled count measured at Gate A.
4. **BRFSS:** retired; not combined with NFHS-5 (different country, survey, questions).

### 11.5 What must be verified before implementation (Gate A′)

DHS approval and terms; exact heart-disease item wording/variable names in women's and men's recode files; BP/glucose variable names and protocols; record counts from files; weights/cluster variables; WHO coefficients, India's region and age range (Gate R).

## 12. Revision 4 — real follow-up data for P19 (T-19.1, checked 2026-12-18)

P19 needs people measured once and then followed for years, with the date and cause of death (D-57). This section records what the public sources give, under what terms, and what that means for the outcome.

### 12.1 NHANES with the public linked mortality files

| Item | Finding | Status |
|---|---|---|
| Cycles | Public-use linked mortality files exist for NHANES III and the ten continuous cycles 1999–2000 to 2017–2018. The download folder holds `NHANES_1999_2000_MORT_2019_PUBLIC.dat` … `NHANES_2017_2018_MORT_2019_PUBLIC.dat` and `NHANES_III_MORT_2019_PUBLIC.dat`, plus R, SAS and Stata read-in programs | VERIFIED (S18) |
| Not included | 2017–March 2020 pre-pandemic NHANES has no public file | VERIFIED (S10, S18) |
| Follow-up | To **31 December 2019** in the public files. NCHS has since linked deaths to 31 December 2022, but only in the restricted files (Research Data Center), which cannot be combined with the public files | VERIFIED (S10, S17) |
| Linking | `SEQN` joins the mortality file to the NHANES survey files | VERIFIED (S17) |
| Variables (13) | `ELIGSTAT` (1 eligible, 2 under 18, 3 ineligible), `MORTSTAT` (0 assumed alive, 1 assumed deceased), `UCOD_LEADING` (cause group), `DIABETES` and `HYPERTEN` (flags from multiple causes of death), `PERMTH_INT` and `PERMTH_EXM` (months of follow-up from interview or exam date; 0–374) | VERIFIED (S17) |
| Cause groups | 001 diseases of heart; 002 cancer; 003 chronic lower respiratory; 004 accidents; 005 cerebrovascular; 006 Alzheimer's; 007 diabetes; 008 influenza and pneumonia; 009 kidney; 010 all other | VERIFIED (S17) |
| Cause limit | **For NHANES 2015–2018 only codes 001, 002 and 010 are released.** Stroke deaths (005) in those cycles fall into 010 | VERIFIED (S17) |
| Perturbation | For some records, follow-up time or underlying cause was replaced with synthetic values. Vital status was not changed | VERIFIED (S10) |
| Missing cause | Some deceased records have no cause; they are found by `MORTSTAT = 1` with no cause code and must be handled on their own | VERIFIED (S17) |
| Resting pulse | `BPXPLS` (60-second pulse, ages 8+) is in the blood-pressure file through 2017–2018 (BPX_J). Earlier cycles: to be confirmed file by file at ingest (T-19.2) | 2017–2018 VERIFIED (S20) |
| Terms | Free download, no registration. NCHS Data User Agreement: statistical analysis only; no attempt to identify anyone; no linking to identifiable data; no re-identification research. Breach is a federal offence | VERIFIED (S19) |
| Citation | Cite NHANES cycles and "NCHS Public-Use Linked Mortality Files, 2019" as in the codebook header; NCHS publishes a citation list for linked data | VERIFIED (S17); list not read |

Other NHANES variables P19 needs (age, sex, systolic BP, total and HDL cholesterol, diabetes, smoking, BMI, survey design and weights) are in the standard demographic, exam, laboratory and questionnaire files. Their exact names change between cycles, so T-19.2 records each one from the cycle's own documentation and checks it with schema tests; none is assumed here.

### 12.2 OQ-18 answered: the outcome

- **Primary outcome: death from diseases of the heart (`UCOD_LEADING = 001`).** It is released for every cycle 1999–2018, so all ten cycles can be used.
- **Stroke cannot be the primary outcome:** cerebrovascular death (005) is hidden in "all other" for 2015–2018.
- **Sensitivity analyses:** (a) heart + stroke death (001 + 005) on 1999–2014 only; (b) all-cause death on all cycles, which is unaffected by cause perturbation.
- **Perturbation** is NCHS's own protection and cannot be undone. It adds noise to time and cause for some records; the report states this. Deaths with no cause code are counted as deaths from other causes in the main analysis and tested both ways.
- **Wording everywhere the result appears:** "risk of dying from heart disease", not "risk of a heart attack". Non-fatal heart attacks are not in these files.

### 12.3 Framingham

| Source | What it is | Usable for |
|---|---|---|
| BioLINCC teaching dataset | 4,434 participants, exams ≈ 1956–1968, 24 years of follow-up, events with times (MI, CVD, stroke, death). Free on request. BioLINCC: the teaching datasets are "completely unsuitable for publication purposes" because they were anonymised with statistical changes | Practice and teaching only; **not in the thesis results or the paper** (S11, S21) |
| Kaggle "Framingham heart study dataset" | 4,240 rows, 16 columns, target `TenYearCHD` (yes/no, no event times). Licence: **"Unknown"**. The page does not say where the data came from | Not usable as evidence: unknown licence and source, binary 10-year coronary outcome only (S22) |
| Full Framingham cohort (BioLINCC) | Real data with IRB approval and a data agreement | Out of reach for this project |

**Consequence:** D-57's "checked on Framingham (Kaggle)" cannot produce a publishable external check (D-60). The proposed replacement is **NHANES III (1988–1994)** from the same public mortality files: a different, earlier survey with up to about 30 years of follow-up and full cause codes. It is a temporal external check, not a different country. **Decided: D-63** (2026-12-18); OQ-21 closed.

### 12.4 Indian recalibration (T-19.4)

Method (D-64, built 2026-12-18): each person's cumulative hazard of heart-disease death is multiplied by the ratio of the published Indian rate to the US rate seen in the NHANES training split, for the same sex and 10-year age band (30–39 … 70–79). Risk-factor effects stay as learned from NHANES. NFHS-5 has no cholesterol, so risk-factor means are **not** re-centred to Indian levels; this is a stated limitation. The rates go in `configs/survival.yaml` (`india:` with source and year); until a published source is entered, no Indian number is produced.

### 12.5 What was built (T-19.2–T-19.5)

- `heartguard survival download` fetches 91 public files (NHANES 1999–2018 DEMO/BPX/BMX/DIQ/SMQ/MCQ/cholesterol XPT, NHANES III adult/exam/lab, 11 linked mortality files) into `data/raw/survival/` with SHA-256 in a manifest. Nothing from `data/` is committed (NCHS data use agreement).
- `heartguard survival prepare` harmonises, applies the population rules and writes `reports/survival/counts.md`. Run on 2026-12-18: 34,269 people in NHANES 1999–2018 (774 heart-disease deaths, median follow-up 9.4 years); 10,544 in NHANES III (1,196 heart-disease deaths).
- Training, evaluation, the NHANES III check, the Indian recalibration and the export are commands the owner runs (D-033); see `reports/survival/README.md`.


## 13. Revision 5 — ECG data for P20 (T-20.1, checked 2026-12-18)

P20 needs real, labelled single-lead ECG close to what the AD8232 kit records (one lead, 250 Hz, 30 s). Three public PhysioNet sets were chosen. All three are under the **Open Data Commons Attribution License v1.0** (read on each project page on 2026-12-18): free to use and share with attribution. The CC BY 3.0 text on the challenge page covers the papers, not the data.

### 13.1 The sets

| Set | Link | Recordings | Rate | Labels | Role |
|---|---|---|---|---|---|
| PhysioNet/CinC Challenge 2017, training set | https://physionet.org/content/challenge-2017/1.0.0/ | 8,528 AliveCor single-lead recordings, 9–61 s | 300 Hz | N 5,076 · A (AF) 758 · O (other rhythm) 2,415 · ~ (too noisy) 279 (`REFERENCE-v3.csv`) | Training, validation and test |
| MIT-BIH Arrhythmia Database | https://physionet.org/content/mitdb/1.0.0/ | 48 half-hour two-lead Holter records, 47 people | 360 Hz | Beat marks and rhythm notes by cardiologists | External check per person; R-peak detector check |
| MIT-BIH Atrial Fibrillation Database | https://physionet.org/content/afdb/1.0.0/ | 25 ten-hour two-lead records (23 with signals; 00735 and 03665 have none) | 250 Hz | Rhythm notes: (AFIB, (AFL, (J, (N | External AF check per person |

Citations: Clifford G.D. et al., "AF Classification from a Short Single Lead ECG Recording: the PhysioNet/Computing in Cardiology Challenge 2017", CinC 2017; Moody G.B., Mark R.G., "The impact of the MIT-BIH Arrhythmia Database", IEEE EMB Magazine 2001; Moody G.B., Mark R.G., "A new method for detecting atrial fibrillation using R-R intervals", Computers in Cardiology 1983; Goldberger A.L. et al., "PhysioBank, PhysioToolkit, and PhysioNet", Circulation 2000.

### 13.2 How the data is taken
- `heartguard ecg download` (the code is in `src/heartguard/ecg/sources.py`) fetches `training2017.zip` and `REFERENCE-v3.csv`, and `{record}.hea/.dat/.atr` for every record listed in `configs/ecg.yaml`, into `data/raw/ecg/{cinc2017,mitdb,afdb}/`.
- MIT-BIH files are checked against PhysioNet's own `SHA256SUMS.txt`; a damaged or partial file is fetched again (up to 3 tries). The SHA-256 of every file goes into `data/raw/ecg/manifest.json`.
- The zip is unpacked in place after a check that no path leaves the folder.
- Nothing under `data/` is committed. Only two 30-s CinC demo recordings go into the app, with attribution.
- Status 2026-12-18: all 215 files downloaded and checked (CinC zip 99,226,822 bytes, unpacked; MIT-BIH Arrhythmia 48 records; AF database 23 records); manifest written.

### 13.3 How the labels are used
- **CinC 2017:** the record label as given. Split 70/10/20 stratified by class with a fixed seed (5,969 / 853 / 1,706). The set has no person IDs, so one person's recordings may fall on both sides; this is a stated limitation and the reason the MIT-BIH checks are done per person.
- **MIT-BIH windows:** back-to-back 30-s windows lying wholly inside one rhythm note. "(N" → N, "(AFIB" → A, paced "(P" left out (the challenge has no paced rhythm), every other rhythm → O. There is no noise label. First channel only. MITDB channel names vary by record.
- **Formats read by our own code:** CinC `.mat` (int16, 1000 units/mV); WFDB format 212 (two 12-bit samples in 3 bytes); MIT annotation files (16-bit words; SKIP, NUM, SUB, CHN and AUX handled). No `wfdb` package is needed.

### 13.4 Fit to the AD8232 kit
The kit sends raw 12-bit ADC counts at 250 Hz for 30 s. The pipeline resamples the PhysioNet data to 250 Hz and scales every recording by its own median and MAD, so millivolts and ADC counts look the same. The AliveCor lead (two fingers) is close to the kit's chest or arm lead I; the MIT-BIH leads differ (MLII), which is why MIT-BIH is a check and not training data. Owner AD8232 recordings are used only for a sanity check (T-20.4).


### 13.5 Evaluation and remaining device checks

All 215 manifest hashes were rechecked. MITDB record 107 has no eligible rhythm windows. Records 201 and 202 share a source tape according to 202.hea and are grouped together. The [evaluation report](../reports/ecg/results.md) separates AF from the broader irregular flag and explains repeated windows. The model has no validation on physical AD8232 recordings yet.
