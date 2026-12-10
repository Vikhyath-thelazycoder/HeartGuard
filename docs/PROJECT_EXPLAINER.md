# HeartGuard — Project Explainer (for presenting to mentors)

Read this once and you can explain the whole project, slide by slide, and answer the usual questions.

---

## 1. The project in three sentences

**HeartGuard: Heart Attack and Stroke Risk Prediction with What-If Analysis using Machine Learning** is an educational website for Indian adults that estimates their chance of a heart attack or stroke in the next 10 years from simple information they already know (age, sex, blood pressure, smoking, diabetes, and BMI or cholesterol), shows their "heart age", explains which factors push the risk up or down, and lets them see how healthier choices (stop smoking, lower BP) would change it. The personal 10-year number comes from the WHO 2019 risk model recalibrated for South Asia, while our own machine-learning models are trained on 8.2 lakh real Indian survey records (NFHS-5) and on a 10 lakh-person simulated 10-year Indian cohort, because no real Indian 10-year follow-up dataset is publicly available. It is built with Python (pandas, scikit-learn, XGBoost, SHAP, FastAPI) and a JavaScript website with a 3D heart (Vite, Three.js), and it is an awareness tool, not a medical device or diagnosis.

---

## 2. What problem it solves

- Heart disease and stroke cause about **32 % of all deaths worldwide (17.9 million a year)** and about **28 % of deaths in India**.
- They build up over years from risk factors (BP, diabetes, smoking, cholesterol, weight). If people learn early that their risk is high, they can lower it.
- Doctors and WHO use the **10-year risk** to decide on prevention, but most Indians never get it calculated, and common risk tools were built on Western people.
- Existing ML projects (our 17 IEEE papers) mostly answer *"does this patient have heart disease now?"*, use small foreign datasets, need hospital tests (ECG, exercise test), report only accuracy, and give no safety guidance.

HeartGuard answers the prevention question instead: *"How likely am I to have a heart attack or stroke in the next 10 years, why, and what can I change?"*

---

## 3. How it works (the three parts)

| Part | What it is | What it gives | Shown where |
|---|---|---|---|
| **1. WHO 2019 South Asia risk engine** | Published WHO model (Lancet Global Health 2019), recalibrated for South Asia. Lab version (uses cholesterol) and non-lab version (uses BMI). | The user's personal **10-year risk %**, heart age, factor contributions, What-If | Home page (user result) |
| **2. ML on NFHS-5 (real Indian data)** | Logistic Regression, Random Forest, XGBoost trained on 8.2 lakh Indian survey adults | Which risk factors matter most for Indian adults; calibrated, explained model | Model & Data page |
| **3. ML on simulated 10-year Indian cohort** | 10 lakh simulated adults followed for 10 years; Cox, discrete-time logistic and XGBoost survival models | Shows how a true 10-year ML model is built and validated on Indian-like data; compared with WHO engine | Model & Data page (always labelled "simulated") |

**Why the user's number comes from WHO and not our ML:** a 10-year prediction needs people followed for 10 years. NFHS-5 is a one-time survey (it only knows if someone *has* heart disease *now*), so training on it and calling it "future risk" would be wrong. The WHO model was built from real follow-up cohorts, so it gives the honest personal future number. Our ML work shows what Indian data reveals, and the simulated cohort shows the 10-year ML method. The numbers are never mixed into one.

### User path (what happens when someone uses the website)
1. User enters age, sex, BP, smoking, diabetes, BMI or cholesterol.
2. Every input is checked (range, plausibility, age 40–74 for the WHO model). If something is outside the supported range, **no number is shown** (fail-closed).
3. WHO engine computes the 10-year risk.
4. Heart age, factor contributions and What-If are computed.
5. Result page in plain language, with emergency warning signs always visible.

### Model development path (offline)
1. NFHS-5 data + simulated cohort.
2. Cleaning, leakage audit, split into train / validation / calibration / test (70/10/10/10 %).
3. Train and compare LR, RF, XGBoost (and survival models on the cohort).
4. Calibrate, evaluate once on the test set, explain with SHAP.
5. Results shown on the Model & Data page.

