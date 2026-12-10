# Reproducibility check (T-10.7, NFR-REP-01)

Baseline model 20261017-195729-logistic-regression · re-run model 20261118-152143-logistic-regression
Rule: hashes, ids and counts identical; metrics within 1e-06.

**Result: REPRODUCED**

| Item | Baseline | Re-run | Match |
|---|---|---|---|
| source nfhs5_household_pr sha256 | `320b7b406d7f826de46af45aef5488c1621a0ab269ffd7ab500aac0b9d0a9b55` | `320b7b406d7f826de46af45aef5488c1621a0ab269ffd7ab500aac0b9d0a9b55` | yes |
| source nfhs5_men_mr sha256 | `4ce9d854ec12d35c5de4a719f3f0b5ae2974797a21d8a779e3d03a2378c941bb` | `4ce9d854ec12d35c5de4a719f3f0b5ae2974797a21d8a779e3d03a2378c941bb` | yes |
| source nfhs5_women_ir sha256 | `a67f097e54d2a398ec862e36053aa7e5fa6690821cf21b321995288547471cd6` | `a67f097e54d2a398ec862e36053aa7e5fa6690821cf21b321995288547471cd6` | yes |
| extract nfhs5_household_pr sha256 | `b5b61e5c9052b76664c1be0c6d8d169c16c3144356f26bef810d53ea90a33e26` | `b5b61e5c9052b76664c1be0c6d8d169c16c3144356f26bef810d53ea90a33e26` | yes |
| extract nfhs5_household_pr rows | `2843917` | `2843917` | yes |
| extract nfhs5_men_mr sha256 | `0e6e455f167c293e46721bf8a024cbb8d47c00ae94f431b8b646538b6292c0ea` | `0e6e455f167c293e46721bf8a024cbb8d47c00ae94f431b8b646538b6292c0ea` | yes |
| extract nfhs5_men_mr rows | `101839` | `101839` | yes |
| extract nfhs5_women_ir sha256 | `0ad8caaa41f60af363aa4b19981907e8f116eb7ff45b4dab232493f302a34139` | `0ad8caaa41f60af363aa4b19981907e8f116eb7ff45b4dab232493f302a34139` | yes |
| extract nfhs5_women_ir rows | `724115` | `724115` | yes |
| model frame sha256 | `89ced6ffa3e4c70cfe251b90ca97922d9b1f9ffec72c101f93ba4280697ca978` | `89ced6ffa3e4c70cfe251b90ca97922d9b1f9ffec72c101f93ba4280697ca978` | yes |
| model frame rows | `821915` | `821915` | yes |
| split id | `f35896c3529888a4` | `f35896c3529888a4` | yes |
| held-out states | `[4, 7, 11, 16, 21, 23, 28, 30, 35]` | `[4, 7, 11, 16, 21, 23, 28, 30, 35]` | yes |
| selected model | `logistic_regression` | `logistic_regression` | yes |
| selected params | `{'C': 0.3}` | `{'C': 0.3}` | yes |
| calibration method | `none` | `none` | yes |
| test rows | `82192` | `82192` | yes |
| test positives | `612` | `612` | yes |
| selection cv log loss | `0.040377` | `0.040377` | yes |
| test Log loss | `0.040113` | `0.040113` | yes |
| test Brier score | `0.007267` | `0.007267` | yes |
| test Brier skill | `0.016691` | `0.016691` | yes |
| test ROC-AUC | `0.726889` | `0.726889` | yes |
| test PR-AUC | `0.042044` | `0.042044` | yes |
| test ECE | `0.000679` | `0.000679` | yes |
| test Accuracy (0.5) | `0.992554` | `0.992554` | yes |
| test Sensitivity (T_youden) | `0.550654` | `0.550654` | yes |
| test Specificity (T_youden) | `0.777629` | `0.777629` | yes |
| test Precision (T_youden) | `0.018238` | `0.018238` | yes |
| held-out states ROC-AUC | `0.733024` | `0.733024` | yes |
