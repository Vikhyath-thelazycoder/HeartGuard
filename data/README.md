# data/

Local survey data. **Everything in this directory except this README is gitignored** and must never be committed or shared.

| Directory | Contents | Written by |
|---|---|---|
| `raw/` | NFHS-5 DHS zips exactly as downloaded (checksummed on registration) | `heartguard data register` |
| `interim/` | Extracted, column-selected Parquet | `heartguard data extract` |
| `processed/` | Validated, cleaned, harmonised Parquet with split assignment | `heartguard data build` |

Access to NFHS-5 microdata requires DHS Program registration (see `docs/02_DATASET_RESEARCH.md`). Tests that need these files are marked `requires_data` and are skipped when `processed/` is absent.

## Registering and extracting (T-2.3)

After downloading the Stata (`…DT.ZIP`) archives from the DHS Program:

```bash
heartguard data register --source nfhs5_women_ir --file ~/Downloads/IAIR7EDT.ZIP
heartguard data register --source nfhs5_men_mr   --file ~/Downloads/IAMR7EDT.ZIP
heartguard data extract
```

`register` copies the zip to `raw/nfhs5/<source>/` and writes `SOURCE.json` (SHA-256, size, archive member). `extract` re-checks the checksum, reads only the variables in `configs/feature_schema.yaml`, and writes `interim/nfhs5_<women|men>_extract.parquet` plus a `.json` manifest with counts. It stops with an error if the row count differs from the published count until that difference is reviewed at Gate A. File names above follow DHS conventions; use the names you actually downloaded.
