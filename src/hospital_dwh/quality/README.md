# src/hospital_dwh/quality/

## Purpose
Data-quality checks with severity, stored in `audit.dq_results`.

## Contents
- `checks.py` - 20 raw checks + 15 warehouse checks

## How to use
Windows PowerShell:

```powershell
py tasks.py dq 2026-10-01
```

macOS / Linux:

```bash
python3 tasks.py dq 2026-10-01
```

Expected last line: `35 checks, 0 failed with severity error.`

## Inputs / Outputs
Input: a batch id. Output: rows in `audit.dq_results`; `DataQualityError` if an `error` check fails.

## Common errors and fixes
- A broken check SQL is reported as a failed check (never a silent pass).

## Related folders
[../../../tests/integration/README.md](../../../tests/integration/README.md)
