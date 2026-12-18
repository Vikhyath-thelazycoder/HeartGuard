# P19 data: who is in the model (T-19.2)

Written by `heartguard survival prepare`. Public NHANES files and NCHS public-use linked
mortality files, follow-up to 2019-12-31. Counts only; no person-level
data is stored in this repository (NCHS data use agreement).

## NHANES 1999-2018 (model data)

| Step | People left |
|---|---:|
| In the survey files | 101,316 |
| Examined (exam weight above zero) | 96,766 |
| Age 30-79 | 39,566 |
| Eligible for mortality linkage | 39,471 |
| Follow-up time known | 39,471 |
| Not pregnant at the exam | 38,927 |
| Heart disease / stroke history answered | 38,733 |
| No prior heart disease or stroke | 34,269 |

- Deaths: 3,884; heart disease (UCOD 001): 774; stroke (005): 186; no released cause: 1.
- Median follow-up: 9.4 years.
- Complete rows per feature set: laboratory 30,741, office 32,338.
- Values outside plausible ranges set to missing: total_chol_mmol 1, hdl_mmol 3, bmi 7, pulse 1.

| Feature | Missing | Survey-weighted mean |
|---|---:|---:|
| age | 0.0% | 49.592 |
| male | 0.0% | 0.478 |
| sbp | 4.5% | 123.268 |
| total_chol_mmol | 5.6% | 5.226 |
| hdl_mmol | 5.6% | 1.386 |
| diabetes | 0.0% | 0.084 |
| smoker | 0.1% | 0.21 |
| bmi | 1.5% | 29.034 |
| pulse | 3.9% | 72.308 |

## NHANES III 1988-1994 (external check)

| Step | People left |
|---|---:|
| In the survey files | 18,162 |
| Examined (exam weight above zero) | 17,705 |
| Age 30-79 | 11,823 |
| Eligible for mortality linkage | 11,815 |
| Follow-up time known | 11,815 |
| Not pregnant at the exam | 11,726 |
| Heart disease / stroke history answered | 11,573 |
| No prior heart disease or stroke | 10,544 |

- Deaths: 4,654; heart disease (UCOD 001): 1,196; stroke (005): 279; no released cause: 3.
- Median follow-up: 26.2 years.
- Complete rows per feature set: laboratory 9,649, office 10,167.
- Values outside plausible ranges set to missing: hdl_mmol 1, bmi 1.

| Feature | Missing | Survey-weighted mean |
|---|---:|---:|
| age | 0.0% | 48.06 |
| male | 0.0% | 0.473 |
| sbp | 0.2% | 123.567 |
| total_chol_mmol | 4.7% | 5.415 |
| hdl_mmol | 5.3% | 1.31 |
| diabetes | 0.1% | 0.054 |
| smoker | 0.0% | 0.273 |
| bmi | 0.2% | 26.971 |
| pulse | 3.3% | 74.588 |
