# Architecture

## Data flow

```mermaid
flowchart LR
    A["Synthea (Docker)<br/>CSV export, seed 42"] --> B["data/sample<br/>7 CSV files, committed"]
    B --> C["scripts/split_into_daily_batches.py<br/>30 daily batches + manifest"]
    C --> D["data/incoming/YYYY-MM-DD/"]
    D --> E["check_files"]
    E --> F["load_staging<br/>extract: header check, drop identifiers<br/>COPY into stg.raw_*"]
    F --> G["validate_raw<br/>20 DQ checks"]
    G --> H["transform<br/>types, dedup, age group, hashes<br/>stg.clean_*"]
    H --> I["load_dimensions<br/>SCD2 + Type 1"]
    I --> J["load_facts<br/>upsert by natural key"]
    J --> K["quality_checks<br/>15 DQ checks"]
    K --> L["refresh_marts<br/>6 materialized views"]
    L --> M["notify"]
    L --> N["Grafana dashboard<br/>(read-only role)"]
    F -.-> Z[("audit.*<br/>run log, batch state, DQ results")]
    G -.-> Z
    K -.-> Z
```

## Components

| Component | Technology | Why |
|-----------|-----------|-----|
| Source data | Synthea (synthetic patients, no privacy risk) | Realistic hospital data that may be shared on GitHub |
| Storage | PostgreSQL 16, **one container, two databases** (`warehouse`, `airflow`) | Saves RAM on an 8 GB laptop |
| Orchestration | Apache Airflow 2.10.5, LocalExecutor | Dependencies, retries, backfill, UI; no Celery/Redis to save memory |
| Code | Python 3.11, pandas 2.1.4, psycopg 3 | `COPY` for fast bulk loading; pandas for transformations |
| Transformations into the star schema | set-based SQL (`sql/05_load`) | The database does joins/upserts best |
| Dashboard | Grafana 11.4 (optional profile) | Provisioned as code |
| Packaging | Docker Compose, multi-arch images | Same stack on Windows, macOS (Apple Silicon) and Linux |
| Quality | pytest, ruff, GitHub Actions | See [verification-checklist.md](verification-checklist.md) |

## One code base, three run modes

```mermaid
flowchart TB
    subgraph logic["src/hospital_dwh/pipeline.py  (the 9 step functions)"]
      S["check_files, load_staging, validate_raw, transform,<br/>load_dimensions, load_facts, quality_checks,<br/>refresh_marts, notify"]
    end
    DAG["FULL: dags/hospital_dwh_daily.py<br/>(Airflow tasks call the steps)"] --> logic
    CLI["LITE: python -m hospital_dwh.cli<br/>(inside the 'pipeline' container)"] --> logic
    TEST["DEV: pytest unit tests<br/>(no Docker)"] --> logic
```

| Mode | Containers | Memory limits | Use it when |
|------|-----------|---------------|-------------|
| FULL | postgres, airflow-webserver, airflow-scheduler (+ one-shot airflow-init) | 640 + 1024 + 1152 MB = 2.8 GB | You want the Airflow UI, retries, backfill |
| FULL + dashboard | + grafana | + 384 MB = 3.2 GB | You want charts |
| LITE | postgres (+ the `pipeline` container only while a command runs) | 640 MB (+512 MB) | Weak laptop; same functions, no Airflow |
| DEV | none | - | Run unit tests, no Docker at all |

## Why each step is a separate task

Each step reads its input from the database and writes its output to the database. That makes every step
**restartable on its own** (Airflow "clear task"), and it is why steps never pass DataFrames to each other.

## Failure handling

* Airflow: `retries=2`, `retry_delay=1 min`, `depends_on_past=True` (SCD2 needs chronological order),
  `max_active_runs=1`, `on_failure_callback` -> log + `audit.etl_run_log` + optional SMTP e-mail.
* Data-quality checks of severity `error` stop the run; `warn` is stored and the run continues.
* Every step writes `audit.etl_run_log`; the batch status lives in `audit.batch_state`
  (`started -> files_ok -> staged -> validated -> transformed -> dims_loaded -> facts_loaded -> quality_ok -> marts_refreshed -> completed | failed`).
* Audit rows are written on **separate connections**, so they survive a rolled-back transaction.

## Future work (not part of the core)

Azure: Blob Storage / ADLS Gen2 for the raw files, Azure Data Factory or Synapse pipelines for orchestration, Azure Database for PostgreSQL
or Synapse as the warehouse, Key Vault for secrets. The code is already 12-factor (all settings come from environment variables), which makes
that move mostly a configuration change.
