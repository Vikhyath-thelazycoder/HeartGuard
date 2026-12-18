# P19: commands for the real runs

Claude wrote and tested the code on made-up data only. The runs on real NHANES data are yours (D-033). Run them from the project folder, in this order. The raw and processed files stay in `data/` and are never committed (NCHS data use agreement).

Already done on 2026-12-18: `download` and `prepare` (see counts.md).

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

Fill `india:` in `configs/survival.yaml` with heart-disease death rates per 1,00,000 per year for men and women aged 30–39, 40–49, 50–59, 60–69 and 70–79, from a published source, and write the source and year. Claude does not fill these in. Then:

```
heartguard survival recalibrate
heartguard survival export
```

`export` writes `android/app/src/main/assets/survival_model.json` (commit it) and the API copy in `artifacts/`. Rebuild the app; the Risk screen then shows 1 to 10 years.

## What the files mean

| File | From | Committed? |
|---|---|---|
| counts.md | prepare | yes |
| counts.json, model_comparison_*.json, evaluation_*.json, external_*.json, india_*.json | prepare, train, evaluate, external, recalibrate | no (reports/**/*.json is ignored); the Model & Data page reads them through the local service |

Every number shown is a risk of **dying from heart disease**, learned from US adults. It is not the risk of a heart attack or stroke that a person survives.