---

## 4. The data

### 4.1 Real data: NFHS-5 (National Family Health Survey, 2019–21)
- **Who made it:** IIPS Mumbai and ICF for the Government of India; distributed by **The DHS Program** (dhsprogram.com). We got it through an **approved research request**. The raw data is never shared or committed to the repository.
- **Files used:**

| File | Records | Use |
|---|---:|---|
| Women | 7,24,115 | women aged 15–49 |
| Men | 1,01,839 | men aged 15–54 |
| Household members | 28,43,917 | men's height, weight and BMI (linked to all men) |

- **Target (what we predict):** the survey question *"Do you currently have heart disease?"* (yes/no). "Don't know" rows (4,039) were removed.
- **Usable records:** 8,25,954 − 4,039 = **8,21,915** (7,20,556 women, 1,01,359 men). **6,120 positives (0.745 %).**
- **11 features:** sex, age, systolic BP, diastolic BP, random glucose, BMI, smoking, smokeless tobacco, alcohol, diagnosed diabetes, diagnosed hypertension.
- **Cleaning:** survey "no answer" codes and impossible values become missing; diastolic ≥ systolic BP becomes missing; women's and men's questions are made to mean the same thing. Missing numbers are filled with the median plus a "was missing" flag.
- **Leakage audit:** no feature can reveal the answer (medication items removed; best single feature has AUC only 0.64; all preprocessing fitted on training rows only).

### 4.2 Simulated data: 10 lakh-person 10-year Indian cohort

**What it is:** 10,00,000 simulated Indian adults, aged 30–74, men : women 70 : 30, 65 % rural, followed for 10 years with visits at years 0, 1, 5 and 10. At each visit BP, cholesterol, glucose, BMI and habits are re-measured. It records the first heart attack or stroke (and when), death from other causes, and dropout.

**Why we had to create it:**
- To train a model that predicts the **next 10 years**, you need people who were **followed for 10 years**.
- **No such Indian dataset is publicly downloadable**: LASI Wave 2 is not released, CARRS and PURE data are not public. NFHS-5 is a one-time survey.
- Simulation is the standard scientific method to build and test a prediction pipeline before real follow-up data exist (Morris, White & Crowther 2019, ADEMP framework). Because we know the "true" risk of every simulated person, we can measure exactly how close the model gets to the truth, which is impossible with real data.

**How it was made realistic (not random numbers):** every value comes from a published Indian or South Asian study, and each one is recorded with its source in `configs/cohort_simulation.yaml`:
- BP and cholesterol by age and sex: NCD-RisC India and ICMR-INDIAB
- Diabetes: ICMR-INDIAB; new diabetes each year: CARRS
- Smoking: GATS-2 (19 % men, 2 % women)
- Effect of each risk factor on heart attack / stroke: INTERHEART and INTERSTROKE (Joshi et al. 2007 showed these effects are the same in South Asians)
- Heart attack + stroke rates: PURE South Asia (men 6.42, women 3.91 per 1,000 person-years)
- Deaths from other causes: India SRS life tables and the Million Death Study

**Proof that it is realistic (validation):** 63 checks pass, 10 explained, 0 fail. Example: simulated CVD rate 6.30 / 3.83 vs published 6.42 / 3.91; BP and cholesterol means within 1.8 % of NCD-RisC; smoking exactly 19 % / 2 %.

**Why 10 lakh (and not 10,000):**
1. **Enough events to learn from.** Only about 6 % of people have a heart attack or stroke in 10 years. With 10 lakh people we get tens of thousands of events; even the 1-lakh test set has **5,772 events**, so results are stable (C-index 0.777 with a narrow interval of 0.771–0.782).
2. **Reliable subgroup results.** We report results separately for men/women, rural/urban, age bands and later visits (year 1, year 5). Each subgroup still has thousands of events.
3. **Lesson from NFHS-5.** In NFHS-5 each 10 % split had only about **612 positives**, below our safety rule of 1,000, so we had to use cross-validation. 10 lakh avoids that problem.
4. **Same scale as the real data.** NFHS-5 has 8.2 lakh adults, so both pipelines run at national-survey scale.
5. **Cheap.** It generates on an ordinary laptop (8 GB RAM, no GPU).

