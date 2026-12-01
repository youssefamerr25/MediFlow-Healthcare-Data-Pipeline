# docker/

## Purpose
Dockerfiles for the images built locally.

## Contents
- `airflow/Dockerfile` - Airflow 2.10.5 + our dependencies (with the official constraints file)
- `pipeline/Dockerfile` - Python 3.11 for LITE mode

## How to use
Windows PowerShell:

```powershell
docker compose build airflow-init pipeline
```

macOS / Linux:

```bash
docker compose build airflow-init pipeline
```

Base images are multi-arch (amd64/arm64); no platform is forced. **Not built in the authoring sandbox** - CI job `docker` builds them.

## Inputs / Outputs
Input: `requirements/`. Output: images `hospital-dwh-airflow:2.10.5`, `hospital-dwh-pipeline:1.0.0`.

## Common errors and fixes
- `pip` fails to download constraints: no internet / proxy.
- Different Python version: the constraints URL contains `3.11` - keep it in sync with the base image.

## Related folders
[../requirements/README.md](../requirements/README.md)
