# P2 evidence — DHS access (T-2.0) and terms of use (T-2.1)

Recorded 2026-10-17.

## T-2.0 · Access to NFHS-5 India 2019–21

| Item | Value |
|---|---|
| Account | Owner's DHS Program account (dhsprogram.com, "My Dataset Account") |
| Approved project | "HEARTWISE: Educational cardiovascular risk awareness for Indian adults using NFHS-5" (shown on the account's download page) |
| Approved country used | India |
| Survey | NFHS-5, India DHS 2019–21 ("Most Recent DHS") |
| Files downloaded | Individual Recode `IAIR7EDT.zip`, Men's Recode `IAMR7EDT.zip` and (P3) Household Member Recode `IAPR7EDT.zip`, Stata format |
| Download date | 2026-10-17 |

| File | Member | Bytes | SHA-256 | Rows (published) |
|---|---|---|---|---|
| IAIR7EDT.zip | IAIR7EFL.DTA | 384,497,648 | `a67f097e54d2a398ec862e36053aa7e5fa6690821cf21b321995288547471cd6` | 724,115 (724,115 ✓) |
| IAMR7EDT.zip | IAMR7EFL.DTA | 21,149,371 | `4ce9d854ec12d35c5de4a719f3f0b5ae2974797a21d8a779e3d03a2378c941bb` | 101,839 (101,839 ✓) |
| IAPR7EDT.zip (added in P3 for men's height/weight) | IAPR7EFL.DTA | 244,403,841 | `320b7b406d7f826de46af45aef5488c1621a0ab269ffd7ab500aac0b9d0a9b55` | 2,843,917 (2,843,917 ✓) |

The checksums are pinned in `configs/dataset_sources.yaml`; registration and extraction refuse any other file.
Registered copies: `data/raw/nfhs5/<source>/` with `SOURCE.json` (git-ignored, never shared).

Owner action (optional, strengthens the record): save the DHS approval email as `docs/evidence/dhs_approval_email.pdf`.

## T-2.1 · Terms of use and citation

Summary of the DHS Program conditions accepted at registration (official text:
https://dhsprogram.com/data/Terms-of-Use.cfm — the owner confirms this summary against it):

1. The data are used only for the registered research project (HEARTWISE) and its stated purpose.
2. The data are not passed to anyone else or published; others must register with DHS themselves.
   HEARTWISE never commits survey data (`data/` is git-ignored) and the website shows only model outputs and aggregate statistics.
3. No attempt is made to identify any individual, household or enumeration area.
4. Publications and reports using the data cite the survey and are shared with The DHS Program.

**Required citation**

International Institute for Population Sciences (IIPS) and ICF. 2021. *National Family Health Survey (NFHS-5), 2019–21: India.* Mumbai: IIPS. (DHS Final Report FR375, https://dhsprogram.com/publications/publication-FR375-DHS-Final-Reports.cfm)

The website footer and the Model & Data page credit "NFHS-5 India (IIPS / The DHS Program)"; the project report uses the full citation above.