**Why 70 % men:** a team decision. Men have more heart attacks and strokes, so more men gives more events to learn from. To avoid bias, every result is reported **separately for men and women**.

**Honesty rule:** wherever cohort results appear, they are labelled *"Simulated cohort (10 lakh people, parameters from published Indian studies)"*. They are never shown as a personal prediction and never claimed as evidence about real people.

---

## 5. Results (what we can say we achieved)

**WHO engine:** reproduces **all 2,100 cells** of the published WHO South Asia risk charts exactly.

**NFHS-5 ML model** (test set used only once: 82,192 people, 612 positives):
- Selected: **Logistic Regression** (XGBoost was only 0.96 % better in log loss; our rule chooses the simpler model if within 1 %).
- **ROC-AUC 0.727** (95 % CI 0.704–0.750); log loss 0.0401; **calibration error 0.0007** (very well calibrated: a predicted 2 % really means about 2 in 100).
- Tested on 9 Indian states held out completely: AUC 0.733 (no loss).
- Most important factors (SHAP): age, diagnosed hypertension, systolic BP, diagnosed diabetes, glucose.

**Simulated-cohort 10-year model** (test: 99,999 people, 5,772 events):
- Selected: **Cox model**. **C-index 0.777**, AUC at 10 years 0.781, observed/expected **1.006** (almost perfect calibration), average error vs true risk **1.0 percentage point**.
- On the same 77,773 people aged 40–74, the WHO engine got C-index 0.724 and under-predicted by about 11 % (normal when a score is moved to a new population).

**Software:** 276 Python tests + frontend tests; risk result in about 1 ms, ML explanation in about 11 ms (target was under 2 s).

---

## 6. Tech stack and why each was chosen

| Layer | Tool | Why we chose it |
|---|---|---|
| Language | **Python 3.11** | The standard language for ML and data science; all the libraries below are Python. |
| Data handling | **pandas, NumPy, SciPy, PyArrow (Parquet)** | Handle 8–10 lakh rows quickly in memory on a laptop; Parquet files are small and fast to load. |
| Data checks | **pandera** | Checks every column against rules (types, ranges) so bad data stops the pipeline instead of silently training a wrong model. |
| ML models | **scikit-learn** (Logistic Regression, Random Forest, calibration, cross-validation) | Reliable, well-tested, reproducible. Logistic Regression is easy to explain; Random Forest is the most-used model in the literature [1]. |
| ML models | **XGBoost** | The strongest model for table data in the papers we read [4], [5], [14], so we compared against the best. |
| 10-year models | **Cox and discrete-time survival models** (NumPy/SciPy, XGBoost) | Normal classifiers ignore *time*; survival models handle "when did the event happen", dropouts and death from other causes. |
| Explainability | **SHAP** | Gives an exact contribution of each factor for each person; used by papers [9]–[14], and we turn it into plain language. |
| Backend API | **FastAPI + Pydantic + Uvicorn** | Fast; written in Python so the models are used directly; Pydantic validates every input automatically (a safety requirement). |
| Frontend | **Vite, HTML/CSS/JavaScript** | Fast, light website; no heavy framework needed. |
| 3D and animation | **Three.js, GSAP, Lenis**, heart model made in **Blender** | Interactive 3D heart journey that teaches anatomy and keeps users engaged. |
| Charts | **Chart.js** | Calibration curves and SHAP bars on the Model & Data page. |
| Quality | **pytest, Vitest, ruff, mypy, pip-audit** | Automated tests, code style, type checks and security checks. |
| Hardware | Laptop, 8 GB RAM, **no GPU** | Models are for table data; no deep learning needed. |

