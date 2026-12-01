# src/hospital_dwh/load/

## Purpose
Load: COPY into staging and run the set-based SQL into the star schema.

## Contents
- `staging.py` (COPY, replace-by-batch), `warehouse.py` (dimensions, facts, marts refresh)

## How to use
Windows PowerShell:

```powershell
py tasks.py run-day 2026-10-01 --lite
```

macOS / Linux:

```bash
python3 tasks.py run-day 2026-10-01 --lite
```

Expected: nine `=== step ... OK` log lines.

## Inputs / Outputs
Input: clean DataFrames / staging tables. Output: `dwh.*`.

## Common errors and fixes
- `LoadError: N conditions row(s) reference an encounter that does not exist`: broken reference in the source; nothing was loaded.

## Related folders
[../../../sql/05_load/README.md](../../../sql/05_load/README.md)
