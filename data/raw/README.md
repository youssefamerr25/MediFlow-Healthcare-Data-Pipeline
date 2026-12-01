# data/raw/

## Purpose
Output folder of the Synthea generator container (git-ignored except this README).

## Contents
- `csv/` and `metadata/` appear after `generate-data`

## How to use
Windows PowerShell:

```powershell
py tasks.py generate-data
```

macOS / Linux:

```bash
python3 tasks.py generate-data
```

Expected: `[synthea] done: 18 CSV files written to ./data/raw/csv` (takes a few minutes).

## Inputs / Outputs
Input: environment variables `SYNTHEA_*`. Output: raw Synthea CSV files.

## Common errors and fixes
- Out of memory: give Docker at least 3 GB for this one-off job.
- Empty folder is normal until you run it.

## Related folders
[../../synthea/README.md](../../synthea/README.md)