**Why not deep learning?** The data is a table of 11 features, positives are rare, and we need explanations a person can understand. Papers that use deep learning report 99 % accuracy on tiny datasets, which is a sign of overfitting, not real performance.

**Why not Streamlit (used by paper [11])?** It limits design and safety control; we needed a custom website with input validation and a 3D experience.

**Why no database?** The site stores **no user data** at all (privacy by design). It runs locally.

---

## 7. The 17 IEEE papers we referred to (plus 2 data/model sources)

| # | Paper (IEEE, year) | What it did | Gap we noted / what we took |
|---|---|---|---|
| 1 | Prakoso et al., *Heart Disease Prediction Using ML: A Systematic Literature Review* (ICITACEE 2023) | Reviewed 32 papers | 25 of 32 used the small UCI dataset; Random Forest most used. Main problem = small data. |
| 2 | Enihe et al., *CVD Prediction Using ML Techniques: A Review* (SEB4SDG 2024) | Reviewed LR, DT, NB, ANN, SVM | Ensembles improve accuracy, but only accuracy is judged; no long-term risk. |
| 3 | Naveen et al., *Effective Heart Disease Prediction Framework using RF and LR* (ViTECoN 2023) | LR + RF, five train/test splits | Only yes/no output; no future risk or explanation. |
| 4 | Hari Karthik et al., *Heart Disease Prediction using XGBoost and RF* (ICMCSI 2024) | Compared XGBoost vs RF | XGBoost better; no explanation, calibration or deployment. |
| 5 | Dou et al., *Comparative Analysis of Multiple ML Algorithms* (ITOEC 2025) | 11 models on 2 datasets | Best model changes with dataset; LR praised for interpretability. Supports our "prefer simpler model" rule. |
| 6 | Chen & Wu, *Voting Ensemble Approach* (AVSS 2025) | Soft-voting of 6 models | Better accuracy but hard to explain; diagnosis only. |
| 7 | Roopini et al., *ML on Cleveland and Framingham Datasets* (NMITCON 2024) | 6 models on 2 datasets | 100 % accuracy = overfitting on small data. |
| 8 | Ashar et al., *Predicting Ten-Year CV Risk Using Framingham* (SCEECS 2026) | 10-year coronary risk, US data | One of only two 10-year papers; US data, no stroke, not for Indians. |
| 9 | Nowrin et al., *Forecast CVD Risk with Explainable AI* (QPAIN 2025) | 6 tree models + SHAP/LIME on Framingham | 10-year but accuracy-only, no calibration, US data. |
| 10 | Sethi et al., *XAI Approach to Heart Disease Prediction* (AIIoT 2024) | Classifier + XAI for doctors | Needs exercise-ECG values ordinary people don't have. |
| 11 | Madhusai et al., *XAI for Cardiovascular Health: SHAP Framework* (ICPCT 2025) | XGBoost + SHAP, Streamlit app | No input validation or calibration before showing risk. |
| 12 | Arif et al., *XAI for Heart Disease: SHAP and LIME* (QPAIN 2025) | 7 models on 1,026 records | 99.35 % accuracy on tiny data = optimistic. |
| 13 | Gadde & Chintala, *Risk Stratification using XAI* (ICISCN 2025) | Studied SHAP, LIME, LRP, Grad-CAM | Explanations stay technical, not actionable for patients. |
| 14 | Adetola et al., *AI for Heart Disease Risk Prediction* (DeSE 2025) | BRFSS, SMOTE, fairness checks, SHAP, Flask app | Good practice (train-only SMOTE, fairness) but US data, "has disease now" target. |
| 15 | Ashwath et al., *ML Powered Web Application* (SPIN 2024) | 5 models, public web app | No explanation, no What-If, no safety. |
| 16 | Dubey et al., *Web App for Early Warning* (ICSCC 2023) | RF, AdaBoost, GB, XGBoost web app | No 10-year horizon, explanation or emergency guidance. |
| 17 | Jesmin Mofi et al., *AI/ML in CV Risk Prediction: Comprehensive Review* (ICDSAAI 2025) | Review of validation and ethics | Says validated, population-specific models are still missing. |
| 18 | Kaptoge et al., *WHO CVD risk charts* (Lancet Global Health 2019) — *not IEEE* | The WHO 2019 model | The engine behind our 10-year number. |
| 19 | IIPS & ICF, *NFHS-5 2019–21 India* — *not IEEE* | National survey | Our real Indian dataset. |

