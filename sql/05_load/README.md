# sql/05_load/

## Purpose
The parameterised set-based SQL the pipeline runs: dimensions first, then facts.

## Contents
- `10`-`15_dim_*.sql` (Type 1 upserts)
- `20_dim_patient_scd2.sql` (two statements separated by `-- ###`)
- `30`-`32_fact_*.sql` (upserts by natural key)

## How to use
Not run by hand. They are executed by `load_dimensions` / `load_facts` with the parameters `%(batch_id)s` and `%(effective_date)s`.

To see the effect:

Windows PowerShell:

```powershell
py tasks.py run-day 2026-10-01 --lite
py tasks.py dq 2026-10-01
```

macOS / Linux:

```bash
python3 tasks.py run-day 2026-10-01 --lite
python3 tasks.py dq 2026-10-01
```

## Inputs / Outputs
Input: `stg.clean_*` rows of one batch. Output: `dwh.*` rows.

## Common errors and fixes
- `there is no parameter $1`: a `%` inside a statement must be written `%%` when parameters are used.

## Related folders
[../../src/hospital_dwh/load/README.md](../../src/hospital_dwh/load/README.md)
