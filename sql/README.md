# sql/

## Purpose
All SQL: roles/databases, schemas, tables, marts, security and the ETL load statements.

## Contents
- `00_init/` - run once by the Postgres container (superuser)
- `01_staging/` - schemas, audit tables, raw and clean staging tables
- `02_warehouse/` - dimensions, facts, indexes
- `03_marts/` - materialized views
- `04_security/` - privileges + Row-Level Security
- `05_load/` - parameterised ETL statements run by the pipeline

## How to use
Windows PowerShell:

```powershell
py tasks.py psql
\dn
SELECT * FROM mart.v_kpis;
```

macOS / Linux:

```bash
python3 tasks.py psql
\dn
SELECT * FROM mart.v_kpis;
```

Expected `\dn`: schemas `audit`, `dwh`, `mart`, `stg`, `public`. `init-db` applies folders 01-04 in order and is idempotent.

## Inputs / Outputs
Input: a PostgreSQL connection as `hospital_loader`. Output: schemas and tables.

## Common errors and fixes
- `permission denied`: wrong role - use `--user hospital_loader`.
- Changed `00_init` has no effect: it only runs when the Postgres volume is created (`py tasks.py reset`).

## Related folders
[../docs/star-schema.md](../docs/star-schema.md), [../src/README.md](../src/README.md)
