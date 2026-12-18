# reports/ecg — P20 ECG irregular-rhythm model

Status on 2026-12-18: Software checks complete. Physical phone and kit comparison pending. The full plan, what is done and what is left are in [docs/16 P20](../../docs/16_IMPLEMENTATION_PLAN.md). The data is described in [docs/02 §13](../../docs/02_DATASET_RESEARCH.md); the decisions are D-59, D-66 and D-67 in [docs/22](../../docs/22_DECISIONS_AND_OPEN_QUESTIONS.md).

The result is never a diagnosis. An irregular result says "Possible irregular rhythm. See a doctor." and is not an emergency alert on its own (D-59).

## Files here

| File | What | Status |
|---|---|---|
| `counts.json` | CinC 2017 recordings per class and split (gitignored) | Written 2026-12-18 |
| `model_comparison.json` | XGBoost and CNN on validation | Written 2026-12-18 |
| `evaluation.json` | Test split, read once: per-class F1, challenge F1 with 95 % CI, confusion | Written 2026-12-18 |
| `external.json` | MIT-BIH Arrhythmia and AF windows per person: AF sensitivity and specificity | Written 2026-12-18 |
| `detector.json` | R peaks against MIT-BIH beat marks | Written 2026-12-18 |
| `results.md` | Plain summary of the above (committed) | Written 2026-12-18 |

JSON files are gitignored like every other report; `results.md` and this README are committed.

## Data

| Set | Folder | Use |
|---|---|---|
| PhysioNet/CinC Challenge 2017 (8,528 recordings) | `data/raw/ecg/cinc2017/` | Train 5,969 · validation 853 · test 1,706 |
| MIT-BIH Arrhythmia (48 records) | `data/raw/ecg/mitdb/` | External check, detector check |
| MIT-BIH Atrial Fibrillation (23 records) | `data/raw/ecg/afdb/` | External AF check |

All Open Data Commons Attribution 1.0. Nothing from `data/` is committed.

## Commands for a fresh study

```
.venv/bin/heartguard ecg download    # PhysioNet files, SHA-256 checked, manifest
.venv/bin/heartguard ecg prepare     # features for every CinC recording, split, counts.json
.venv/bin/heartguard ecg train       # XGBoost and the CNN; compare on validation
.venv/bin/heartguard ecg evaluate    # test split, once
.venv/bin/heartguard ecg external    # MIT-BIH and AFDB per person; R-peak detector check
.venv/bin/heartguard ecg export      # ecg_model.json to artifacts/ecg/ and the Android assets
```

The CNN needs torch (`.venv/bin/python -m pip install torch`); the rest uses numpy, scipy, scikit-learn and xgboost already in the project.

## Results

See [held-out and external results](results.md). Preserve the existing evaluation. Train and evaluate only in a fresh study directory.

## How it is checked

- Unit tests in `tests/ecg/`: file readers, the filter against scipy, synthetic ECG with known rhythm, refusal of flat or short recordings.
- One read of the CinC test split, with a bootstrap 95 % CI.
- MIT-BIH and AFDB per person, which also covers the lack of person IDs in CinC 2017.
- A shared fixture (`tests/fixtures/ecg/vectors.json`) that Python, the API and the Kotlin app must classify the same way.
- The owner's AD8232 recordings (3–5 traces) once the ECG cable arrives: the phone and the server must give the same class.

## Offline waveform demo

Run `python3 tools/ecg/preview.py` and open `reports/ecg/preview.html` in a browser. The Android app and test suite use the same two processed examples, A00001 and A00005, from the [PhysioNet/CinC Challenge 2017](https://physionet.org/content/challenge-2017/1.0.0/) under [ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/). The playback uses no device or patient recordings from this project.
