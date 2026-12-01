# src/hospital_dwh/extract/

## Purpose
Extract: check files, validate headers, read CSV as text, drop identifiers.

## Contents
- `schemas.py` (expected headers, allow-list `keep`), `reader.py`, `files.py`

## How to use
Windows PowerShell:

```powershell
py -m pytest tests/unit/test_extract.py -q
```

macOS / Linux:

```bash
python3 -m pytest tests/unit/test_extract.py -q
```

Expected: `8 passed`.

## Inputs / Outputs
Input: one batch folder. Output: DataFrames (lower-case column names) + source row counts.

## Common errors and fixes
- `SchemaDriftError`: header differs from `schemas.py` - see `docs/runbook.md`.
- `MissingFileError`: a CSV is missing.

## Related folders
[../transform/README.md](../transform/README.md)
