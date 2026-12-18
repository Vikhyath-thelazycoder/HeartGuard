# IEEE review copy and submission checklist

The editable draft and rendered PDF stay in the authors’ local workspace.

The December 18 review copy preserves the original drafts. It adds the mortality and ECG studies, narrows the claims about hardware, and separates software verification from physical measurements. The paper remains a draft.

| Claim | Evidence | Interpretation |
|---|---|---|
| 821,915 labelled records, ROC-AUC 0.7269, geographic 0.7330 | [NFHS-5 model card](../final_evaluation/model_card.md) | Existing self-reported disease |
| WHO chart reproduction | [Gate R](../../GATES.md) | Formula agreement, separate from clinical validation |
| 10-year mortality C-index 0.815 and 0.822, NHANES III 0.834 and 0.842 | [Survival report](../survival/results.md) | US linked follow-up, external calibration drift |
| ECG validation, test and external rates | [ECG results](../ecg/results.md) | Per-window limitations apply |
| Latency of local API endpoints | [Benchmarks](../benchmarks/benchmarks.md) | Excludes phone and push latency |
| Alarm logic, consent, deletion, relay | [Gate M](../iot/gate_m.md) | Local and scripted checks only |
| Table VII bench observations | [Measurement protocol](../iot/README.md) | Earlier observations require original logs before submission. Omit unsupported rows if the logs are unavailable. |

All three figure PNGs were regenerated in a temporary directory on 18 December. Each matched the corresponding original file byte for byte. This checks reproducibility of the plot script. The underlying claims still need author review.

## Before submission

- [ ] Obtain measured bias, RMSE, controlled fall outcomes, wear hours, false alarms and device-to-phone and caregiver latency. Record denominators, exclusions and consent. Exclude simulated fixtures.
- [ ] Verify each inherited table and literature citation against its original source. Confirm author names, affiliations, contributions, ethics and permissions.
- [ ] Review the high external normal-window flag rate and avoid claims of clinical readiness.
- [ ] Resolve OQ-19 with the owner. Check venue scope, deadlines, fees, anonymity, page limit, formatting, disclosures and PDF validation against the chosen call.
- [ ] Obtain author approval before any submission. No paper has been submitted.
