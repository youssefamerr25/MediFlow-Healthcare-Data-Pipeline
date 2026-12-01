# .github/workflows/

## Purpose
The GitHub Actions workflow `ci.yml`.

## Contents
- `ci.yml` - jobs `python-matrix` (3 OS x Python 3.11/3.12: ruff, unit tests, `tasks.py` smoke test), `integration` (PostgreSQL service, integration + DagBag tests), `docker` (build images, `docker compose config`), `repo-hygiene` (file size, tracked `.env`, gitleaks)

## How to use
Run the same checks locally:

Windows PowerShell:

```powershell
py tasks.py setup-dev
py tasks.py lint
py tasks.py test
docker compose --profile dashboard --profile lite --profile tools config --quiet
```

macOS / Linux:

```bash
python3 tasks.py setup-dev
python3 tasks.py lint
python3 tasks.py test
docker compose --profile dashboard --profile lite --profile tools config --quiet
```

Expected: `All checks passed!`, unit tests green, no output from `docker compose config`.

**Status:** this workflow was only validated as YAML; it has not run on GitHub yet.

## Inputs / Outputs
Input: repository content. Output: pass/fail per job.

## Common errors and fixes
- `docker compose config` fails with `required variable ... is missing`: create `.env` (the workflow does `cp .env.example .env`).
- Integration job cannot connect: the Postgres service needs `TEST_ADMIN_DSN`.

## Related folders
[../../docs/verification-checklist.md](../../docs/verification-checklist.md)
