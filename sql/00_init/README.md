# sql/00_init/

## Purpose
Create roles and the two databases on the FIRST start of the Postgres container (superuser, LOCAL-DEV-ONLY passwords from `.env`).

## Contents
- `00_init.sh` - mounted into `/docker-entrypoint-initdb.d/` (sourced by the official entrypoint, no executable bit needed)
- `00_roles.sql` - creates `hospital_loader`, `airflow`, `grafana_ro`, `analyst_demo`, group `hospital_analyst`; mounted separately at `/opt/init/` (a mounted `.sql` in `initdb.d` would be executed without passwords)

## How to use
Runs automatically with `py tasks.py up`. To re-run: `py tasks.py reset` then `up`.

Expected log line: `[init] done` (`py tasks.py logs postgres --no-follow`).

## Inputs / Outputs
Input: environment variables `LOADER_PASSWORD`, `AIRFLOW_DB_PASSWORD`, `GRAFANA_RO_PASSWORD`, `ANALYST_DEMO_PASSWORD`. Output: roles + databases.

## Common errors and fixes
- `Password setting for role ... is missing`: variable absent in `.env`.
- Script not found: the bind mount path changed - check `docker-compose.yml`.

## Related folders
[../04_security/README.md](../04_security/README.md), [../../docs/security.md](../../docs/security.md)
