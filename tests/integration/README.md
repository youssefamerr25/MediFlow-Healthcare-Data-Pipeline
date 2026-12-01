# tests/integration/

## Purpose
End-to-end tests against a real PostgreSQL (fresh database per test module).

## Contents
- `conftest.py`, `test_pipeline_end_to_end.py` (loading, idempotency, SCD2, RLS, marts, dashboard SQL), `test_failure_modes.py` (corrupted batch, schema drift, orphans)

## How to use
Windows PowerShell:

```powershell
# start any PostgreSQL superuser connection, e.g. the project container:
docker compose up -d postgres
$env:TEST_ADMIN_DSN = "postgresql://postgres:local-dev-only-postgres@localhost:5433/postgres"
py -m pytest tests/integration -q
```

macOS / Linux:

```bash
docker compose up -d postgres
export TEST_ADMIN_DSN="postgresql://postgres:local-dev-only-postgres@localhost:5433/postgres"
python3 -m pytest tests/integration -q
```

Expected: `19 passed` (about 40 s). The tests create and drop their own databases; they never touch `warehouse`.

## Inputs / Outputs
Input: `TEST_ADMIN_DSN` (superuser). Output: pass/fail.

## Common errors and fixes
- All tests skipped: connection failed - check port 5433 and the password.

## Related folders
[../../sql/README.md](../../sql/README.md)
