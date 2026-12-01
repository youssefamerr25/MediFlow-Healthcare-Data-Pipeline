# docs/images

## Purpose
Screenshots for the README and the portfolio (Airflow grid, Grafana dashboard).

## Contents
Empty on purpose. The build environment could not run Docker, so **no screenshots were fabricated**.

## How to use
After your first successful run take these screenshots and save them here (PNG, < 500 KB each):
`airflow-grid.png` (DAG grid), `airflow-dq-log.png` (a `quality_checks` task log), `grafana-overview.png` (dashboard).
Windows PowerShell: `Win + Shift + S`. macOS: `Cmd + Shift + 4`. Then add `![Airflow grid](docs/images/airflow-grid.png)` to the README.

## Inputs / Outputs
Input: your screenshots. Output: images shown on GitHub.

## Common errors and fixes
* Image not shown on GitHub: check the file name (case-sensitive) and that it was committed (`git add docs/images`).

## Related folders
[../README.md](../README.md)
