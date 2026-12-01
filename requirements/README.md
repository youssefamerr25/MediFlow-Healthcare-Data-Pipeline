# requirements/

## Purpose
Pinned Python dependencies.

## Contents
- `base.txt` (runtime), `dev.txt` (tests, ruff), `airflow-ci.txt` (CI DagBag test), `airflow-image.txt` (Airflow image)

## How to use
Windows PowerShell:

```powershell
py -m pip install -r requirements/dev.txt
```

macOS / Linux:

```bash
python3 -m pip install -r requirements/dev.txt
```

`pandas==2.1.4` and `numpy==1.26.4` equal the pins of Airflow 2.10.5's constraints file for Python 3.11/3.12, so they install together.

## Inputs / Outputs
Input: PyPI. Output: a working environment.

## Common errors and fixes
- Upgrading pandas breaks the Airflow image build: stay inside Airflow's constraints.

## Related folders
[../docker/README.md](../docker/README.md)
