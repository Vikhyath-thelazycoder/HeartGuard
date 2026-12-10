# 04 · Data Architecture

> **Authority:** data lifecycle, provenance, schema strategy, validation, cleaning, harmonization and leakage rules. Dataset facts come from [02_DATASET_RESEARCH.md](02_DATASET_RESEARCH.md); decisions from [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).
> **Status:** PROVISIONAL until Gate B.
>
> **⚠ Revision 3 (2026-10-11):** the dataset is now **NFHS-5 India** (D-28, [02 §11](02_DATASET_RESEARCH.md)). The lifecycle, provenance, validation, cleaning and leakage *rules* below apply unchanged; BRFSS-specific names have been replaced with NFHS-5 equivalents where known, and exact NFHS-5 variable codes are filled in at T-2.2 (marked *(verify)*).

---

## 1. Plain-language overview

Data moves through fixed stages. Each stage reads only the stage before it, writes its own outputs, and records what it did. Nothing is changed silently: if a check fails, the pipeline stops and says why. The original CDC files are never edited.

```mermaid
flowchart LR
  SRC[DHS Program download<br/>NFHS-5 women IR + men MR<br/>+ household/biomarker files] -->|checksum + manifest| RAW[(data/raw)]
  RAW -->|column extract<br/>chunked read| INT[(data/interim<br/>per-year Parquet)]
  INT -->|raw-code schema check| V1{Validation gate 1}
  V1 -->|pass| HARM[Harmonize + clean<br/>code maps, missing codes]
  V1 -->|fail| STOP1[Stop + report]
  HARM -->|clean schema check| V2{Validation gate 2}
  V2 -->|pass| LEAK[Leakage audit]
  V2 -->|fail| STOP2[Stop + report]
  LEAK -->|pass| PROC[(data/processed<br/>model_frame.parquet<br/>split_assignments.parquet)]
  LEAK -->|fail| STOP3[Stop + report]
  PROC --> REP[reports/data_quality]
```

## 2. Data stages and directory layout

| Stage | Path | Contents | Written by | Git |
|---|---|---|---|---|
| RAW | `data/raw/nfhs5/<file_type>/` | Original zips exactly as downloaded + `SOURCE.json` (URL, retrieval date, SHA-256, size) | `heartguard data fetch` (or manual download + `heartguard data register`) | **Ignored** |
| INTERIM | `data/interim/nfhs5_<women|men>_extract.parquet` | Selected columns only, raw DHS codes, plus `respondent_file` (women/men) | `data.ingestion` | Ignored |
| PROCESSED | `data/processed/model_frame.parquet`, `data/processed/split_assignments.parquet` | Harmonized, cleaned features + target + record key + split label | `data.harmonization`, `data.cleaning`, `data.splitting` | Ignored |
| ARTIFACTS | `artifacts/models/<model_version>/` | Fitted pipeline, calibrator, manifest, reference distribution, SHAP background | `models.*` | Ignored (manifest examples documented only) |
| REPORTS | `reports/data_quality/`, `reports/experiments/`, `reports/final_evaluation/` | JSON (machine) + Markdown/HTML (human) reports | report builders | Small Markdown summaries **may** be committed; data extracts never |

`data/README.md` (created in T-1.2) explains how to obtain the files; the repository never contains survey data.

## 3. Provenance record

Each source gets `data/raw/<dataset>/<source_id>/SOURCE.json` (contract `heartguard.contracts.manifests.SourceRecord`), each interim extract gets `data/interim/<dataset>_<respondent_file>_extract.json` (`ExtractManifest`: measured rows vs published count, key uniqueness, target code counts, interview-result counts, peak memory, output SHA-256), and the processed dataset gets `data/processed/DATASET_MANIFEST.json`. Implemented fields as of T-2.3:

| Field | Example / rule |
|---|---|
| `source_name` | "NFHS-5 India 2019–21, women's recode (IR)" |
| `publisher` | "IIPS / MoHFW, distributed by The DHS Program" |
| `source_url` | From `configs/dataset_sources.yaml` |
| `data_year` / `release` | 2019–21 / DHS release date recorded at download |
| `retrieved_at` | ISO-8601 timestamp |
| `license_terms` | Text/URL recorded at T-2.1 (OQ-03) |
| `original_filename`, `format`, `bytes`, `sha256` | Computed on download |
| `expected_record_count` | From the NFHS-5 report / DHS file documentation (≈ 724,115 women, 101,839 men — secondary) — validation fails on unexplained mismatch |
| `target_definition` | Self-reported heart disease item (NFHS-5 women/men questionnaires), exact rule at T-2.2 ([02 §11](02_DATASET_RESEARCH.md)) |
| `feature_definitions` | Pointer to `configs/feature_schema.yaml` version |
| `row_counts` | raw, target-missing, excluded (by reason), retained |
| `transformations` | Ordered list with config hash |
| `known_limitations` | From [02 §10](02_DATASET_RESEARCH.md) |
| `dataset_version` | `nfhs5-v<schema_version>-<short hash>` |

