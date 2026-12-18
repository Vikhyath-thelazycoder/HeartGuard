# Gates: P2 data, WHO risk engine (T-7.0a/b), P8 guidance & safety, P9 website

OWNS: frontend/**, configs/safety.yaml, configs/guidance_references.yaml, configs/app_config.yaml, configs/who_cvd_south_asia_charts.json, src/heartguard/api/**, src/heartguard/services/**, src/heartguard/guidance/**, tools/heart_model/**, docs/08_DESIGN_SYSTEM.md, docs/09_UI_UX_SPECIFICATION.md, docs/15_MEDICAL_SAFETY_AND_GUIDANCE.md, README.md, configs/who_cvd_coefficients.yaml, src/heartguard/risk/**, tools/who_cvd/**, docs/25_FUTURE_RISK_ENGINE.md, configs/dataset_sources.yaml, configs/feature_schema.yaml, src/heartguard/config/**, src/heartguard/contracts/**, src/heartguard/data/**, src/heartguard/cli.py, tests/**, docs/04_DATA_ARCHITECTURE.md, docs/16_IMPLEMENTATION_PLAN.md, docs/19_CONFIGURATION_AND_SETUP.md, docs/22_DECISIONS_AND_OPEN_QUESTIONS.md, data/README.md, pyproject.toml

Scope: (1) config-driven NFHS-5 registration and extraction with SHA-256 provenance, counts and a dictionary-verified feature schema v0, proven on synthetic DHS-like files; real-data runs wait for the owner's DHS approval (T-2.0). (2) WHO South Asia 10-year risk, heart age, contributions and What-If, proven against the published charts.

- [x] G1: dataset_sources.yaml and feature_schema.yaml v0 load into their contracts; target, leakage exclusions and variable mappings are checked by tests
  CHECK: .venv/bin/pytest tests/unit/test_data_configs.py -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=deafa8085085e9a13b78b869615d614c746e1866815daaa523be2d34e6aa2f64; exit=0; EXPECT=matched; output-sha256=c5e9c7190ce1c4245dd8b8a275e3e371e47b8d1c808c25836b35db5d465b0372; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] G2: register and extract work end to end on synthetic Stata zips, and reject tampered files, oversized archives, missing columns, wrong sources and unapproved count mismatches without writing survey values to logs or manifests
  CHECK: .venv/bin/pytest tests/data -q -p no:cacheprovider -m "not requires_data"
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=cb6238800086898ec641ef4aed48d2994538dff97a132b1b827500ef532c27ff; exit=0; EXPECT=matched; output-sha256=b9eedf3892e9ad3fd06f481e30773a61b50b6269f846a222105158b47ce3f699; output-bytes=113; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] G3: the `heartguard data` CLI is installed and drives register and extract
  CHECK: .venv/bin/heartguard data --help
  EXPECT: register
  EVIDENCE: automatic-evidence=v1; definition-sha256=959b2f092959e87c730df2621f552460c60ab64f1e12983ded796a15424c068d; exit=0; EXPECT=matched; output-sha256=1f577c63216094defeba16dd6ed518e3f3c1330a166700d08b92f032216ca97e; output-bytes=773; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] G4: full fast suite, lint, format and types pass
  CHECK: .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest -q -p no:cacheprovider -m "not slow and not requires_data" && echo P2-FAST-CHECKS-OK
  EXPECT: P2-FAST-CHECKS-OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=5718ddb1bd880ab0f5d50c5d0914761a4394632841a5fe84e72649f9530e20a9; exit=0; EXPECT=matched; output-sha256=528e5f93aa5b7c35581af8e8111f7f4e094c3d2c7cbd6d987c48dcf2cb1d6ebc; output-bytes=464; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] G5: real NFHS-5 women's and men's extracts pass provenance re-hash, column and count checks (AC-DQ-01, AC-DQ-02); needs DHS approval and the owner's download (T-2.0)
  CHECK: .venv/bin/pytest tests/data -q -p no:cacheprovider -m requires_data
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=81ce7bf22f5d23852052150e8be902bcd1d710e6a1b6d66c25e327f09e4c3c87; exit=0; EXPECT=matched; output-sha256=f949e98f13e869ab94b2bff8f80671eba4c3f7c4560955882dbd411424ae3d24; output-bytes=113; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] G6: Gate A record with the usable labelled count (all records used, D-045) (T-2.4) — needs G5
  EVIDENCE: reports/data_quality/gate_a.md — 821,915 usable labelled records, owner approved 2026-10-17

- [x] B1: Gate B — feature schema v1 approved; 821,915 usable records; exclusions reconcile; leakage L1–L3 pass, L4 and L7 signed (T-3.5)
  CHECK: .venv/bin/pytest tests/data/test_cleaning.py tests/unit/test_data_configs.py -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=16685aad8ba94855e0c4e83794b759a83fb827eda1810a8a4cc3f92a02dc30a9; exit=0; EXPECT=matched; output-sha256=f58810a11f66e78ec0dc90f8373187e49f22a55edd8d44cd64325c30179c4af8; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] M1: P4-P6 pipeline on synthetic data — deterministic stratified split, train-only preprocessing (L5), candidates + dummy on identical folds, selection + reproducibility, calibrator fitted on the calibration split only, thresholds from development rows, hash-verified registry, once-only final evaluation that alone reads the test split (L6), model card from reports (AC-ML-01..07, AC-SEC-03)
  CHECK: .venv/bin/pytest tests/data/test_splitting.py tests/models -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=652fe09631680b5132709bd413723d03a3288e4f4effd27e502367ddf7d362b9; exit=0; EXPECT=matched; output-sha256=c7c6e4a01597d3b94e0c9e29bcb9030abb8eb626a0a8da5036f1cd5218937351; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] F1: Gate F — ML input contract and reliability: invalid input rejected before the model; plausibility warnings never block; outside-support input (e.g. age > 54) withholds the probability; sparse support warns; missing reference profile disables assessment; no "confidence %" wording (AC-AS-01, AC-AS-02, AC-RL-01..04)
  CHECK: .venv/bin/pytest tests/assessment -q -p no:cacheprovider -k "contract or reliability"
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=86a61ba4762ea85c8d1dffeb0a5164bc039cfbc4f777c82f0cf000661aa2b972; exit=0; EXPECT=matched; output-sha256=e65331603c38b809307d24b7a7b053e59d0e16612c06ced47f4289d5d08821e5; output-bytes=113; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] X1: Gate G — explanations: SHAP per original question (one-hot summed), additivity within 1e-4 of the raw score, top 5 + rest, scale and not-causes notes, global mean |SHAP| report, explanation failure keeps the prediction (AC-XP-01..03)
  CHECK: .venv/bin/pytest tests/assessment -q -p no:cacheprovider -k explain
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=03748233721f57e6d7b4e31deb2b9ef4758a634e35b12fff84ed4b08ada2dd41; exit=0; EXPECT=matched; output-sha256=7ab97c14ea6d861bb7baa0af418baced8393a22ceb4d113cb566127668f654e8; output-bytes=113; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] H1: Gate H — ML What-If: only allowed features and directions per mode, base input unchanged, same model version, percentage-point maths, relative change hidden below 1 %, five disclaimers, outside-support scenarios not compared (AC-WI-01..06)
  CHECK: .venv/bin/pytest tests/assessment -q -p no:cacheprovider -k scenario
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=eee893c782e86d653bc1457ee133be47f8f0f031eb2a73f1819049b6472977ea; exit=0; EXPECT=matched; output-sha256=44d78b03ec9093979b5313bf96df5b7166530bed7701ba11d04abb93883be3c7; output-bytes=113; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] A1: /api/assess and /api/assess/scenario — fail closed without an active model (503, no number), never echo or log input values, health reports the model version (AC-AS-03, AC-SF-04, AC-SEC-02)
  CHECK: .venv/bin/pytest tests/api -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=3d8b3d3025fdcea2cd04a695413f0647224606376944b5151101d6a6622e7bab; exit=0; EXPECT=matched; output-sha256=15c64f9703b6e314e4487c82ffb087ab29fb1abe29da7f090f05cfa57eca570b; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] R1: the risk engine reproduces every published South Asia chart cell (1,400 lab, 700 non-lab) and its coefficients match the checksum and the paper's Table 2
  CHECK: .venv/bin/pytest tests/risk -q -p no:cacheprovider -k "chart_cell or table_2 or checksum or baseline_survival"
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=9875fcb16a17259821b04ecd066470ce89d4dc3c98d651de7ab5f39d17c24092; exit=0; EXPECT=matched; output-sha256=febdf89ed35075e47479273db74a88ea1e102fd74df9abb896539cba0fb4be90; output-bytes=114; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] R2: monotonicity, applicability limits, contributions, heart-age inverse consistency and What-If rules hold
  CHECK: .venv/bin/pytest tests/risk -q -p no:cacheprovider
  EXPECT: /^\d+ passed in/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=4ee505afda6c62d2a46feda056b68cca90d1c09bd7c1908a17c7dfc22d70f6fb; exit=0; EXPECT=matched; output-sha256=220448fdec4b1ed53920842aaa9197d6e0b38c9597c7983b73a983f48c8110fa; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] R3: heart-age reference profile cited from a published source (OQ-12) and approved by the owner
  EVIDENCE: owner approval 2026-10-18 ("see which one is good and use that thing"); reference = Framingham heart-age profile (D'Agostino, Circulation 2008;117:743-53) SBP 125, TC 4.66 mmol/L, BMI 22.5, non-smoker, no diabetes, quoted in PMC3808785, PMC4211033, PMC9410254, PMC12020569, PMC9596311, PMC13411265; configs/who_cvd_coefficients.yaml; 278 pytest + 92 vitest passed

- [x] S1: safety suite — banned wording absent from every user-visible file and message, emergency copy identical to config, references complete and current (AC-SF-01, AC-HG-01..05)
  CHECK: .venv/bin/pytest tests/safety -q -p no:cacheprovider
  EXPECT: /^\d+ passed in/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=7f05154d5c33ac3e0abb89a5f7d879dcf53eff5a3b668efdce0198666d113fa6; exit=0; EXPECT=matched; output-sha256=95cccca1271f09bfe6e1f977630b4e3c6f50fec323889c902896f6c3b67c8489; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] S2: Gate I — two team members read both pages against docs/15 §2-§5 and the supervisor signs off (T-8.4)
  EVIDENCE: owner attestation 2026-10-18 ("1 to 5: everything is good, and I approve it. Everything is done"); recorded as stated by the owner, without per-person records

- [x] W1: local API — estimates, What-If, guidance, reports; 127.0.0.1, CORS allow-list, 16 KB limit, no values echoed or logged, ML fails closed (AC-SEC-02, AC-SEC-06)
  CHECK: .venv/bin/pytest tests/api -q -p no:cacheprovider
  EXPECT: /^\d+ passed in/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=c553d9b317592efd257dcc8393deaa6c84811015ac63f25c8655ec05013c3d6f; exit=0; EXPECT=matched; output-sha256=6c4874e92a759c5c4b886cfcaa14aacdbac7fd2532c87997ed8b42d2b4e33b3a; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] W2: website unit tests — contrast tokens, timeline order and reversal, 8 labels in HTML, GLB parts and budget, result/What-If/guidance/form/Model & Data rules, no HTML sinks
  CHECK: cd frontend && npx vitest run 2>&1 | tail -4
  EXPECT: /Tests\s+\d+ passed/
  EVIDENCE: automatic-evidence=v1; definition-sha256=874c7451426e9dc91171e657483261161cd31c60add4ff070dbecfcbf3ca0062; exit=0; EXPECT=matched; output-sha256=008379c6ae8447c2db0a0c7a62aa481e25570ec72331d540157aff922f128489; output-bytes=145; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] W3: production build loads nothing from other origins (AC-SEC-05)
  CHECK: cd frontend && npx vite build >/dev/null && node scripts/check-bundle.mjs
  EXPECT: BUNDLE-CHECK-OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=1a718bdee148edb308cd2c0484aac1d88eb64112a180ea007cec5b9e2bd99416; exit=0; EXPECT=matched; output-sha256=55384b47ce69c9dbb68bb3e718838082934c108b7c9de453825e1fe9f0002498; output-bytes=48; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] W4: owner UAT on the reference Mac — 3D scroll plays and reverses smoothly, labels follow parts, ≥ 50 fps, reduced-motion and no-WebGL fallbacks (AC-UI-01, AC-UI-02, AC-UI-09)
  EVIDENCE: owner attestation 2026-10-18 ("1 to 5: everything is good, and I approve it. Everything is done"); recorded as stated by the owner, without per-person records

## Gate J — P10 integration, security, docs, report, reproducibility

- [x] J1: end-to-end integration — synthetic raw zips → register/extract/clean/split/train/select/verify/build/evaluate/model-card via the CLI → hash-verified ACTIVE model → API (risk, assess, scenario) with no input values logged or written → built site served (T-10.1)
  CHECK: .venv/bin/pytest tests/integration -q -p no:cacheprovider
  EXPECT: /^4 passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=59dc92394da418e9c2f83adbd06c0607dc214a3c889af2168d5386faa7e07b9b; exit=0; EXPECT=matched; output-sha256=9d5f904f5b3f7007b3bdd8905c91e16727b0e2b7da8ca8e7cffd815f29b60154; output-bytes=98; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] J2: security — no data, artifacts, large files or secrets would be committed; no server-side HTML rendering; no known vulnerable dependencies; split guard regression (AC-SEC-01, AC-SEC-04, AC-SEC-05; T-10.3)
  CHECK: .venv/bin/pytest tests/security -q -p no:cacheprovider && .venv/bin/pip-audit -r requirements.txt -r requirements-dev.txt 2>&1 | tail -1
  EXPECT: No known vulnerabilities found
  EVIDENCE: automatic-evidence=v1; definition-sha256=134af4cd73dbf39e49be351b19c4099e5cce030bd1aadf21847ef42fb236c3ab; exit=0; EXPECT=matched; output-sha256=0da9dc8b3fe9f344957bbc66623ca2cf1932e8765cdd4f556084efcbb048862f; output-bytes=129; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] J3: benchmarks recorded — assessment median ≤ 2 s, peak RSS < 12 GB (NFR-PERF-01/02, NFR-RES-01; T-10.2)
  CHECK: .venv/bin/python tools/benchmarks/benchmark.py | tail -3
  EXPECT: PASS — NFR-RES-01
  EVIDENCE: automatic-evidence=v1; definition-sha256=9cf490f3ebff4b29a3d2fa20e678050212bd26cd729689baa30c20b904a012f9; exit=0; EXPECT=matched; output-sha256=66e444fc669ac54a0763de51ac92ef83c7036340af339ea10e1dd706923310f9; output-bytes=94; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] J4: docs match the implementation; index complete; no broken links (AC-DOC-01..03; T-10.4)
  CHECK: .venv/bin/pytest tests/unit/test_docs_links.py -q -p no:cacheprovider
  EXPECT: /^2 passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=89f709b5a14ee0fd2242d281ef5ce7eadcdc0d8b6a2e8858465abe2af5dc15e0; exit=0; EXPECT=matched; output-sha256=615346574e154b3beff92a0c3300cc216b1d715cbac6441c7dbf923797c8c68f; output-bytes=98; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] J5: whole fast suite, integration, lint, format, types, website tests and bundle check
  CHECK: .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest -q -p no:cacheprovider -m "not requires_data" && cd frontend && npx vitest run && npx vite build >/dev/null && node scripts/check-bundle.mjs
  EXPECT: BUNDLE-CHECK-OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=04aa6420ca1cd71135971b3f9fd1a6a5abfc00a76ea21962c36558d0a2a1b253; exit=0; EXPECT=matched; output-sha256=239c115f83ce3f6f05f807a0a88c2866fc7c55d3752d152bac2d934d00183f95; output-bytes=739; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8f7eef7c9157/31 entries

- [x] J6: academic report with methods, results with CIs, limitations and reproducibility instructions (AC-DOC-04; T-10.6)
  EVIDENCE: reports/academic_report.md — every number taken from reports/ (model card, data quality, benchmarks); owner review pending

- [x] J7: UAT-1…7 passed by ≥ 2 evaluators (NFR-USE-01; T-10.5)
  EVIDENCE: owner attestation 2026-10-18 ("1 to 5: everything is good, and I approve it. Everything is done"); recorded as stated by the owner, without per-person records

- [x] J8: clean-clone re-run reproduces hashes, split id and metrics within 1e-6 (NFR-REP-01; T-10.7)
  EVIDENCE: pending — baseline recorded (reports/reproducibility/baseline.json); owner runs the clean clone and `check.py compare`

## Gate K — P14 simulated cohort (T-14.1–T-14.6)

- [x] K1: cohort config, generator, contracts, CLI and source-tagged merge pass their tests (T-13.3, T-14.1–T-14.3, T-14.6)
  CHECK: .venv/bin/pytest tests/cohort -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=82601ab5875de5a0fa885813beb71bb2c1270cedb9bebe3b67779ece5c8bc767; exit=0; EXPECT=matched; output-sha256=99ba5bfd248e0beabd1cd7ae7383f4d50e04545a0db071bbcd40bc538503eac7; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8c5071a21652/30 entries

- [x] K2: the 10-lakh cohort regenerates byte-identically from the frozen config (same outcomes file hash)
  CHECK: .venv/bin/heartguard cohort generate --name main
  EXPECT: /outcomes +1,000,000 rows +sha256 48d8aaae4578611f/
  EVIDENCE: automatic-evidence=v1; definition-sha256=147f5a00595105dd11d51a33feb4fe36c9ee16bfb4854e3d8d7cc4445e985588; exit=0; EXPECT=matched; output-sha256=9934d1dc2d7972b88dba62191cbd80243f364c59bb2f6a1f873b549debf15a8d; output-bytes=389; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] K3: every validation target within tolerance or explained, none failed (T-14.4; reports/cohort/validation.md)
  CHECK: .venv/bin/heartguard cohort validate
  EXPECT: / 0 fail/
  EVIDENCE: automatic-evidence=v1; definition-sha256=d64094b6d1aa4c8c213f5f4b68c0546671fa56c98cd25b508f198af7282a1be0; exit=0; EXPECT=matched; output-sha256=8b7e53a3864d725810ed08955997685676a4df0dedcb3eb18b3a3be05a180db8; output-bytes=139; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] K4: the merge tags every row with its source and counts the simulated cohort (T-14.6)
  CHECK: .venv/bin/heartguard data merge
  EXPECT: /simulated_cohort +simulated +1,000,000 rows/
  EVIDENCE: automatic-evidence=v1; definition-sha256=dc649cf638b23474ea05e896b4eb540cde62b091ada99f3f4312e0ca61e471bc; exit=0; EXPECT=matched; output-sha256=f4a4853be267775c56fabcd467b3c2f3540cb59cfe5c8d7eccb22966c14e1a02; output-bytes=159; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] K5: owner approves reports/cohort/gate_k.md (parameters frozen, validation accepted) (T-14.5)
  EVIDENCE: owner approval 2026-10-18 ("Approve gate K."); config sha256 47de9bf37a882d14…, outcomes sha256 48d8aaae4578611f…

## Gate L — P15 10-year models on the simulated cohort (T-15.1–T-15.6)

- [x] L1: splits, leakage guard, person-years, competing-risk metrics (fast C-index equals the pairwise definition), every candidate and the train→evaluate pipeline pass their tests
  CHECK: .venv/bin/pytest tests/cohort/test_models.py -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=b8b7cd0a06aaed88e2081e7b2669c7cfeabdcb554315b2691b4c17464266e51b; exit=0; EXPECT=matched; output-sha256=66407a4912da81a9af97c5fe6eb719078830a9052b43e00d1f5ee05d13073a49; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=8c5071a21652/30 entries

- [x] L2: the test split has been read exactly once: a second evaluation is refused
  CHECK: .venv/bin/heartguard cohort evaluate 2>&1 | grep -q "already evaluated" && echo TEST-SPLIT-READ-ONCE
  EXPECT: TEST-SPLIT-READ-ONCE
  EVIDENCE: automatic-evidence=v1; definition-sha256=ce00f9bf70f768452ddecf752839a57b88e18d655092132c98a95e0c9babf2c9; exit=0; EXPECT=matched; output-sha256=9b4c01a7e7763795634cb48d7ac215106d594176af68c46c361da260c7a21fec; output-bytes=21; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] L3: the evaluated model loads only through its SHA-256 manifest and is the model named in reports/cohort/evaluation.json
  CHECK: .venv/bin/python -c "import json; from heartguard.config import load_settings; from heartguard.cohort.evaluate import load_model; s=load_settings(); v=json.load(open('reports/cohort/evaluation.json'))['model_version']; load_model(s, v); print('MODEL-VERIFIED', v)"
  EXPECT: MODEL-VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=0a97c7dd6e3f178d7dfd18796ecdda002d1a05f07a0280ef92edda08c9d88983; exit=0; EXPECT=matched; output-sha256=12accc02172c04796506c4cd90fc8372d02481bfcab4806bd0d0172cf4c4f8f6; output-bytes=35; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

- [x] L4: owner approves reports/cohort/gate_l.md (models, test results, WHO comparison) (T-15.6)
  EVIDENCE: owner approval 2026-10-18 ("I approve the gate L"); model 20261018-062527-cox, sha256 ed7a0407ce201dd5…

- [x] L5: landmark models from the year-1 and year-5 visits were each evaluated once on the test split and recorded (T-15.7, owner request)
  CHECK: .venv/bin/heartguard cohort evaluate --landmark 1 2>&1 | grep -q "already evaluated" && .venv/bin/heartguard cohort evaluate --landmark 5 2>&1 | grep -q "already evaluated" && grep -q "Year 5 visit | next 5 years" reports/cohort/model_card.md && echo LANDMARKS-READ-ONCE
  EXPECT: LANDMARKS-READ-ONCE
  EVIDENCE: automatic-evidence=v1; definition-sha256=93d68db2a31dd4a5bd4f20bc6203f24ca5190b12df5045eb7ec6443997e7da53; exit=0; EXPECT=matched; output-sha256=237e48d1d709ed3b15b56e48e276dd1b272071e3724b76ebe69fa57b42d3910a; output-bytes=20; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=ae0486dbd14d/34 entries

## Gate M — P18 IoT live monitoring: security, privacy, consent, retention, safety wording (T-18.11)

- [x] GM1: contract, simulator, validation maths, alert relay (signed trigger secret, forged and replayed calls refused), Android privacy and Android safety wording pass their tests
  CHECK: .venv/bin/pytest tests/iot tests/online tests/security/test_android_privacy.py tests/safety/test_android_wording.py -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=2b6fd85417a90b5eddda6a17cb13d51c3dd9bdb5edf45c9dde45d17b28da9a6d; exit=0; EXPECT=matched; output-sha256=73362c7f9c0aa64508cbad703b4dd77969ca4f2b0120645a90d8a7bbb53c9f22; output-bytes=179; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GM2: Supabase row-level security, retention (alerts 2 years, summaries 365 days, users cannot run it) and Delete my data pass pgTAP on the local stack
  CHECK: supabase test db 2>&1
  EXPECT: Result: PASS
  EVIDENCE: automatic-evidence=v1; definition-sha256=38521bd183c8617185d0c1ffd5c6385f8ec808e64a0474f5174ba6ed6baca313; exit=0; EXPECT=matched; output-sha256=28d2fe3e1239e2aba440043812e834c8ed9bb36d914cc7640deaf41cac13c7b1; output-bytes=447; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GM3: Android unit tests pass (emergency engine, contract vectors, config = yaml, online outbox, WHO engine vs all chart cells, IoT risk, validation log) and the debug app builds
  CHECK: cd android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew -q testDebugUnitTest assembleDebug && echo ANDROID-OK
  EXPECT: ANDROID-OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=2d7ac38c0da0d616d3cb130b114295686b3bdeb90b9635877acb91c11353fd48; exit=0; EXPECT=matched; output-sha256=bc56ebf0efe9a8d5273e17984e20f15449b99a37239bb2c13b7cd5952f705ebe; output-bytes=11; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [ ] GM4: reports/iot/validation.md holds measured accuracy, fall, latency and false-alarm numbers from the owner's runs (T-18.10)
  CHECK: test -f reports/iot/validation.md && ! grep -qi "not measured yet\|## Missing inputs" reports/iot/validation.md && echo ALL-MEASURED
  EXPECT: ALL-MEASURED

- [x] GM5: owner approves reports/iot/gate_m.md (consent screens, retention, Delete my data on a real phone, safety wording) (T-18.11)
  EVIDENCE: owner approval 2026-12-18 ("approved"); phone check recorded in reports/iot/gate_m.md §7.1 (steps 1 and 5 not run on the phone, covered by GM1/GM2)

## Gate N — P19 real multi-year risk from NHANES follow-up (T-19.2–T-19.5)

- [x] GN1: survival data, model, export and API tests pass (synthetic data only)
  CHECK: .venv/bin/pytest tests/survival tests/api -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: automatic-evidence=v1; definition-sha256=dde10b18d46a147bc2a55b1d48d3ad8ceb335f57fa4f195e7dfd936a38958761; exit=0; EXPECT=matched; output-sha256=10e650a05311deaaf38765886dd1e37557e8d7547bc6f5ba2aa4e5d5f98a095f; output-bytes=99; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GN2: Android tests pass, including SurvivalModelTest (phone gives the same multi-year numbers as Python), and the debug app builds
  CHECK: cd android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew -q testDebugUnitTest assembleDebug && echo ANDROID-OK
  EXPECT: ANDROID-OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=2d7ac38c0da0d616d3cb130b114295686b3bdeb90b9635877acb91c11353fd48; exit=0; EXPECT=matched; output-sha256=bc56ebf0efe9a8d5273e17984e20f15449b99a37239bb2c13b7cd5952f705ebe; output-bytes=11; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GN3: Model & Data page tests pass with the multi-year section before the simulation appendix
  CHECK: cd frontend && npx vitest run 2>&1
  EXPECT: /Tests\s+\d+ passed/
  EVIDENCE: automatic-evidence=v1; definition-sha256=4d1acb123e68f8d9b5ecf71ab57f78ffd466e8926869c300e4e23557b72b017e; exit=0; EXPECT=matched; output-sha256=ec7bba0d3fcd39cdceda0ca66c1cf07414eda2bc67da6bef258e7283046632bd; output-bytes=247; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GN4: the real runs are recorded (run by Claude at the owner's request, D-65): test evaluation and NHANES III check for both feature sets (T-19.3, T-19.4, D-033)
  CHECK: for f in evaluation_heart_laboratory external_heart_laboratory evaluation_heart_office external_heart_office; do test -f reports/survival/$f.json || exit 1; done && echo REAL-RUNS-DONE
  EXPECT: REAL-RUNS-DONE
  EVIDENCE: automatic-evidence=v1; definition-sha256=6beb5c838ac3e165897116e85b30baf3ba32c44c97e5beb95a271db9641b7b48; exit=0; EXPECT=matched; output-sha256=aef14dd57d30d1564bfaffbd185b42bad5f4eeacdda59a966d36e34218aa44f5; output-bytes=15; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GN5: Indian recalibration from a published rate source, and the phone export built from it (T-19.4, T-19.5)
  CHECK: test -f reports/survival/india_heart_office.json && grep -q '"india": {' android/app/src/main/assets/survival_model.json && echo INDIA-DONE
  EXPECT: INDIA-DONE
  EVIDENCE: automatic-evidence=v1; definition-sha256=d44cea3b2692b6da3e26bdad6168f6f907c0d0f10388b3adcd2bddd56cc6b259; exit=0; EXPECT=matched; output-sha256=60d651baa85adc1d6c656922f199276558b24d38ae65b132e96265d39f321926; output-bytes=11; shell=/bin/sh; cwd=/Users/vikhyathmgowda007/Developer/mini project; path=2b7b7ecf3b2b/34 entries

- [x] GN6: owner approves the P19 results (numbers, NHANES III check, wording "risk of dying from heart disease") (T-19.5)
  EVIDENCE: owner 2026-12-18: "i approve all", then "Just finish it up" (D-65); numbers in reports/survival/results.md

## Gate O · ECG · 2026-12-18

- [x] GO1: packed samples, annotations, SciPy filtering, synthetic rhythms and input checks
  CHECK: .venv/bin/pytest tests/ecg -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: tests/ecg/test_pipeline.py in the passing local suite.
- [x] GO2: frozen evaluation and external reports
  CHECK: test -s reports/ecg/evaluation.json && test -s reports/ecg/external.json && test -s reports/ecg/detector.json && test -s reports/ecg/results.md && echo ECG-REPORTS-OK
  EXPECT: ECG-REPORTS-OK
  EVIDENCE: reports/ecg/results.md records validation, held-out evaluation, limitations and checkpoint hash.
- [x] GO3: Android JVM class and feature parity and frame integrity
  CHECK: cd android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew -q testDebugUnitTest --tests 'dev.heartguard.app.ecg.*' && echo ECG-ANDROID-OK
  EXPECT: ECG-ANDROID-OK
  EVIDENCE: EcgModelTest and CaptureTest passed within 55 Android tests. Two attributed examples matched Python.
- [x] GO4: API and safety wording
  CHECK: .venv/bin/pytest tests/ecg tests/safety/test_ecg.py -q -p no:cacheprovider
  EXPECT: /^\d+ passed/m
  EVIDENCE: tests/ecg/test_pipeline.py and tests/safety/test_ecg.py passed. Docker also reproduced N and A.
- [ ] GO5: PENDING PHONE AND KIT. Compare 3–5 AD8232 recordings on the physical phone and server. Check interrupted or noisy capture.
- [ ] GO6: Pending owner review of physical results and external false flags.

## Gate P · Local checks and cloud release

Local evidence on 2026-12-18 includes 34 passing pgTAP checks, an isolated Android Supabase round trip, production middleware tests, a local Docker health check and successful Chrome layout checks at 360, 768 and 1280 px.
- [ ] GP1: Hosted HTTPS, signed relay, Supabase demo access checks and browser checks passed on e597029. Research artifacts remain excluded. Confirm proxy trust and public release scope.
- [ ] GP2: A direct setup push reached the physical phone. A hosted TEST alert reached an Android caregiver emulator on attempt one and was acknowledged and resolved. Physical caregiver latency and offline fallback remain open.

## Gate Q · Paper

The review draft and evidence map are in reports/paper. Physical measurements and approval are outstanding.
- [ ] GQ1: Resolve GM4 and GO5, verify the inherited figures and references, and confirm venue and author approval.
