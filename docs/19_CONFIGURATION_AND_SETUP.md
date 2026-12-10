# 19 · Configuration and Setup

> **Status:** Python environment verified at T-1.1 (2026-10-11) — versions in §8. Data, training and website commands (§5) are still PLANNED.

---

## 1. Prerequisites (reference machine)

- macOS on Apple Silicon, ~16 GB RAM, ≥ 20 GB free disk (raw zips ~ 110 MB; interim/processed Parquet and artifacts expected to be a few GB at most — benchmark in T-2.3).
- Python **3.11** (D-20) — `brew install python@3.11` (3.11.17 verified; all wheels are native arm64).
- Node.js LTS (for the Vite website, D-25) — v22.14.0 / npm 10.9.2 present on the reference machine; frontend packages are pinned in P9.
- Git.
- **OpenMP runtime is required** for XGBoost on macOS: `brew install libomp` (23.1.3 verified). Without it `import xgboost` fails with `Library not loaded: @rpath/libomp.dylib` (confirmed at T-1.1).

## 2. Virtual environment

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
pip install -e . --no-deps  # installs the heartguard package; dependencies come from the locks
```

## 3. Environment variables (`.env.example`, no secrets)

```dotenv
# Copy to .env (gitignored). No secrets are required in v1.
HEARTGUARD_ENV=development          # development | demo
HEARTGUARD_LOG_LEVEL=INFO
HEARTGUARD_ARTIFACT_DIR=artifacts
HEARTGUARD_DATA_DIR=data
HEARTGUARD_REPORTS_DIR=reports
```

## 4. Configuration files (examples; final values set in implementation)

`configs/dataset_sources.yaml`
```yaml
schema_version: 1
sources:
  - id: nfhs5_women_ir
    publisher: IIPS / MoHFW via The DHS Program
    landing_page: https://dhsprogram.com/   # India Standard DHS 2019-21; requires registration (OQ-11)
    expected_records: 724115   # secondary source — confirm from files/report
    sha256: null
  - id: nfhs5_men_mr
    publisher: IIPS / MoHFW via The DHS Program
    landing_page: https://dhsprogram.com/
    expected_records: 101839   # secondary source — confirm
    sha256: null
```

`configs/model_config.yaml` (excerpt)
```yaml
schema_version: 1
random_seed: 20261011
split:
  ratios: {train: 0.70, validation: 0.10, calibration: 0.10, test: 0.10}
  stratify_by: [respondent_file, reported_heart_disease]
  held_out_states_fraction: 0.20
selection:
  primary_metric: log_loss
candidates: [logistic_regression, random_forest, xgboost]
tuning:
  cv_folds: 3
  train_subsample_rows: 200000
  xgboost: {n_iter: 30, early_stopping_rounds: 50}
selected_model: null    # written at T-5.5 with justification
```

`configs/app_config.yaml` (excerpt)
```yaml
schema_version: 1
api:
  host: 127.0.0.1          # never 0.0.0.0 in v1
  port: 8000
  cors_allow_origins: ["http://127.0.0.1:5173", "http://localhost:5173"]   # Vite dev origin
  max_body_bytes: 16384
locale:
  country: IN
  emergency_number: "112"
  units: metric
demo_profiles: []          # 3 fictional Indian-named profiles, filled at T-9.5
```

## 5. Local execution (planned commands)

```bash
heartguard data register --source nfhs5_women_ir --file <downloaded DHS zip>
heartguard data register --source nfhs5_men_mr --file <downloaded DHS zip>
heartguard data extract
heartguard data build            # validate → clean → harmonize → leakage audit → splits
heartguard report data-quality
heartguard train --all
heartguard calibrate --model <run_id>
heartguard evaluate final --model-version <v>
heartguard report model-card --model-version <v>
cd frontend && npm ci && npm run build   # build the website once (served by heartguard serve)
heartguard serve                  # FastAPI on http://127.0.0.1:8000 — implemented (risk, What-If, guidance, reports)
cd frontend && npm run dev       # development server http://127.0.0.1:5173 (proxies /api)