## 4. Reading the files on a 16 GB machine

- Read the DHS Stata files with `pandas.read_stata(..., columns=[...], iterator=True)` (or SAS/flat equivalents), keep only the columns listed in `configs/feature_schema.yaml` (features, target item, survey weight `v005`/`mv005`, cluster `v001`/`mv001`, strata, household and line identifiers — names *(verify)*), downcast codes, and append chunks to Parquet.
- Expected processed size: < 1 M rows × ~ 25 columns → well under 1 GB in memory (estimate; benchmark in T-2.3 and record peak RSS).
- Never load all 345 columns of both years at once.

## 5. Feature schema strategy

The **final** schema is produced in T-3.2 from the codebooks and profiling results and stored as `configs/feature_schema.yaml` (versioned). Each entry records: canonical name, source variable per year, question text, type, allowed codes/range, missing codes, user-facing label, unit, actionable flag, What-If mode, and inclusion rationale.

### 5.1 Candidate features — schema v0 (T-2.2, 2026-10-12)

The authoritative list is `configs/feature_schema.yaml` (v0, draft). Variable names and labels were read from the public NFHS-5 data dictionary (World Bank Microdata Library, catalog 4482); ingestion fails clearly if any is absent from the delivered DHS files.

| Canonical name(s) | Women (IR) | Men (MR) | Notes |
|---|---|---|---|
| `heart_disease_current` (target) | `s728e` | `sm627e` | "Currently has heart disease" |
| `age_years` | `v012` | `mv012` | Women 15–49, men 15–54 |
| `sex` | from file | from file | `respondent_file` column added at extraction |
| `systolic_bp_1..3`, `diastolic_bp_1..3` | `sb18s/d`, `sb25s/d`, `sb29s/d` | `smb18s/d`, `smb25s/d`, `smb29s/d` | Three measured readings; mean derived in P3 |
| `random_glucose` | `sb74` | `smb74` | Random (non-fasting) |
| `weight_kg`, `height_cm`, `bmi` | `v437`, `v438`, `v445` | **not located** | Men's anthropometry not in MREC01/MREC91 pages; find in delivered files (possibly household PR file) |
| `smokes_cigarettes`, `smokes_bidis` | `v463a`, `s708` | `sm604`, `sm607` | |
| `uses_khaini`, `uses_paan_with_tobacco`, `uses_gutkha` | `v463k`, `v463l`, `v463j` | `sm611e`, `sm611f`, not located | |
| `drinks_alcohol` | `s720` | `sm619` | |
| `has_diabetes`, `has_hypertension` | `s728a`, `s728b` | `sm627a`, `sm627b` | |
| `told_high_bp`, `told_high_glucose` | `sb20`, `sb56` | `smb20`, `smb56` | |
| `has_chronic_respiratory`, `has_thyroid_disorder`, `has_cancer`, `has_kidney_disease` | `s728c/d/f/g` | `sm627c/d/f/g` | Other listed conditions; inclusion decided at Gate B |
| `residence`, `state`, `education_level`, `wealth_index` | `v025`, `v024`, `v106`*, `v190`* | `mv025`, `mv024`, `mv106`*, `mv190`* | Analysis role; feature use at Gate B (OQ-05). *standard DHS name, not seen in the public pages |

**Analysis-only columns (never model inputs):** survey weights, cluster and strata IDs, household/line IDs, state/district, interview date.

### 5.2 Excluded variables and why

| Variable group | Reason |
|---|---|
| Target item and any follow-up questions asked only of people reporting heart disease | Target and post-outcome information (direct leakage) |
| Cardiac-rehabilitation or other questions asked only after a heart diagnosis | Post-outcome information |
| Self-rated health / recent illness items (if present) | Reverse causation |
| Current medication / treatment items | Consequence of diagnosis; also must never drive medication messaging |
| Survey design / admin (weights, cluster/strata, household/line IDs, interviewer, dates) | Identifiers and process variables (identifier leakage) |
| State/district | Site effects; app does not ask location in v1 |
| Race/ethnicity | Fairness and proxy concerns; kept for subgroup audit (OQ-05) |

## 6. Leakage review

