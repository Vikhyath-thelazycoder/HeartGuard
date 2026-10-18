# Benchmarks (T-10.2)

Machine: macOS-26.7.1-arm64-arm-64bit · arm · Python 3.11.17
Model: 20261017-195729-logistic-regression · first load 0.01 s

## API latency (100 requests each, demo profiles, model already loaded)

| Endpoint | Median s | p95 s | Max s | Outcomes |
|---|---|---|---|---|
| `/api/risk` | 0.001 | 0.0011 | 0.0014 | 200: 100 |
| `/api/assess` | 0.0115 | 0.012 | 0.0273 | 200 withheld: 34, 200 ok: 66 |
| `/api/assess/scenario` | 0.0155 | 0.0158 | 0.0162 | 200 ok: 100 |

`/api/assess` includes validation, reliability checks, inference and the SHAP explanation; answers outside the survey data are withheld before inference.

## Pipeline stages (as recorded when they ran)

| Stage | Rows | Seconds | Peak RSS GB |
|---|---|---|---|
| extract nfhs5_household_pr | 2843917 | 61.939 | 0.60 |
| extract nfhs5_men_mr | 101839 | 1.493 | 0.21 |
| extract nfhs5_women_ir | 724115 | 17.718 | 0.59 |
| train logistic_regression (run 20261017T195346Z) | 657532 | 7.57 | 1.93 |
| train random_forest (run 20261017T195346Z) | 657532 | 77.76 | 2.27 |
| train xgboost (run 20261017T195346Z) | 657532 | 81.46 | 2.27 |

Peak RSS overall: 2.27 GB

## Checks

- PASS — NFR-PERF-02 median <= 2 s (every endpoint)
- PASS — NFR-RES-01 peak RSS < 12 GB
