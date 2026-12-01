# data/

## Purpose
All datasets. Only `sample/` is committed; `raw/` and `incoming/` are generated.

## Contents
- `sample/` - 7 real Synthea CSV files (2.85 MB, committed)
- `raw/` - output of `generate-data` (git-ignored)
- `incoming/` - the 30 daily batches (git-ignored)

## How to use
Windows PowerShell:

```powershell
py tasks.py prepare-batches
```

macOS / Linux:

```bash
python3 tasks.py prepare-batches
```

Expected last lines:

```
Created 30 batches in .../data/incoming
8 patient moves simulated in 6 batches.
```

## Inputs / Outputs
Input: `sample/`. Output: `incoming/YYYY-MM-DD/*.csv` + `_manifest.json`.

## Common errors and fixes
- `incoming/` is empty: run `prepare-batches`.
- Do not edit files in `incoming/` by hand - the manifest checksum will fail (on purpose).

## Related folders
[../scripts/README.md](../scripts/README.md), [../docs/data-dictionary.md](../docs/data-dictionary.md)
