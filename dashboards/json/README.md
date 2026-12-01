# dashboards/json/

## Purpose
Dashboard definitions.

## Contents
- `hospital_overview.json` - KPIs, top conditions, cost by class, payer vs patient, age/gender, encounters per month, medications, pipeline health

## How to use
Edit in Grafana, then *Export -> JSON* and replace the file (the provisioned copy is read-only, `allowUiUpdates: false`).

## Inputs / Outputs
Input: SQL on `mart.*`. Output: panels.

## Common errors and fixes
- Panels use only `mart.*`: the read-only role cannot read `dwh`.

## Related folders
[../README.md](../README.md)