### Six research gaps and how HeartGuard fills them

| Gap in the papers | What HeartGuard does |
|---|---|
| 1. Small, foreign datasets | 8.2 lakh real **Indian** records (NFHS-5) |
| 2. Diagnose "now", not future risk | **10-year** risk (WHO South Asia) + 10-year models on the cohort |
| 3. Need hospital test values | Only simple inputs most adults know |
| 4. Accuracy-only, over-optimistic | Calibration, log loss, held-out states, test set used once, confidence intervals |
| 5. Explanations only doctors understand | Plain-language factor explanation + **What-If** |
| 6. Unsafe web apps | Input validation, no number outside supported range, emergency signs, no data stored |

---

## 8. Slide-by-slide guide to the PPT (17 slides)

| Slide | Title | What to say |
|---|---|---|
| 1 | Title | Project name, team, guide. |
| 2 | Outline | Order of the talk. |
| 3 | Introduction (1) | CVD is the top killer (32 % world, 28 % India); risk builds over years; 10-year risk guides prevention; Western tools don't fit South Asians. |
| 4 | Introduction (2) | ML in heart prediction mostly says "disease now". HeartGuard: inputs, outputs (risk %, heart age, factors, What-If), approach (WHO + NFHS-5 + simulated cohort), scope (age 40–74, no hospital tests, no data stored, not a diagnosis). |
| 5–7 | Literature Survey (table: Index No, Paper Title, Conference, Methods, Research Gap; papers 1–6, 7–12, 13–17) | For each row: title, venue and year, method, gap (see table in Section 7). Tip: group them — reviews (1, 2, 17), model comparisons (3–7), 10-year papers (8, 9), explainable AI (10–14), web apps (15, 16). |
| 8 | Research Gap | The six gaps (Section 7). |
| 9 | Problem Statement | Build a calibrated, explained, safe 10-year heart attack + stroke risk system for Indian adults from simple inputs. |
| 10 | Objectives | O1: WHO South Asia 10-year engine + heart age, verified against WHO charts. O2: compare LR/RF/XGBoost/survival models on Indian data with leakage audit, calibration, single test. O3: safe web app with SHAP, What-If, plain language, emergency guidance. |
| 11 | Methodology – workflow (Figure 1) | Two paths: user path (input → checks → WHO engine → heart age/What-If → result) and offline model path (data → cleaning/split → train → calibrate/evaluate/SHAP → Model & Data page). |
| 12 | Methodology – data and models | NFHS-5 8.2 lakh records + 10 lakh simulated cohort; cleaning, median imputation, 70/10/10/10 split, leakage audit; WHO engine checked against every chart cell; models chosen by lowest log loss with 5-fold CV. |
| 13 | Methodology – evaluation, app, tools | Calibration; metrics (ROC-AUC, log loss, Brier, calibration error, C-index, O/E); SHAP and What-If; FastAPI + 3D web app with safety; tools. |
| 14 | Expected Outcomes | Working app, exact WHO engine, calibrated Indian ML models, 10-year cohort models vs WHO, risk-factor insights, safe design, reproducible pipeline. |
| 15–16 | References | 17 IEEE papers + WHO 2019 + NFHS-5. |
| 17 | Thank You | |

## 9. Synopsis guide (section by section)

