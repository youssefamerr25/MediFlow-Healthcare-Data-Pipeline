# dashboards/provisioning/datasources/

## Purpose
Grafana datasource as code.

## Contents
- `datasource.yml` - PostgreSQL, user `grafana_ro`, uid `hospital-wh`

## How to use
Nothing to run. Check in Grafana: *Connections -> Data sources -> Hospital Warehouse -> Save & test* (expected: *Database Connection OK*).

## Inputs / Outputs
Input: env vars. Output: datasource.

## Common errors and fixes
- `password authentication failed`: reset volumes after changing passwords.

## Related folders
[../../README.md](../../README.md)
