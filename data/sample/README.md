# data/sample/

## Purpose
The committed input: a small real Synthea export (seed 42, 100 requested patients -> 113 patients incl. deceased).

## Contents
- `patients.csv` (113 rows)
- `encounters.csv` (5,201)
- `conditions.csv` (3,320)
- `medications.csv` (2,014)
- `organizations.csv`, `providers.csv`, `payers.csv`

## How to use
Windows PowerShell:

```powershell
Get-ChildItem data/sample | Select-Object Name, Length
```

macOS / Linux:

```bash
ls -l data/sample
```

Expected: 7 files, about 2.85 MB in total. Files contain synthetic identifiers (names/SSN are fake) - the pipeline drops them in the extract step.

## Inputs / Outputs
Input for `scripts/split_into_daily_batches.py`. Never modified by the pipeline.

## Common errors and fixes
- To regenerate: `py tasks.py generate-data --update-sample` (Docker needed). A newer Synthea may change headers -> `SchemaDriftError` (by design).

## Related folders
[../../docs/data-dictionary.md](../../docs/data-dictionary.md), [../../synthea/README.md](../../synthea/README.md)
