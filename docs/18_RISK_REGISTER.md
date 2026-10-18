# 18 · Risk Register

> Qualitative ratings (Low / Medium / High); no numeric probabilities are claimed. Review at every gate. Roles: **PM** project manager, **DS** data scientist/ML engineer, **DE** data engineer, **SE** software engineer, **QA** test lead, **SR** safety reviewer, **SUP** academic supervisor.

| ID | Risk | Likelihood | Impact | Early warning | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| R-01 | Usable labelled records lost in cleaning (Gate A: 821,915; D-045 uses all) | Low | Medium | Gate A counts; heart-disease item missingness high | Exclude only target-missing rows; impute features | Record preference as unmet (D-03); continue | PM |
| R-02 | Women's and men's questionnaires word items differently | Medium | High | T-2.2 codebook diff | Harmonization map; drop non-equivalent features | Model women and men separately | DE |
| R-03 | Target misunderstood as "heart disease risk" | High | High | Draft copy using "risk" | Title revision (OQ-01), banned phrases, target sentence everywhere | Supervisor review of all copy | SR |
| R-04 | Target leakage / reverse causation inflates performance | Medium | High | Single-feature AUC ≥ 0.90; suspicious importances | Exclusion list ([04 §5.2](04_DATA_ARCHITECTURE.md)), leakage audit, manual review | Remove feature, retrain, document | DS |
| R-05 | Severe class imbalance | Medium | Medium | Prevalence measured at Gate A | Probability-focused metrics; no resampling by default | Class-weight experiment + recalibration | DS |
| R-06 | Self-reported label error | High | Medium | Known limitation | Document; no clinical claims | — | DS |
| R-07 | Duplicate entities / feature-value dedup mistake | Low | Medium | Large "duplicate" counts | Key-based dedup only; test that identical rows are kept | — | DE |
| R-08 | Population shift (NFHS ages 15–54 vs older users; WHO model built on non-Indian cohorts) | High | Medium | Held-out-states degradation | Scope notice; held-out-states check; subgroup metrics | Stronger warnings | DS |
| R-09 | Misleading calibration (good overall, poor in subgroups/tails) | Medium | Medium | Subgroup calibration-in-the-large | Bin-level reporting, subgroup calibration | Show warning for affected ranges | DS |
| R-10 | Unsupported reliability score creeps into UI | Medium | High | Copy review, safety scan hits | D-14, banned patterns | Remove element | SR |
| R-11 | SHAP read as causation | High | High | UAT-4 wording | Templates, scale note, disclaimers | Hide local SHAP behind expander with caveat | SR |
| R-12 | What-If read as intervention effect | High | High | UAT-5 | Achievable-only directions, five disclaimers, separate sensitivity mode | Restrict to fewer features | SR |
| R-13 | Excessive memory use | Medium | Medium | Peak RSS > 12 GB in benchmarks | Column selection, chunking, downcasting, subsampled tuning | Reduce RF size; smaller tuning subsample | DE |
| R-14 | Slow training / tuning | Medium | Low | XGBoost fit > 10 min | Budget rule, early stopping | Fewer iterations; document | DS |
| R-15 | Database complexity beyond needs | Low | Medium | Pressure to "use PostgreSQL" | D-08 with documented extension path | — | PM |
| R-16 | Incomplete or unverifiable guidance references | Medium | Medium | Missing dates/URLs in YAML | T-8.2 verification; schema test | Fewer topics, all verified | SR |
| R-17 | Unsafe user-facing claims | Medium | High | Safety scan, review | [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md) rules, Gate I | Block release until fixed | SR |
| R-18 | Dependency incompatibility on Apple Silicon (xgboost/shap/OpenMP) | Medium | Medium | T-1.1 import failures | Verify before coding; pin | Alternative versions; HistGradientBoosting as documented substitute (decision record required) | SE |
| R-19 | Missing/corrupt model artifacts | Low | High | Registry errors | Hash manifest, ACTIVE pointer, fail-closed | Regenerate from pipeline | SE |
| R-20 | Training/inference preprocessing mismatch | Low | High | Feature-name diff at load | Single serialized pipeline; manifest check | Refuse load | SE |
| R-21 | Scope creep (optional features displacing core) | High | Medium | P11 work before Gate J | Priorities; P11 gated after P10 | Drop optional tasks | PM |
| R-22 | Documentation drift from implementation | Medium | Medium | Review finds mismatches | T-10.4, review checklist | Fix before submission | PM |
| R-23 | DHS terms restrict use or NFHS-5 files re-released | Low | Medium | T-2.1 findings; checksum mismatch on re-download | Record terms; pin checksums; keep raw copy | Use recorded copy; document | DE |
| R-25 | WHO coefficients transcribed wrongly or misapplied | Medium | High | Chart-reproduction mismatches | Double transcription, ≥ 20 chart cells reproduced (Gate R) | Block risk display until fixed | DS |
| R-26 | DHS registration delayed/refused | Medium | High | No approval after a week | Register immediately (OQ-11); build risk engine and website meanwhile | Use LASI or document blocker | PM |
| R-27 | No photorealistic, licensed heart GLB with separable parts | Medium | High | T-9.2 search finds only low-detail or non-licensed models | Search NIH 3D / BodyParts3D / CC Sketchfab early (can start right after P1) | Buy a licensed model or split a licensed model in Blender; record licence | SE |
| R-28 | Simulated cohort results read as evidence about real Indian people | Medium | High | Copy or slides omitting the simulated-cohort line | One-line label everywhere results appear (D-048); safety scan checks the label | Remove cohort results from the page | SR |
| R-29 | Simulated cohort unrealistic (rates or relative risks off) | Medium | Medium | Gate K validation misses tolerances | Parameters from primary papers (docs/26); validation report | Re-tune hazards; document deviations | DS |
| R-24 | Test set reused after seeing results | Medium | High | Requests to "tweak" after final eval | ReevaluationRefused; logged overrides | Report override transparently | QA |
