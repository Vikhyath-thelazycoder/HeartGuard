# P19: commands for the real runs

All steps below were run on 2026-12-18 (D-65); the numbers are in results.md. Use these commands to repeat them from the project folder, in this order. The raw and processed files stay in `data/` and are never committed (NCHS data use agreement).

`download` and `prepare` come first (see counts.md).

## 1. Model with cholesterol (for the report and paper)

```
heartguard survival train --features laboratory
heartguard survival evaluate --features laboratory
heartguard survival external --features laboratory
```

`evaluate` reads the test split once, and `external` reads NHANES III once. Each refuses a second run unless you pass `--allow-reevaluation`, which the report must then mention.

## 2. Model without a blood test (what the phone and API use)

```
heartguard survival train --features office
heartguard survival evaluate --features office
heartguard survival external --features office
```

## 3. Indian level

`india:` in `configs/survival.yaml` holds heart-disease death rates per 1,00,000 per year for India and the USA from WHO Global Health Estimates, 2019 (D-65; how they were computed is in the comment there). Then:

```
heartguard survival recalibrate
heartguard survival export
```

`export` writes `android/app/src/main/assets/survival_model.json` (commit it) and the API copy in `artifacts/`. Rebuild the app; the Risk screen then shows 1 to 10 years.

## What the files mean

| File | From | Committed? |
|---|---|---|
| counts.md | prepare | yes |
| results.md | written from the JSON reports after the runs | yes |
| counts.json, model_comparison_*.json, evaluation_*.json, external_*.json, india_*.json | prepare, train, evaluate, external, recalibrate | no (reports/**/*.json is ignored); the Model & Data page reads them through the local service |

Every number shown is a risk of **dying from heart disease**, learned from US adults. It is not the risk of a heart attack or stroke that a person survives.
