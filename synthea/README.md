# synthea/

## Purpose
Dockerized Synthea: regenerate the source data without installing Java.

## Contents
- `Dockerfile` (Java 17 JRE + Synthea jar), `generate.sh`

## How to use
Windows PowerShell:

```powershell
py tasks.py generate-data
py tasks.py generate-data --update-sample
```

macOS / Linux:

```bash
python3 tasks.py generate-data
python3 tasks.py generate-data --update-sample
```

Settings (environment variables, defaults): `SYNTHEA_SEED=42`, `SYNTHEA_POPULATION=100`, `SYNTHEA_REFERENCE_DATE=20261001`, `SYNTHEA_STATE=Massachusetts`. Synthea requires Java 17+. The jar is the rolling `master-branch-latest` release, so a future run may produce different columns (the pipeline will then stop with `SchemaDriftError`). **This container was not run in the authoring sandbox** (no Docker); the same options were run with a local Java.

## Inputs / Outputs
Input: environment variables. Output: `data/raw/csv/*.csv` (18 files).

## Common errors and fixes
- Download fails during build: no internet to github.com.
- `OutOfMemoryError`: raise Docker memory to >= 3 GB.

## Related folders
[../data/README.md](../data/README.md)