| Section | Contents |
|---|---|
| Cover | VTU, BCI586 Mini Project, title, team, guide, SVIT 2026-27. |
| 1. Introduction | 1.1 Background (CVD burden, 10-year risk); 1.2 ML for heart disease (what papers do and miss); 1.3 Proposed system (inputs, outputs, three parts); 1.4 Scope (India, 40–74, no hospital tests, local, no data stored); 1.5 Limitations (educational only, cohort is simulated). |
| 2. Literature Survey | The same 17 IEEE papers in detail. |
| 3. Major Research Gap | The six gaps with paper numbers. |
| 4. Problem Statement | Same as slide 9. |
| 5. Tentative Objectives | Same three objectives. |
| 6. Methodology | 6.1 Workflow figure; 6.2 Data (NFHS-5 + simulated cohort); 6.3 Preprocessing; 6.4 WHO engine and heart age; 6.5 Models; 6.6 Calibration and evaluation; 6.7 SHAP and What-If; 6.8 Web app and safety; 6.9 Tools table. |
| 7. Expected Outcomes | Seven outcomes. |
| References | [1]–[19]. |

---

## 10. Questions mentors usually ask (with answers)

**Q: Is your accuracy only 0.73? Other papers get 99 %.**
A: Accuracy is meaningless here: only 0.75 % of people have heart disease, so saying "no" to everyone already gives 99.26 % accuracy. We use ROC-AUC, log loss and calibration instead. 99 % papers use a few hundred hospital records and usually overfit. Our AUC of 0.73 is on 8.2 lakh real Indians, tested once on unseen data and on 9 unseen states, and the probabilities are very well calibrated (error 0.0007).

**Q: Why use the WHO model instead of your own ML model for the user's result?**
A: Future risk needs 10-year follow-up data. NFHS-5 is a one-time survey, so our NFHS model can only describe current disease. The WHO model was built from real follow-up studies and recalibrated for South Asia, and we verified it against all 2,100 chart cells. Using it for the personal number is the honest choice.

**Q: Isn't simulated data fake?**
A: It is synthetic but not made up: every parameter comes from published Indian studies, and it matches 63 published targets. It is used to build and test the 10-year method, where we know the true answer for every person. It is clearly labelled as simulated and never used for anyone's personal result. When a real Indian cohort becomes available, the same pipeline can be re-run on it.

**Q: Why 10 lakh records?**
A: Only about 6 % have an event in 10 years. 10 lakh gives thousands of events in every split and subgroup (test set alone: 5,772), so results are stable; it matches NFHS-5's scale; and it runs on a laptop. (Details in Section 4.2.)

**Q: Why Logistic Regression and not XGBoost?**
A: We fixed a rule before training: pick the lowest log loss, but prefer the simpler model if within 1 %. XGBoost was only 0.96 % better, so LR was chosen. It is easier to explain, exact SHAP values, and was already well calibrated.

**Q: What is calibration?**
A: If the model says 10 % risk, about 10 out of 100 such people should actually have the event. Our models meet this (calibration error 0.0007; O/E 1.006 on the cohort).

**Q: What is SHAP?**
A: A method that splits a prediction into each factor's contribution, for example "high BP added 3 %, not smoking removed 1 %".

**Q: What is What-If?**
A: The user changes a factor (stop smoking, lower BP to 120) and sees the new 10-year risk. It is an estimate, not a guarantee.

**Q: What is heart age?**
A: The age of a person with healthy risk factors who would have the same 10-year risk as you.

**Q: How do you stop data leakage?**
A: No feature that reveals the answer (medicines removed), preprocessing fitted only on training data, best single feature AUC only 0.64, test set opened once. Seven automated leakage checks pass.

**Q: Why ages 40–74?**
A: That is the range the WHO model was built and validated for. Outside it, we show no number rather than a guess.

**Q: Is it safe for the public?**
A: It never diagnoses, always shows heart-attack and stroke warning signs, refuses to show a number for out-of-range inputs, and stores no personal data.

**Q: Where did you get NFHS-5?**
A: From The DHS Program after an approved research request. The data cannot be redistributed, so it is not in the repository.

**Q: Limitations?**
A: NFHS-5 heart disease is self-reported and covers only ages 15–54; it has no cholesterol; the cohort is simulated; a real Indian 10-year cohort is still needed for true external validation.
