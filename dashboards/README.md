# dashboards/

## Purpose
Grafana as code: provisioning (datasource, dashboard provider) and the dashboard JSON.

## Contents
- `provisioning/` - datasource and dashboard provider
- `json/hospital_overview.json` - 13 panels

## How to use
Windows PowerShell:

```powershell
py tasks.py up --dashboard
# open http://localhost:3000  (admin / admin by default)
```

macOS / Linux:

```bash
python3 tasks.py up --dashboard
# open http://localhost:3000  (admin / admin by default)
```

Plain Docker: `docker compose --profile dashboard up -d --build`. Every panel query was executed against the real marts as the read-only role `grafana_ro` in the integration tests; Grafana itself was not started.

## Inputs / Outputs
Input: the `mart` schema. Output: a dashboard.

## Common errors and fixes
- Empty panels: run the backfill first.
- Datasource error: `GRAFANA_RO_PASSWORD` in `.env` must match the one used when the Postgres volume was created (`py tasks.py reset`).

## Related folders
[../sql/03_marts/README.md](../sql/03_marts/README.md)
