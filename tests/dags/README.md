# tests/dags/

## Purpose
Airflow DAG integrity tests (DagBag import, structure, retries, callbacks).

## Contents
- `test_dag_integrity.py`

## How to use
Windows PowerShell:

```powershell
py -m pip install -r requirements/airflow-ci.txt --constraint https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt
py -m pytest tests/dags -q
```

macOS / Linux:

```bash
python3 -m pip install -r requirements/airflow-ci.txt --constraint https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt
python3 -m pytest tests/dags -q
```

Expected: `4 passed`. Skipped automatically when Airflow is not installed.

## Inputs / Outputs
Input: `dags/`. Output: pass/fail.

## Common errors and fixes
- Install errors: always use the official constraints file matching your Python version (3.11 here).

## Related folders
[../../dags/README.md](../../dags/README.md)
