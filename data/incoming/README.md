# data/incoming/

## Purpose
The daily batches the pipeline reads (git-ignored except this README).

## Contents
- `YYYY-MM-DD/` folders with 7 CSV files + `_manifest.json`
- `_changes.json` - list of simulated patient moves

## How to use
Windows PowerShell:

```powershell
py tasks.py prepare-batches
Get-ChildItem data/incoming | Select-Object -First 3
```

macOS / Linux:

```bash
python3 tasks.py prepare-batches
ls data/incoming | head -3
```

Expected: folders `2026-10-01`, `2026-10-02`, ...

## Inputs / Outputs
Input: `data/sample`. Output: batches read by `check_files`.

## Common errors and fixes
- `Batch folder not found`: run `prepare-batches`.
- `checksum differs from manifest`: a file was edited; recreate with `prepare-batches`.

## Related folders
[../../scripts/README.md](../../scripts/README.md), [../../docs/runbook.md](../../docs/runbook.md)
