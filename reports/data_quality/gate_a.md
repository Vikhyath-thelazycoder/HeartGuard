# Gate A — Data acquisition and provenance (P2, T-2.4)

**Decision: PASSED** — approved by the project owner on 2026-10-17.

## Sources (T-2.0, T-2.1)

NFHS-5 India 2019–21 (IIPS and ICF, 2021), obtained from The DHS Program under the approved project
"HeartGuard: Educational cardiovascular risk awareness for Indian adults using NFHS-5".
Access, terms of use and citation: [docs/evidence/P2_dhs_access_and_terms.md](../../docs/evidence/P2_dhs_access_and_terms.md).

| Source | Archive | SHA-256 (pinned in configs/dataset_sources.yaml) |
|---|---|---|
| Women's recode (IR) | IAIR7EDT.zip → IAIR7EFL.DTA | `a67f097e54d2a398ec862e36053aa7e5fa6690821cf21b321995288547471cd6` |
| Men's recode (MR) | IAMR7EDT.zip → IAMR7EFL.DTA | `4ce9d854ec12d35c5de4a719f3f0b5ae2974797a21d8a779e3d03a2378c941bb` |

## Counts (T-2.3)

| | Women | Men | Total |
|---|---|---|---|
| Records extracted | 724,115 | 101,839 | 825,954 |
| Published count | 724,115 | 101,839 | match |
| Duplicate respondent keys | 0 | 0 | 0 |
| Columns extracted (feature schema v0) | 40 | 36 | — |
| Target "currently has heart disease" = yes | 5,331 | 789 | 6,120 |
| Target = no | 715,225 | 100,570 | 815,795 |
| Target = don't know (excluded) | 3,559 | 480 | 4,039 |
| Target missing | 0 | 0 | 0 |
| **Usable labelled records** | **720,556** | **101,359** | **821,915** |

Unweighted "yes" share: 0.74% women, 0.78% men. Survey-weighted: 0.72% women, 1.05% men; rising with age
in both (women 15–24 0.32% → 45–49 1.52%; men 15–24 0.41% → 45–54 2.14%).
Extract manifests: `data/interim/nfhs5_women_extract.json`, `data/interim/nfhs5_men_extract.json` (git-ignored).

## Record-count rule (D-045, supersedes D-003)

There is no fixed record-count target. **All 821,915 usable labelled records are used.** Only rows whose
heart-disease answer is "don't know" (or missing) are excluded. No sampling down, duplication, synthetic
rows or other-source rows.

## Notes for P3 onwards

- Class balance: about 1 positive per 134 negatives; handled in P4/P5 (stratified 70/10/10/10 split, D-05;
  class weights; evaluation by PR-AUC and calibration, never accuracy alone).
- Age coverage: women 15–49, men 15–54. The ML component describes adults under about 55.
- The target is self-reported current heart disease (prevalence, not 10-year incidence): it is not a personal
  risk prediction (R-03).
- Results are reported for women and men separately as well as combined (P6).

## Checks (GATES.md G1–G5, 2026-10-17)

| Check | Result |
|---|---|
| G1 config contracts | 13 passed |
| G2 synthetic register/extract, tamper and limit rejections | 26 passed |
| G3 `heartguard data` CLI | register and extract available |
| G4 ruff, format, mypy, fast suite | P2-FAST-CHECKS-OK (188 passed) |
| G5 real extracts: provenance re-hash, columns, counts | 1 passed |
