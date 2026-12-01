# src/

## Purpose
Python source code (src-layout). The only package is `hospital_dwh`.

## Contents
- `hospital_dwh/` - the pipeline package

## How to use
Windows PowerShell:

```powershell
py tasks.py setup-dev
py -m pip list | Select-String pandas
```

macOS / Linux:

```bash
python3 tasks.py setup-dev
python3 -m pip list | grep pandas
```

Code is bind-mounted into the containers (`PYTHONPATH=/opt/project/src`), so edits apply without rebuilding images.

## Inputs / Outputs
Input: CSV batches + environment variables. Output: rows in PostgreSQL.

## Common errors and fixes
- `ModuleNotFoundError: hospital_dwh`: set `PYTHONPATH=src` (pytest does it for you via `pyproject.toml`).

## Related folders
[../tests/README.md](../tests/README.md)
