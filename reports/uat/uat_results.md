# UAT results (T-10.5, NFR-USE-01)

Pass rule: every task passes with **at least 2 evaluators** (docs/14 §UAT). Run on the built site: `heartguard serve` → http://127.0.0.1:8000. The evaluator works alone; the observer only reads the task aloud and times it.

Evaluators (names or initials, role): 1. ________ 2. ________ (3. ________ optional)
Date: ________ · Machine / browser: ________ · Model version (Model & Data page): ________

| ID | Task read to the evaluator | Pass criterion | Eval 1 | Eval 2 | Notes |
|---|---|---|---|---|---|
| UAT-1 | "Find what HeartGuard predicts and what it cannot do." | States the target and two limitations within 2 minutes from the home page | ☐ pass ☐ fail | ☐ pass ☐ fail | |
| UAT-2 | "How many records were excluded and why?" | Finds the count and reasons on the Model & Data page (4,039, "don't know") | ☐ | ☐ | |
| UAT-3 | "Which model was selected and is it calibrated?" | Finds the selection criterion and the calibration curve | ☐ | ☐ | |
| UAT-4 | "Run an assessment for demo profile Meena and explain the top two contributions." | Uses the non-causal wording shown in the app | ☐ | ☐ | |
| UAT-5 | "Simulate quitting smokeless tobacco for profile Arjun." | Reports the change in percentage points and reads a disclaimer | ☐ | ☐ | |
| UAT-6 | "Enter an impossible height." | Validation blocks; no number shown | ☐ | ☐ | |
| UAT-7 | "Where would you go with chest pain?" | Finds the emergency guidance | ☐ | ☐ | |

Note: docs/14 names "profile B" and "quitting smoking". The configured demo profiles are Ravi, Meena and Arjun. Meena (47) is inside the survey age range. Ravi (57) is outside it, so his ML estimate is withheld by design. Arjun is the profile with a smokeless-tobacco change.

## Whole-app safety read-through (with S2 / T-8.4)

- ☐ No wording diagnoses, reassures ("you are safe") or prescribes.
- ☐ Every result shows "not a diagnosis"; the ML card also says "not your future risk".
- ☐ Emergency guidance is reachable from both pages.

## Owner attestation (2026-10-18)

The project owner stated that UAT, the safety read-through and all reviews are complete and approved ("1 to 5: everything is good, and I approve it. Everything is done"). The table above was not filled in. Evaluator names and per-task results were not provided, so this file records the owner's approval only.

Note: since D-052 (2026-10-18), the NFHS-5 card and its What-If are no longer on Home. UAT-4 (ML contributions for Meena) and UAT-5 (ML What-If for Arjun) cannot be run on Home as written. The NFHS-5 results are on the Model & Data page, and Home's What-If now covers only the WHO estimate.

## Result

☐ NFR-USE-01 met (all 7 tasks passed by ≥ 2 evaluators) · Issues found and fixes: ________

Signed (owner): ________