# Simulated cohort (P14, docs/26 §8) — implemented
heartguard cohort generate        # 10 lakh people -> data/simulated/main/ (+ manifest.json); about 11 s
heartguard cohort validate        # targets vs generated -> reports/cohort/validation.md; exits 1 on a failed target
heartguard cohort generate --name sens_corr05 --corr-scale 0.5   # sensitivity variant (D-053)
heartguard data merge             # every source in configs/merged_dataset.yaml -> data/merged/ (source-tagged)
heartguard cohort train           # P15: fit, select, calibrate the 10-year models (no test data) -> artifacts/cohort_models/
heartguard cohort evaluate        # P15: test split read ONCE -> reports/cohort/evaluation.md, model_card.md

# IoT device simulator (P18, docs/28 §11) — implemented; limits in configs/iot.yaml
heartguard iot scenarios          # list the 12 scenarios and the result each must give
heartguard iot simulate --scenario fall_still --out fall.jsonl   # Bluetooth frames as JSON lines (arrival_s, channel, hex)
```

## 6. Testing

See [14 §12](14_TESTING_STRATEGY.md).

## 7. Artifact paths

See [13 §4](13_REPOSITORY_STRUCTURE.md). The app reads `artifacts/models/ACTIVE` to find the model.

## 8. Pinned versions (verified at T-1.1, 2026-10-11)

Reference machine: macOS 26.7.1, Apple Silicon (arm64). `requirements.txt` is the full pinned runtime lock (37 packages); `requirements-dev.txt` adds the dev tools. A fresh venv installed from the locks passed `pip check`, the import smoke test (xgboost fit + SHAP TreeExplainer), the fast test suite and `pip-audit -r requirements.txt` (no known vulnerabilities).

| Package | Version | Licence | Verified on reference machine |
|---|---|---|---|
| python | 3.11.17 (Homebrew) | PSF | Yes |
| libomp (system, for xgboost) | 23.1.3 (Homebrew) | Apache-2.0 WITH LLVM-exception | Yes |
| pandas | 3.0.6 | BSD-3-Clause | Yes |
| numpy | 2.4.6 | BSD-3-Clause (+ bundled MIT/Zlib/0BSD/CC0) | Yes |
| pyarrow | 26.0.0 | Apache-2.0 | Yes |
| scikit-learn | 1.9.1 | BSD-3-Clause | Yes |
| scipy | 1.17.1 | BSD | Yes |
| xgboost | 3.2.0 | Apache-2.0 | Yes (needs libomp) |
| shap | 0.51.0 (pulls numba 0.68.0, llvmlite 0.50.0 — BSD) | MIT | Yes |
| pandera | 0.34.1 | MIT | Yes |
| pydantic | 2.14.0 | MIT | Yes |
| PyYAML | 6.0.3 | MIT | Yes |
| fastapi | 0.143.0 (starlette 1.7.0) | MIT / BSD-3-Clause | Yes |
| uvicorn | 0.54.0 | BSD-3-Clause | Yes |
| joblib | 1.6.0 | BSD-3-Clause | Yes |
| tqdm (via shap) | 4.70.1 | MPL-2.0 AND MIT — weak copyleft, used unmodified | Yes |
| pytest, pytest-cov | 9.1.1, 7.1.0 | MIT | Yes |
| ruff, mypy | 0.17.0, 2.4.0 | MIT | Yes |
| pip-audit, pre-commit | 2.10.1, 4.6.2 | Apache-2.0, MIT | Yes |
| node, npm | 22.14.0, 10.9.2 | — | Yes |
| three, gsap, lenis, chart.js, fraunces font · vite, vitest, jsdom | 0.176.0, 3.15.0, 1.3.4, 4.4.4, 5.1.0 · 6.4.3, 4.1.11, 26.1.0 | MIT / GSAP standard / OFL · MIT | Yes — `npm audit` 0 vulnerabilities; see frontend/ASSETS.md |
| fastapi test client: httpx2 | 2.13.1 | BSD-3-Clause | Yes (dev) |

Notes: pandas 3.x is a major release (copy-on-write by default, string dtype changes); data code in P2–P3 is written against it. No dependency is GPL/AGPL.

## 9. Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `XGBoostError: library not loaded … libomp` | Missing OpenMP runtime on macOS | Install `libomp`; record in §1 |
| Memory pressure during extract | Too many columns / large chunks | Reduce `chunksize`; confirm column list |
| App shows "Model unavailable" | `ACTIVE` missing or hash mismatch | Re-run training/promotion; check manifest |
| Model & Data page empty | Report not generated for this dataset version | `heartguard report data-quality` |
| `requires_data` tests skipped | `data/processed` absent | Run data pipeline |
