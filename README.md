# Synthea Hospital Data Warehouse

[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue) ![Airflow](https://img.shields.io/badge/Airflow-2.10.5-017CEE) ![License](https://img.shields.io/badge/license-MIT-green)

An automated, **idempotent batch ETL pipeline**: synthetic hospital data (**Synthea** CSV export) -> **PostgreSQL** staging -> **star-schema** data warehouse
(SCD Type 2 patient dimension) -> analytics marts -> **Grafana** dashboard. Orchestrated by **Apache Airflow**, containerized with **Docker Compose**,
tested with **pytest**, checked by **GitHub Actions**. Built as the capstone of the DEPI Data Engineering course and designed so teammates with
ordinary Windows laptops (8 GB RAM, no developer tools) can clone and run it.

```mermaid
flowchart LR
    S[Synthea CSV<br/>data/sample] --> B[30 daily batches<br/>+ manifest]
    B --> A[Airflow DAG<br/>9 tasks, retries, alerts]
    A --> ST[(PostgreSQL<br/>stg - raw/clean)]
    ST --> W[(dwh<br/>star schema, SCD2)]
    W --> M[(mart<br/>6 materialized views)]
    M --> G[Grafana]
    A -.-> Q[(audit<br/>run log, DQ results)]
```

## Verification status (please read)

This repository was produced by an automated build in a Linux sandbox **without Docker and without Windows**. Nothing below is claimed beyond what was really run.

| Area | Status | How |
|------|--------|-----|
| Source data | **Real Synthea output** (not fake) | Official Synthea jar, Java 21, seed 42, CSV exporter; headers read from the real files |
| Python code, SQL, SCD2, idempotency, failure modes, RLS | **Executed and passing** | 51 unit + 19 integration tests against a real PostgreSQL 16 |
| Airflow DAG | **Imported and executed** | `DagBag` tests (4) with Airflow 2.10.5 + `airflow dags test` for 2 days (in-process, SQLite metadata). **Not** run through the scheduler/LocalExecutor |
| Grafana dashboard queries | **Executed** (SQL only) | all 13 panel queries run as the read-only role against the loaded marts; Grafana itself was never started |
| `ruff`, YAML/JSON validity, `tasks.py`, `bootstrap_git.py` | **Executed** | lint clean; `bootstrap_git.py` tested in a temporary repo with a temporary identity |
| Docker images, `docker compose up`, memory limits | **Static check only** | YAML parsed + rule tests; image tags not verified against registries |
| GitHub Actions workflow | **Static check only** | YAML parsed; never ran on GitHub |
| Windows | **Not tested** | designed for it (see [docs/windows-guide.md](docs/windows-guide.md)); please run [docs/verification-checklist.md](docs/verification-checklist.md) |

Details and all decisions: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

## Quick start

Needs only **Docker Desktop**, **Git** and (for `tasks.py`) **Python 3.10+**. No Java, PostgreSQL or Airflow on your computer.

Windows PowerShell:
```powershell
git clone https://github.com/OWNER/REPO.git
cd REPO
Copy-Item .env.example .env
py tasks.py up
py tasks.py backfill
```
macOS / Linux:
```bash
git clone https://github.com/OWNER/REPO.git
cd REPO
cp .env.example .env
python3 tasks.py up
python3 tasks.py backfill
```
Then open Airflow at http://localhost:8080 (`admin` / `admin`), add `--dashboard` to `up` for Grafana at http://localhost:3000.
Everything `tasks.py` does is also a plain `docker compose` command: see [docs/getting-started.md](docs/getting-started.md).

| Mode | Start | Containers | Memory limit total | For |
|------|-------|------------|-------------------|-----|
| **FULL** | `tasks.py up` | postgres, airflow-webserver, airflow-scheduler | ~2.8 GB | the real thing (Airflow UI, retries, backfill) |
| FULL + BI | `tasks.py up --dashboard` | + grafana | ~3.2 GB | charts |
| **LITE** | `tasks.py up --lite` | postgres only (+ a short-lived `pipeline` container) | ~0.6 GB (+0.5) | weak machines, same pipeline functions, no Airflow |
| **DEV** | `tasks.py setup-dev` then `tasks.py test` | none | - | unit tests without Docker |

The DAG and the LITE command line call exactly the same functions (`src/hospital_dwh/pipeline.py`).

## What it does

1. `check_files` - batch folder complete, row counts and checksums equal the manifest.
2. `load_staging` - read CSV as text, **fail on schema drift**, **drop all direct identifiers**, `COPY` into `stg.raw_*`.
3. `validate_raw` - 20 data-quality checks (severity `error` stops the run, `warn` is logged).
4. `transform` - types, trimming, de-duplication, `duration_minutes`, `patient_cost`, `age_group`, change hashes -> `stg.clean_*`.
5. `load_dimensions` - Type 1 dimensions and **SCD Type 2** `dim_patient`.
6. `load_facts` - upserts into `fact_encounter`, `fact_condition`, `fact_medication` (grain statements in [docs/star-schema.md](docs/star-schema.md)).
7. `quality_checks` - 15 checks incl. referential integrity and three-way row-count reconciliation.
8. `refresh_marts` - most common conditions, cost by class and organization, payer vs patient share, conditions by age and gender, medications per patient, encounters per day.
9. `notify` - summary log (+ optional SMTP e-mail). Failures: retries, then `on_failure_callback` -> log + audit table + optional e-mail.

Security: least-privilege roles, **Row-Level Security** demo (`tasks.py rls-demo`), no secrets in Git ([docs/security.md](docs/security.md)).

## Measured results

Measured in the build sandbox (1 vCPU Linux, PostgreSQL 16 on the same machine, LITE-style Python CLI, no Docker) - **not** on the reference laptop:

| Metric | Value |
|--------|-------|
| Daily batches loaded | 30 (2026-10-01 .. 2026-10-30), 270 step executions |
| Fact rows loaded | 10,535 (5,201 encounters + 3,320 conditions + 2,014 medications) |
| Patients / SCD2 versions | 113 patients, 121 versions (8 simulated moves) |
| Total runtime for 30 batches | ~20 seconds |
| Data-quality checks | 35 per batch (20 raw + 15 warehouse); 1,050 results stored, 0 failures |
| Tests | 51 unit + 19 integration + 4 DAG tests, all passing |
| Committed sample data | 2.85 MB (7 files) |

## CV bullets (all numbers are measured, see above)

- Built an idempotent batch ETL pipeline (Python, pandas, psycopg, PostgreSQL 16) that loaded 10,535 fact rows from 30 simulated daily Synthea hospital batches into a star-schema warehouse in about 20 seconds.
- Designed a Kimball-style warehouse with an SCD Type 2 patient dimension (121 versions for 113 patients), point-in-time fact lookups and 6 analytics marts, delivered to a provisioned Grafana dashboard.
- Implemented 35 automated data-quality checks per batch (severity-based stop/warn, row-count reconciliation, referential integrity, PII-column scan) with results stored for auditing; a deliberately corrupted batch is proven to fail.
- Orchestrated the pipeline with Apache Airflow 2.10 (retries, backfill, failure callback) in a Docker Compose stack with memory limits, plus 51 unit and 19 integration tests, a GitHub Actions CI matrix, least-privilege roles and Row-Level Security.

## Repository map

```
README.md  tasks.py  docker-compose.yml  .env.example  pyproject.toml
docs/        getting-started, windows-guide, architecture, star-schema, data-dictionary, security, runbook,
             ASSUMPTIONS, LEARNING_GUIDE, interview-notes, verification-checklist, decisions/ (ADRs)
data/        sample/ (committed Synthea CSV), raw/ and incoming/ (generated, git-ignored)
sql/         00_init (roles) 01_staging 02_warehouse 03_marts 04_security 05_load (ETL SQL)
src/hospital_dwh/   config, logging_setup, cli, pipeline + extract/ transform/ load/ quality/ utils/
dags/        hospital_dwh_daily.py        scripts/   batch splitter, patient moves, bootstrap_git, RLS demo
tests/       unit/ integration/ dags/     dashboards/ Grafana provisioning + dashboard JSON
docker/ synthea/ requirements/ .github/
```
Every folder has its own README (purpose, contents, commands for PowerShell and macOS/Linux, common errors).

## Learn from this project

[docs/LEARNING_GUIDE.md](docs/LEARNING_GUIDE.md) walks through every layer with a glossary and self-check questions;
[docs/interview-notes.md](docs/interview-notes.md) has 20 likely interview questions about this project with answers.

## Publish it on your GitHub (project owner)

```powershell
py scripts/bootstrap_git.py --repo YOUR_USERNAME/synthea-hospital-dwh
git remote add origin https://github.com/YOUR_USERNAME/synthea-hospital-dwh.git
git push -u origin main
```
(Create an empty GitHub repository first. The script uses **your** git identity and aborts if `user.name`/`user.email` are not set.)

## Future work

Azure deployment (ADLS Gen2, Data Factory, Azure SQL/Synapse, Key Vault), incremental marts or dbt, running the Compose stack inside CI, a pinned Synthea version.

## License

MIT - see [LICENSE](LICENSE). The data is synthetic.
