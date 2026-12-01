# dashboards/provisioning/

## Purpose
Files Grafana reads at startup.

## Contents
- `datasources/`, `dashboards/`

## How to use
Mounted read-only to `/etc/grafana/provisioning` by `docker-compose.yml`. Restart Grafana after changes: `docker compose --profile dashboard restart grafana`.

## Inputs / Outputs
Input: environment variables (`WAREHOUSE_DB`, `GRAFANA_RO_PASSWORD`). Output: datasource + dashboards.

## Common errors and fixes
- Provisioning ignored: YAML indentation error - validate with `py -c "import yaml,sys;yaml.safe_load(open(sys.argv[1]))" file.yml`.

## Related folders
[../README.md](../README.md)
