# sql/01_staging/

## Purpose
Schemas, audit tables and the staging tables (raw = text, clean = typed).

## Contents
- `01_schemas_and_audit.sql` - `etl_run_log`, `batch_state`, `dq_results`
- `02_raw_tables.sql` - `stg.raw_*` (mirror the CSV, no identifiers)
- `03_clean_tables.sql` - `stg.clean_*` (typed, de-duplicated)

## How to use
Windows PowerShell:

```powershell
py tasks.py psql
SELECT batch_id, status FROM audit.batch_state ORDER BY 1 LIMIT 3;
```

macOS / Linux:

```bash
python3 tasks.py psql
SELECT batch_id, status FROM audit.batch_state ORDER BY 1 LIMIT 3;
```

Expected after a load: `2026-10-01 | completed`.

## Inputs / Outputs
Input: none. Output: staging structures; rows are replaced per `batch_id`.

## Common errors and fixes
- `relation ... does not exist`: run `py tasks.py up` (init-db) first.

## Related folders
[../../src/hospital_dwh/load/README.md](../../src/hospital_dwh/load/README.md)
