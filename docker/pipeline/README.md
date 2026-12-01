# docker/pipeline/

## Purpose
Small image for LITE mode (no Airflow).

## Contents
- `Dockerfile` - entrypoint `python -m hospital_dwh.cli`

## How to use
Windows PowerShell:

```powershell
docker compose run --rm --build pipeline --help
```

macOS / Linux:

```bash
docker compose run --rm --build pipeline --help
```

## Inputs / Outputs
Input: `requirements/base.txt`. Output: image `hospital-dwh-pipeline:1.0.0`.

## Common errors and fixes
- Code changes not visible: code is bind-mounted; rebuild only for dependency changes.

## Related folders
[../README.md](../README.md)
