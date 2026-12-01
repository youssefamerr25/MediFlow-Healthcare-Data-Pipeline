# src/hospital_dwh/

## Purpose
The pipeline package: configuration, logging, CLI and the nine pipeline steps.

## Contents
- `config.py` (env-based settings), `logging_setup.py`, `cli.py`, `pipeline.py` (the 9 steps shared by DAG and CLI)
- `extract/`, `transform/`, `load/`, `quality/`, `utils/`

## How to use
Windows PowerShell:

```powershell
docker compose run --rm pipeline --help
```

macOS / Linux:

```bash
docker compose run --rm pipeline --help
```

Commands: `init-db`, `run-batch`, `step`, `backfill`, `dq`, `status`. Example: `docker compose run --rm pipeline run-batch --batch 2026-10-01`.

## Inputs / Outputs
Input: `WH_*` environment variables, batches. Output: warehouse rows, audit rows, logs.

## Common errors and fixes
- `WH_PASSWORD is empty`: create `.env` (containers) or export `WH_PASSWORD` (host).

## Related folders
[../../dags/README.md](../../dags/README.md)
