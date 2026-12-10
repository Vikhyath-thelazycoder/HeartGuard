# 20 · Reproducibility and MLOps

> **Authority:** dataset/artifact versioning, experiment records, model metadata, seeds and environment capture. Lightweight by design: files + git, optional MLflow later.

---

## 1. Reproducibility goal

Another student with the same NFHS-5 files (obtained under their own DHS approval), the same commit and the same `requirements.txt` can regenerate the processed data, the experiment table, the selected model and the final evaluation report, and the checksums/metrics match (bit-identical where libraries guarantee determinism; otherwise within documented tolerance).

## 2. What is versioned and where

| Item | Mechanism (as implemented) |
|---|---|
| Code, configs, docs | Git commits |
| Raw data | SHA-256 pinned in `configs/dataset_sources.yaml`; per-source record `data/raw/nfhs5/<source_id>/SOURCE.json` (`heartguard data register`) |
| Extracts | `data/interim/<stem>.parquet` + `<stem>.json` manifest (output hash, row count, count check, peak RSS, seconds) |
| Processed dataset | `data/processed/model_frame.parquet`; `cleaning_manifest.json` holds input hashes, exclusions with reasons and `output_sha256` |
| Split | `split_id` = content hash of the assignment table; `data/processed/split_manifest.json` (seed, fractions, held-out states, model-frame hash) |
| Experiments | `reports/experiments/<run_id>/<candidate>.json` (search, best params, CV metrics, fold scores, duration, peak RSS, environment) + `model_comparison.json` |
| Selection | `selected_model` frozen in `configs/model_config.yaml` by `heartguard train select`; `heartguard train verify` re-scores it |
| Models | `artifacts/models/<model_version>/manifest.json` + SHA-256 of every artifact, verified before `joblib.load`; `artifacts/models/ACTIVE` |
| Final evaluation | `reports/final_evaluation/<model_version>/` (`evaluation.json`, `calibration.json`, `shap_global.json`, `evaluation_log.json`, `model_card.md`) |
| Benchmarks | `reports/benchmarks/` (`tools/benchmarks/benchmark.py`) |
| Reproducibility | `reports/reproducibility/baseline.json`, `result.md` (`tools/reproducibility/check.py`) |

## 3. Model manifest fields

`schema_version`, `model_version`, `created_at`, `git_commit`, `dataset_version`, `split_id`, `model_frame_sha256`, `feature_schema_version`, `feature_names_in`, `feature_names_out`, `algorithm`, `hyperparameters`, `tuning_summary`, `calibration` (method, fitted on, rows, ECE before/after, CV comparison of none/sigmoid/isotonic), `thresholds` (T_youden, T_sens80), `training_rows`, `training_duration_s`, `random_seed`, `artifact_hashes`, `reference_profile_hash`, `final_evaluation_ref`, `library_versions`.

## 4. Seeds and determinism

- One `random_seed` in `model_config.yaml`, propagated to numpy, scikit-learn (`random_state`), XGBoost (`random_state`, `nthread` recorded), splitting, subsampling, bootstrap and SHAP sampling.
- Multi-threaded tree training can introduce tiny nondeterminism; tests compare predictions within 1e-6 and the report notes thread count.

## 5. Promotion workflow (commands)

```bash
heartguard data register --source <id> --file <zip>   # once per source (women IR, men MR, household PR)
heartguard data extract && heartguard data clean && heartguard report data-quality
heartguard data split
heartguard train run && heartguard train select && heartguard train verify
heartguard model build
heartguard evaluate final          # once; makes the model ACTIVE
heartguard report model-card
```

Steps:

1. Train candidates on identical CV folds of train + validation (D-046) → experiment records.
2. Select by CV log loss with the 1 % simpler-model tie-break → freeze in `model_config.yaml`; `train verify` re-scores it.
3. `model build`: refit on train + validation, choose none/sigmoid/isotonic by CV inside the calibration split, thresholds from development rows, reference profile + SHAP background, write the model directory + manifest, verify hashes.
4. `evaluate final` (once; refuses a second run without `--allow-reevaluation`, which is recorded) → test-split report, held-out-states refit check → writes `artifacts/models/ACTIVE`.
5. `report model-card` generates the model card from the reports ([21](21_MODEL_CARD_TEMPLATE.md)).

## 6. Optional MLflow integration (P3)

Local file store (`mlruns/`, gitignored) logging the same params/metrics/artifacts as the JSON records. JSON records remain the source of truth for the app, so MLflow can be removed without breaking anything.

## 7. Drift and "monitoring" (descriptive only)

Because no outcome feedback exists, HeartGuard only reports **descriptive** shift: women vs men and regional feature distributions (population stability index or simple proportion differences per category) and the temporal-check metrics. It does not claim live monitoring (Model & Data page, D-25).

## 8. Reproducibility check (NFR-REP-01, T-10.7)

1. In the working copy: `.venv/bin/python tools/reproducibility/check.py snapshot` → `reports/reproducibility/baseline.json` (hashes, ids, counts and metrics only; gitignored, copy it across by hand).
2. Clean clone of the same commit, same `requirements.txt`, same three DHS zips: set up as in the README and run the §5 commands.
3. In the clone: `.venv/bin/python tools/reproducibility/check.py compare --baseline <path to baseline.json>` → `reports/reproducibility/result.md`. Pass = hashes, split id and counts identical, metrics within 1e-6.