**Plain language:** leakage means the model sees information it would not legitimately have, or information that only exists *because* of the outcome. It makes evaluation look better than real performance.

| Check | Type | Rule |
|---|---|---|
| L1 Target in features | Automated (blocking) | No feature maps to the heart-disease item or its follow-ups |
| L2 Identifier / admin columns in features | Automated (blocking) | Feature list ∩ analysis-only list = ∅ |
| L3 Single-feature predictive power | Automated (warning → manual review) | Any single feature with validation ROC-AUC ≥ 0.90 is flagged |
| L4 Post-diagnosis items | Manual (blocking for Gate B) | Codebook skip logic reviewed: no feature asked conditionally on a heart diagnosis |
| L5 Preprocessing before split | Automated test | All learned transformers live inside the sklearn `Pipeline` and are fitted on train only |
| L6 Test-set usage | Automated test + audit log | Test indices are read only by `models.evaluate.final_evaluation`, which refuses a second run for the same model version unless `--allow-reevaluation` is recorded in the report |
| L7 Reverse-causation register | Manual | Each behavioural feature has a documented note in the model card |

Outputs: `reports/data_quality/leakage_audit.json` + manual checklist in the data-quality report, signed off at Gate B.

## 7. Validation (Pandera)

| Schema | Applied to | Checks |
|---|---|---|
| `RawExtractSchema` | Interim per-year extract | Required columns present; no unexpected columns; dtypes numeric; codes within codebook sets (incl. 7/9 codes); row count equals `expected_record_count`; key uniqueness |
| `HarmonizedSchema` | After cleaning | Canonical names; categorical domains; `bmi` in [12, 100); target ∈ {0,1}; no target nulls; `respondent_file` ∈ {women, men} |
| `ModelFrameSchema` | Processed frame | Features exactly match `feature_schema.yaml` order/types; analysis-only columns separated; split labels ∈ {train, validation, calibration, test} |

Additional checks: missing-value rate per feature (warn > 20 %, fail > 60 % unless the schema marks the feature as expected-sparse); constant features (fail); unexplained row-count changes (every exclusion must have a reason code; totals must reconcile); year-wise distribution comparison (report).

**Large-exclusion guard:** if any single rule excludes > 5 % of rows, the pipeline stops and requires the rule to be acknowledged in config (`acknowledged_exclusions`).

## 8. Cleaning and harmonization rules

| Topic | Rule | Rationale |
|---|---|---|
| Missing/refused codes | Map documented 7/77/777 and 9/99/999 codes to `NaN` per variable (exact codes from codebook) | They are not real values |
| Target | Heart disease yes → 1, no → 0, don't know/missing → excluded with reason `target_missing` | Only labelled rows can train/evaluate |
| Missing feature values | Kept as missing; handled inside the pipeline (categorical → explicit "Not reported" level; numeric → median imputation + missing indicator) | Avoids complete-case loss and keeps train/inference identical (the form offers "Prefer not to say" for optional fields) |
| Duplicates | Duplicate **record keys** → fail; identical feature rows → **kept** | Identical answers ≠ same person |
| BMI / BP / glucose | Apply DHS documented scaling and flag codes; physiologically impossible values set to missing with reason codes | Documented ranges, not "outlier removal" |
| Outliers | No statistical outlier removal. Values are either valid per codebook, impossible (→ missing with reason), or unusual but valid (kept, profiled) | Unusual ≠ wrong |
| Category normalization | Map codes to canonical labels via `configs/feature_schema.yaml` per year | Single source of mapping |
| Year harmonization | Per-year variable-name map (e.g., suffix changes) in the schema; features missing in either year are excluded from the pooled model | Avoids structural missingness by year |
| Units | Only BMI requires scaling | — |

## 9. Data-quality report (FR-DQ-01)

Generated by `heartguard report data-quality` into `reports/data_quality/<dataset_version>/` as `data_quality.json` + `data_quality.md`. Contents: provenance; counts table ([02 §7](02_DATASET_RESEARCH.md)); per-year and pooled column count, dtypes, missingness (n, %), unexpected codes, constant features, target distribution (unweighted and weighted), BMI distribution summary, exclusions by reason, leakage audit results, year comparison, limitations. The Model & Data page renders this file (via `GET /api/reports/data-quality`); it never recomputes from raw data.

## 10. Reproducibility

Recorded in `DATASET_MANIFEST.json` and each model manifest: source checksums, cleaning config hash, feature-schema version, split seed and method, split counts per label × year × target, library versions (`pip freeze` subset), git commit. See [20_REPRODUCIBILITY_AND_MLOPS.md](20_REPRODUCIBILITY_AND_MLOPS.md).
