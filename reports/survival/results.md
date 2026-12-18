# P19 results: risk of dying from heart disease (NHANES)

Real runs of 2026-12-18 (run by Claude at the owner's request, D-65). Every number below is copied from the JSON reports in this folder, which the local service serves to the Model & Data page. Outcome: death from heart disease (NCHS `UCOD_LEADING` 001) within the horizon; deaths from other causes are a competing risk. It is not the risk of a heart attack or stroke that a person survives.

## With cholesterol (laboratory set)

Model `20261218-043821-heart_laboratory-cox`. Features: age, male, sbp, total_chol_mmol, hdl_mmol, diabetes, smoker, bmi, pulse. 30,741 people (3,528 incomplete rows dropped); split train 18,446, validation 3,074, calibration 3,071, test 6,150.

Validation split (model choice):

| Model | Integrated Brier | 10-y C-index | 10-y O/E |
|---|---|---|---|
| cox (selected) | 0.007662 | 0.7850 | 0.994 |
| discrete_xgboost | 0.007596 | 0.7819 | 1.020 |

Recalibrated on the calibration split: no.

Test split, read once: 6,150 people, 77 heart-disease deaths, 330 other deaths. 95 % bootstrap intervals.

| Horizon (years) | C-index | AUC | Observed / expected | Calibration slope |
|---|---|---|---|---|
| 1 | 0.859 (0.740–0.946) | 0.859 (0.740–0.946) | 2.017 (0.898–3.344) | 1.191 (0.593–1.985) |
| 1.5 | 0.878 (0.783–0.947) | 0.879 (0.784–0.947) | 1.394 (0.699–2.157) | 1.408 (0.819–2.175) |
| 2 | 0.836 (0.716–0.931) | 0.835 (0.711–0.931) | 1.135 (0.612–1.810) | 1.176 (0.638–1.971) |
| 3 | 0.793 (0.703–0.880) | 0.788 (0.695–0.876) | 1.155 (0.722–1.665) | 0.912 (0.557–1.444) |
| 5 | 0.829 (0.775–0.883) | 0.834 (0.784–0.884) | 1.160 (0.844–1.492) | 1.064 (0.824–1.353) |
| 7 | 0.815 (0.771–0.864) | 0.813 (0.768–0.860) | 1.120 (0.861–1.389) | 0.968 (0.769–1.237) |
| 10 | 0.815 (0.772–0.856) | 0.818 (0.770–0.859) | 0.980 (0.779–1.213) | 0.988 (0.790–1.214) |

NHANES III 1988–1994, external check, read once: 9,649 people, 286 heart-disease deaths, 809 other deaths. 95 % bootstrap intervals.

| Horizon (years) | C-index | AUC | Observed / expected | Calibration slope |
|---|---|---|---|---|
| 1 | 0.828 (0.733–0.908) | 0.828 (0.733–0.908) | 1.971 (1.071–3.105) | 0.903 (0.544–1.384) |
| 1.5 | 0.810 (0.733–0.864) | 0.811 (0.733–0.864) | 2.036 (1.366–2.667) | 0.853 (0.574–1.118) |
| 2 | 0.838 (0.782–0.878) | 0.839 (0.782–0.879) | 2.242 (1.689–2.891) | 0.977 (0.743–1.191) |
| 3 | 0.832 (0.791–0.871) | 0.833 (0.792–0.872) | 2.204 (1.765–2.687) | 0.955 (0.757–1.161) |
| 5 | 0.853 (0.824–0.875) | 0.855 (0.826–0.878) | 1.946 (1.631–2.278) | 1.069 (0.926–1.209) |
| 7 | 0.841 (0.814–0.862) | 0.844 (0.817–0.865) | 1.795 (1.521–2.041) | 1.031 (0.902–1.149) |
| 10 | 0.834 (0.817–0.851) | 0.840 (0.823–0.857) | 1.643 (1.449–1.805) | 1.026 (0.933–1.113) |

## Without a blood test (office set, used by the phone and API)

Model `20261218-043837-heart_office-cox`. Features: age, male, sbp, bmi, diabetes, smoker, pulse. 32,338 people (1,931 incomplete rows dropped); split train 19,403, validation 3,233, calibration 3,232, test 6,470.

Validation split (model choice):

| Model | Integrated Brier | 10-y C-index | 10-y O/E |
|---|---|---|---|
| cox (selected) | 0.006250 | 0.7728 | 1.050 |
| discrete_xgboost | 0.006278 | 0.7722 | 1.044 |

Recalibrated on the calibration split: yes (intercept 0.699, slope 1.216).

Test split, read once: 6,470 people, 82 heart-disease deaths, 363 other deaths. 95 % bootstrap intervals.

| Horizon (years) | C-index | AUC | Observed / expected | Calibration slope |
|---|---|---|---|---|
| 1 | 0.876 (0.775–0.948) | 0.876 (0.775–0.948) | 2.731 (1.087–4.241) | 1.079 (0.622–1.607) |
| 1.5 | 0.890 (0.817–0.949) | 0.891 (0.819–0.949) | 2.531 (1.139–3.836) | 1.235 (0.848–1.669) |
| 2 | 0.852 (0.778–0.939) | 0.851 (0.775–0.940) | 2.598 (1.501–3.855) | 1.054 (0.702–1.518) |
| 3 | 0.820 (0.736–0.901) | 0.816 (0.728–0.898) | 1.743 (1.077–2.415) | 0.899 (0.583–1.302) |
| 5 | 0.841 (0.785–0.903) | 0.847 (0.784–0.904) | 1.283 (0.863–1.657) | 1.087 (0.818–1.519) |
| 7 | 0.820 (0.768–0.869) | 0.817 (0.767–0.862) | 1.161 (0.879–1.474) | 0.924 (0.733–1.177) |
| 10 | 0.822 (0.778–0.864) | 0.826 (0.782–0.868) | 1.044 (0.838–1.280) | 0.992 (0.790–1.270) |

NHANES III 1988–1994, external check, read once: 10,167 people, 306 heart-disease deaths, 867 other deaths. 95 % bootstrap intervals.

| Horizon (years) | C-index | AUC | Observed / expected | Calibration slope |
|---|---|---|---|---|
| 1 | 0.839 (0.744–0.911) | 0.840 (0.744–0.911) | 2.927 (1.540–4.710) | 0.864 (0.490–1.251) |
| 1.5 | 0.829 (0.756–0.894) | 0.830 (0.756–0.894) | 3.654 (2.179–4.814) | 0.836 (0.578–1.147) |
| 2 | 0.849 (0.797–0.901) | 0.850 (0.798–0.902) | 4.051 (2.780–5.180) | 0.921 (0.725–1.151) |
| 3 | 0.846 (0.811–0.880) | 0.847 (0.813–0.881) | 3.339 (2.552–3.998) | 0.905 (0.763–1.067) |
| 5 | 0.863 (0.841–0.889) | 0.866 (0.844–0.892) | 2.388 (1.996–2.784) | 1.010 (0.893–1.179) |
| 7 | 0.848 (0.830–0.874) | 0.852 (0.832–0.878) | 1.956 (1.729–2.221) | 0.956 (0.869–1.108) |
| 10 | 0.842 (0.827–0.859) | 0.847 (0.832–0.864) | 1.706 (1.546–1.901) | 0.961 (0.883–1.075) |

## Indian level

Source: WHO Global Health Estimates 2023: Deaths by Cause, Age, Sex, by Country, 2000-2023 (Geneva, WHO, 2026), year 2019. Cumulative hazard scaled by the ratio of the Indian to the US heart-disease death rate from the same published source and cause definition, for the same sex and age band. Risk-factor effects are kept from the US model. NFHS-5 has no cholesterol, so risk-factor means are not re-centred; this is stated as a limitation.

| Sex | Age | India per 100,000 | US per 100,000 (same source) | Ratio |
|---|---|---|---|---|
| male | 30-39 | 78.2 | 34.1 | 2.2933 |
| male | 40-49 | 78.2 | 34.1 | 2.2933 |
| male | 50-59 | 331.7 | 160.9 | 2.0615 |
| male | 60-69 | 710.8 | 352.4 | 2.017 |
| male | 70-79 | 1961.5 | 1340.4 | 1.4634 |
| female | 30-39 | 36.8 | 14.2 | 2.5915 |
| female | 40-49 | 36.8 | 14.2 | 2.5915 |
| female | 50-59 | 191.3 | 63.6 | 3.0079 |
| female | 60-69 | 449.9 | 150.3 | 2.9933 |
| female | 70-79 | 1655.0 | 1069.7 | 1.5472 |

## What the numbers say

- Ranking is good and holds up on NHANES III: 10-year C-index about 0.81–0.84 on both.
- Calibration at 5–10 years is close on the test split (O/E near 1). At 1–2 years there are few deaths (wide intervals) and the model predicts too low; for the office set the recalibration, fitted on the calibration split, made this worse (O/E about 2.5–2.7 at 1–2 years).
- NHANES III has more heart-disease deaths than predicted at every horizon (O/E about 1.6–4). Heart-disease death rates in the US fell a lot after 1988–1994, so a model trained on 1999–2018 underpredicts the earlier survey. Ranking still transfers; level does not.
- The Indian level is a baseline shift only (WHO GHE rates, both countries from one source). Risk-factor effects are from US adults; NFHS-5 has no cholesterol, so Indian risk-factor means were not used.
- WHO age groups are wider than ours: 30–39 and 40–49 share WHO 30–49, and 70–79 uses WHO 70+.
