# HeartGuard

Educational heart-health website for Indian adults: 10-year risk of heart attack or stroke (WHO 2019 South-Asia model) plus what HeartGuard's ML models learned from NFHS-5. **Not a medical device and not a diagnosis.**

Documentation: [docs/README.md](docs/README.md) · Plan: [docs/16_IMPLEMENTATION_PLAN.md](docs/16_IMPLEMENTATION_PLAN.md) · Simulated 10-year Indian cohort study (P13–P16, done 2026-10-18): [docs/26](docs/26_SIMULATED_COHORT_RESEARCH.md), results in [reports/cohort/](reports/cohort/) and on the Model & Data page

## Setup (macOS, Apple Silicon)

```bash
brew install python@3.11 libomp      # libomp is required by xgboost on macOS
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pip install -e . --no-deps
cp .env.example .env
```

## Run the website

```bash
cd frontend && npm ci && npm run build && cd ..   # once, and after frontend changes
heartguard serve                                     # http://127.0.0.1:8000
```

For frontend development: `heartguard serve` in one terminal and `cd frontend && npm run dev` in another (http://127.0.0.1:5173, API proxied).

## Data and model pipeline

NFHS-5 microdata needs your own DHS approval and is never committed. The full command sequence (register → extract → clean → split → train → build → evaluate → model card) is in [docs/20 §5](docs/20_REPRODUCIBILITY_AND_MLOPS.md); results are in [reports/](reports/) and the academic report is [reports/academic_report.md](reports/academic_report.md).

## Checks

```bash
ruff check . && ruff format --check .
mypy
pytest -m "not slow and not requires_data"
cd frontend && npm test && npm run build && npm run check:bundle
```

Release checks (Gate J):

```bash
pytest -m integration                                   # raw zips → CLI pipeline → API → built site (synthetic)
pytest -m security && pip-audit -r requirements.txt     # repo hygiene, secrets, HTML sinks, advisories
python tools/benchmarks/benchmark.py                    # latency + memory -> reports/benchmarks/
python tools/reproducibility/check.py snapshot|compare  # NFR-REP-01 -> reports/reproducibility/
```
