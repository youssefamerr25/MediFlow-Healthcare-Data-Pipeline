# tests/

## Purpose
All automated tests.

## Contents
- `unit/` - no database (51 tests)
- `integration/` - real PostgreSQL (19 tests)
- `dags/` - Airflow DagBag (4 tests, needs Airflow)
- `conftest.py` - batch fixture

## How to use
Windows PowerShell:

```powershell
py tasks.py setup-dev
py tasks.py test
```

macOS / Linux:

```bash
python3 tasks.py setup-dev
python3 tasks.py test
```

Expected: `51 passed`.

## Inputs / Outputs
Input: the sample data. Output: pass/fail.

## Common errors and fixes
- Integration tests are skipped when PostgreSQL is unreachable (set `TEST_ADMIN_DSN`).

## Related folders
[unit/README.md](unit/README.md), [integration/README.md](integration/README.md), [dags/README.md](dags/README.md)
