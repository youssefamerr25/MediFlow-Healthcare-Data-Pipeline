# src/hospital_dwh/transform/

## Purpose
Transform: pure pandas functions (types, trimming, de-duplication, derived columns).

## Contents
- `clean.py`

## How to use
Windows PowerShell:

```powershell
py -m pytest tests/unit/test_transform.py -q
```

macOS / Linux:

```bash
python3 -m pytest tests/unit/test_transform.py -q
```

Expected: all pass.

## Inputs / Outputs
Input: raw DataFrames. Output: clean DataFrames + stats `{raw, dedup_removed, clean}`.

## Common errors and fixes
- `NaT`/`NA` values in a load error: always convert with `to_rows()`.

## Related folders
[../load/README.md](../load/README.md)
