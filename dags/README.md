# dags/

## Purpose
The Airflow DAG.

## Contents
- `hospital_dwh_daily.py` - nine tasks: check_files -> load_staging -> validate_raw -> transform -> load_dimensions -> load_facts -> quality_checks -> refresh_marts -> notify

## How to use
Windows PowerShell:

```powershell
py tasks.py backfill
# Airflow UI: http://localhost:8080  (admin / admin by default)
```

macOS / Linux:

```bash
python3 tasks.py backfill
# Airflow UI: http://localhost:8080  (admin / admin by default)
```

Plain Docker: `docker compose exec airflow-scheduler airflow dags backfill -s 2026-10-01 -e 2026-10-30 --reset-dagruns -y hospital_dwh_daily`.
Expected: a grid of green squares; open `validate_raw` -> Logs to see 20 `PASS` lines, XCom for the summary.

## Inputs / Outputs
Input: logical date `ds` = batch id. Output: loaded batch; XCom summaries.

## Common errors and fixes
- DAG missing in the UI: check import errors in the *DAG Import Errors* banner.
- Tasks wait forever: `depends_on_past=True` - an earlier day failed; fix it first.

## Related folders
[../src/hospital_dwh/README.md](../src/hospital_dwh/README.md), [../tests/dags/README.md](../tests/dags/README.md)
