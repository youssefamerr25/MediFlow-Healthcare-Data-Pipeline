# dashboards/provisioning/dashboards/

## Purpose
Tells Grafana where the dashboard JSON files are.

## Contents
- `dashboards.yml` - folder *Hospital DWH*, path `/etc/grafana/dashboards`

## How to use
Nothing to run; Grafana rescans every 60 seconds.

## Inputs / Outputs
Input: JSON files. Output: dashboards in Grafana.

## Common errors and fixes
- Dashboard missing: the JSON folder is not mounted (see `docker-compose.yml`).

## Related folders
[../../json/README.md](../../json/README.md)
