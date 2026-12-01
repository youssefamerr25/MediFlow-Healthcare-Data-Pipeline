# docker/airflow/

## Purpose
Image for Airflow (webserver, scheduler, init).

## Contents
- `Dockerfile`

## How to use
Windows PowerShell:

```powershell
docker compose build airflow-init
```

macOS / Linux:

```bash
docker compose build airflow-init
```

## Inputs / Outputs
Input: `requirements/airflow-image.txt`. Output: image `hospital-dwh-airflow:2.10.5`.

## Common errors and fixes
- Dependency conflict: only add packages that are compatible with the Airflow constraints file.

## Related folders
[../README.md](../README.md)
