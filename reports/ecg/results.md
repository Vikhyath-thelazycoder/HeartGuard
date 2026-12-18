# HeartGuard ECG evaluation · 18 December 2026

**Experimental only.** The broad irregular-rhythm flag fired on 42.3% and 46.9% of externally annotated normal windows. This limits its usefulness for screening. Do not use this result to initiate an emergency alert or to rule out illness. Device performance is unknown.

## Training and evaluation

The [source inventory](../../docs/02_DATASET_RESEARCH.md#13-revision-5--ecg-data-for-p20-t-201-checked-2026-12-18) describes the three public datasets. We verified 215 local files against their SHA-256 manifest. CinC 2017 contains 8,528 recordings. With seed 20261218, the stratified split assigned 5,969 to training, 853 to validation and 1,706 to test. There are no participant IDs, so the split cannot guarantee different people across partitions.

We used at most 30 seconds per recording. Signals were resampled to 250 Hz, filtered at 0.5–40 Hz in both directions and scaled by median absolute deviation. The XGBoost model uses 20 rhythm and morphology features. The 1D CNN used clipped, zero-padded traces downsampled by two. Both used inverse-frequency weighting. The CNN ran for 25 epochs with seed 7. The selected epoch was 21. Early stopping on validation log loss selected 467 boosting rounds. All 853 validation classes matched the exported trees after removing the extra rounds. The preliminary 0.786 validation figure is superseded.

| Split and method | N F1 | A F1 | O F1 | Noise F1 | Mean N/A/O F1 |
|---|---:|---:|---:|---:|---:|
| Validation, CNN | .857 | .701 | .623 | .652 | .727 |
| Validation, XGBoost | .871 | .795 | .683 | .615 | .783 |
| Test, XGBoost | .876 | .806 | .671 | .541 | .784 |

The selected tree model scored 80.25% accuracy. The recording bootstrap 95% interval for mean F1 was 0.761–0.807 (200 replicates, seed 23). The approximately 0.83 reference in [the project configuration](../../configs/ecg.yaml) comes from a different hidden challenge set. A direct ranking is inappropriate.

| Actual / predicted | Normal | AF | Other | Noise |
|---|---:|---:|---:|---:|
| Normal | 901 | 6 | 93 | 15 |
| AF | 4 | 127 | 20 | 1 |
| Other | 132 | 26 | 308 | 17 |
| Noise | 5 | 4 | 14 | 33 |

## External checks

| Dataset | Eligible records | 30 s windows | AF windows | AF sensitivity | AF specificity | Normal flagged A or O |
|---|---:|---:|---:|---:|---:|---:|
| MIT-BIH Arrhythmia | 47 | 2,319 | 226 | 99.56% | 97.09% | 42.26% |
| MIT-BIH AF | 23 | 27,814 | 11,064 | 93.75% | 97.41% | 46.93% |

AF metrics count only A as positive. The app also flags O. Noise counts as unflagged. We used non-overlapping first-channel windows entirely within a rhythm annotation and excluded paced rhythms. Record 107 provided no eligible windows. The local external report groups MITDB records 201 and 202 together following the 202 header, giving 46 eligible subject groups. AFDB groups are by record. The table pools windows, so longer records contribute more observations. Lead placement, signal quality, annotation conventions and patient mix differ across datasets.

Against 101,823 annotated beats from 48 MITDB records, detector sensitivity was 98.82% and positive predictivity was 99.53% (150 ms tolerance, first and last second of each window excluded). Beat detection and rhythm classification are separate tasks.

## Reproduction and remaining evidence

The [CLI](README.md) writes counts.json, model_comparison.json, evaluation.json, external.json and detector.json locally. Preserve evaluation.json. The CLI refuses a second evaluation or retraining in this study. The selected UBJ checkpoint SHA-256 is `4844ec9317bd2c165bfeaf9d62fa446a3b2068fd7160cffc481087b0be51df5e`.

The Kotlin and API fixtures use two deliberately selected training examples, A00001 and A00005, from Clifford et al., [PhysioNet/CinC 2017](https://physionet.org/content/challenge-2017/1.0.0/), ODC-BY 1.0. We resampled and converted them to simulated 12-bit counts. They demonstrate implementation agreement only. **Pending phone and kit** — compare 3–5 real AD8232 traces, lead loss, interrupted transfer and noisy repeats. Keep these traces local and outside training.
