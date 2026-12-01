# sql/02_warehouse/

## Purpose
The star schema: dimensions (with the `-1` unknown members and SCD2 `dim_patient`), facts with grain statements, constraints and indexes.

## Contents
- `01_dimensions.sql`, `02_facts.sql`, `03_indexes.sql`

## How to use
Windows PowerShell:

```powershell
py tasks.py psql
SELECT is_current, count(*) FROM dwh.dim_patient WHERE patient_key <> -1 GROUP BY 1;
```

macOS / Linux:

```bash
python3 tasks.py psql
SELECT is_current, count(*) FROM dwh.dim_patient WHERE patient_key <> -1 GROUP BY 1;
```

Expected after the full backfill: `f | 8` and `t | 113`.

## Inputs / Outputs
Input: none. Output: tables filled by `sql/05_load`.

## Common errors and fixes
- Constraint violation on load: a data problem - see the failing check in `py tasks.py dq <date>`.

## Related folders
[../../docs/star-schema.md](../../docs/star-schema.md)
