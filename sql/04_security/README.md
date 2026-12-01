# sql/04_security/

## Purpose
Least-privilege grants and Row-Level Security.

## Contents
- `01_security.sql`

## How to use
Windows PowerShell:

```powershell
py tasks.py rls-demo
```

macOS / Linux:

```bash
python3 tasks.py rls-demo
```

Expected: no mapping -> `0` visible encounters; with the busiest organization -> `510` of 5201; `permission denied` for `stg`, `audit` and `DELETE`.

## Inputs / Outputs
Input: roles from `00_init`. Output: grants and policies.

## Common errors and fixes
- Analyst sees 0 rows: normal until a row exists in `dwh.analyst_org_access`.
- Superuser sees everything: superusers bypass RLS - use `SET ROLE`.

## Related folders
[../../docs/security.md](../../docs/security.md), [../../scripts/README.md](../../scripts/README.md)
