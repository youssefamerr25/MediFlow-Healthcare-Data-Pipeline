# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: [SemVer](https://semver.org/).

## [1.0.0] - 2026-10-31
### Added
- Batch ETL pipeline: Synthea CSV -> PostgreSQL staging -> star schema (SCD2 patient dimension, 3 facts) -> 6 marts.
- 35 data-quality checks per batch (20 raw + 15 warehouse) with severity, stored in `audit.dq_results`.
- Airflow 2.10.5 DAG `hospital_dwh_daily` (retries, backfill, failure callback, optional SMTP e-mail).
- Docker Compose stack (FULL / LITE / DEV modes), Grafana dashboard as code, Synthea generator container.
- Least-privilege roles and Row-Level Security demo.
- `tasks.py` cross-platform runner, `scripts/bootstrap_git.py`, GitHub Actions CI, documentation and learning guide.
