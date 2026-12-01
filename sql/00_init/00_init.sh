#!/usr/bin/env bash
# LOCAL-DEV-ONLY: runs automatically the FIRST time the Postgres data volume is created
# (mounted into /docker-entrypoint-initdb.d). It is sourced by the official entrypoint,
# so it does not need the executable bit.
set -euo pipefail

: "${LOADER_PASSWORD:?missing}" "${AIRFLOW_DB_PASSWORD:?missing}" "${GRAFANA_RO_PASSWORD:?missing}" "${ANALYST_DEMO_PASSWORD:?missing}"
WAREHOUSE_DB="${WAREHOUSE_DB:-warehouse}"

echo "[init] creating roles"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
     -v loader_pw="$LOADER_PASSWORD" -v airflow_pw="$AIRFLOW_DB_PASSWORD" \
     -v grafana_pw="$GRAFANA_RO_PASSWORD" -v analyst_pw="$ANALYST_DEMO_PASSWORD" <<'EOSQL'
SELECT set_config('app.loader_password',  :'loader_pw',  false);
SELECT set_config('app.airflow_password', :'airflow_pw', false);
SELECT set_config('app.grafana_password', :'grafana_pw', false);
SELECT set_config('app.analyst_password', :'analyst_pw', false);
\i /opt/init/00_roles.sql
EOSQL

echo "[init] creating databases (${WAREHOUSE_DB}, airflow)"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<EOSQL
CREATE DATABASE ${WAREHOUSE_DB} OWNER hospital_loader;
CREATE DATABASE airflow OWNER airflow;
REVOKE ALL ON DATABASE ${WAREHOUSE_DB} FROM PUBLIC;
REVOKE ALL ON DATABASE airflow FROM PUBLIC;
GRANT CONNECT ON DATABASE ${WAREHOUSE_DB} TO hospital_loader, hospital_analyst, grafana_ro;
GRANT CONNECT ON DATABASE airflow TO airflow;
EOSQL
echo "[init] done"
