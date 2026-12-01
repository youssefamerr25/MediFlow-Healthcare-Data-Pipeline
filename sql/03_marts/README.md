# sql/03_marts/

## Purpose
Analytics marts as materialized views plus pipeline-health views for the dashboard.

## Contents
- `01_marts.sql`: `mv_top_conditions`, `mv_avg_cost_by_class_org`, `mv_payer_vs_patient_cost`, `mv_condition_by_age_gender`, `mv_medications_per_patient`, `mv_encounters_per_day`, `v_kpis`, `v_dq_summary`, `v_batch_status`

## How to use
Windows PowerShell:

```powershell
py tasks.py psql
SELECT condition_description, occurrences FROM mart.mv_top_conditions ORDER BY occurrences DESC LIMIT 5;
```

macOS / Linux:

```bash
python3 tasks.py psql
SELECT condition_description, occurrences FROM mart.mv_top_conditions ORDER BY occurrences DESC LIMIT 5;
```

## Inputs / Outputs
Input: `dwh` tables. Output: refreshed by the `refresh_marts` task after every batch.

## Common errors and fixes
- Empty mart: nothing loaded yet or the refresh step did not run.

## Related folders
[../../dashboards/README.md](../../dashboards/README.md)
