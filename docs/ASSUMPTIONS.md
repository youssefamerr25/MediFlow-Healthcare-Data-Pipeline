# Assumptions, decisions and honesty notes

This file records every decision taken without asking the project owner, and exactly what was and was not verified.

## 1. The data is REAL Synthea output

* Generated in the build sandbox with the official Synthea jar (`master-branch-latest`, build `bd8a52b` (read from the jar's `version.txt` and the run metadata), downloaded from the Synthea GitHub release page),
  Java 21 (Synthea requires Java 17+), `-s 42 -cs 42 -r 20261001 -p 100 Massachusetts`, `exporter.csv.export=true`.
  100 *alive* patients were requested; Synthea also produced the patients that died during the simulation: **113 patients** in total.
* The headers were read from the real files; `docs/data-dictionary.md` and `extract/schemas.py` are built from them. Nothing was invented.
* `master-branch-latest` is a **rolling** release. A newer jar may add columns; the pipeline then stops with `SchemaDriftError` (by design).
  The committed sample under `data/sample/` is the stable input. `python tasks.py generate-data` (Docker) regenerates data the same way,
  but the Dockerized generation itself could **not** be executed in the build sandbox (no Docker there) - the same command line was run with a local Java instead.
* No fake-data fallback was needed, so `scripts/make_fake_sample.py` does not exist.
* Only 7 of Synthea's 18 CSV files are used (patients, encounters, conditions, medications, organizations, providers, payers): 2.85 MB in total (limit 10 MB).

## 2. Modelling decisions

| Topic | Decision | Reason |
|-------|----------|--------|
| Daily batches | A **patient** (with all encounters/conditions/medications) is assigned to exactly one of 30 days (round-robin over SHA-256 of the id). Reference files (organizations, providers, payers) are sent in every batch. | Keeps referential integrity inside a batch; deterministic |
| Batch id | the date `YYYY-MM-DD` = Airflow `ds` | Simple, sortable |
| Event dates | encounters are historical (1941-2026); the batch date is only the *load* date | Synthea has no "arrival day" - honest simulation |
| SCD2 tracked attributes | marital status, city, county, state, zip3, death date | These really change in life; the rest is stable |
| SCD2 timeline | first version valid from `1900-01-01`; changes valid from the batch date; facts use a point-in-time join on the encounter date | Every historic encounter finds a version |
| Out-of-order batches | A change found in a batch older than the current version is **ignored** (documented limitation); the DAG enforces chronological order with `depends_on_past` | Keeps intervals gap/overlap free |
| Medication natural key | `(patient, encounter, code, start, stop)` - **includes STOP** | In the real data 8 extra rows share `(patient, encounter, code, start)` with another row but differ in `STOP`: they are separate prescriptions (e.g. one dispense and a long course), not duplicates. Deduplicating on the shorter key would silently lose 8 rows. |
| Three medication codes with spelling variants | `dim_medication` keeps the most frequent spelling per code (Type 1) | Descriptions differ only in capitalisation |
| Conditions | `is_disorder` = description ends with `(disorder)`; condition marts use disorders only | `conditions.csv` also holds findings like "Educated to high school level" |
| Unknown members | key `-1` in every dimension; unknown **patient** is a data-quality *error*, other unknowns are *warnings* | Never drop rows silently |
| Orphan conditions/medications (encounter missing) | the load **aborts** and rolls back | A fact needs its encounter; dropping would hide the problem |
| Idempotency | staging: delete+COPY per `batch_id`; dimensions: hash comparison; facts: `ON CONFLICT` upsert on natural keys | Re-running any batch changes nothing |
| `age_group` | derived in transform from the birth date and the **event date** (encounter/condition/medication start), not from "today" | Stable over time |
| Marts | materialized views refreshed per batch (not incremental) | 5k rows - simplicity wins |
| Airflow | 2.10.5 (the course lab version), Python 3.11 image, LocalExecutor, `PythonOperator` (no TaskFlow) | Matches the course; thin DAG |
| Time zone | all timestamps are UTC (`timestamptz`) | Synthea writes `Z` times |
| Retries | 2 retries, 1 minute apart (env `DAG_RETRIES`, `DAG_RETRY_DELAY_MINUTES`) | Realistic for transient DB errors |
| Cloud | Azure only as future work (see architecture.md) | Out of scope |

## 3. What was verified, and how

See the table in the README ("Verification status"). In short: Python code, SQL, row-level security and the Airflow DAG tasks were
**executed** against a real PostgreSQL 16 (Linux sandbox); Docker, Docker Compose, GitHub Actions and Windows were **only statically checked**.

## 4. Known limitations

* Docker images, `docker compose up`, the Airflow scheduler with LocalExecutor, Grafana provisioning and the GitHub Actions workflow were **never executed**.
  Image tags (`postgres:16.6`, `grafana/grafana:11.4.0`, `apache/airflow:2.10.5-python3.11`, `eclipse-temurin:17-jre-jammy`, `python:3.11-slim-bookworm`)
  were chosen from knowledge, **not** verified against the registries (Docker Hub was not reachable from the sandbox).
* The Airflow DAG was run with `airflow dags test` (in-process, SQLite metadata) and imported with `DagBag`; the scheduler, LocalExecutor, retries and the failure callback
  path inside a running scheduler were not exercised (the callback function is covered by logic only).
* Memory limits (`mem_limit`) are estimates from Airflow 2.10 experience; measure with `docker stats` (checklist step 15).
* `docker compose config` was not run; the compose file was parsed as YAML and checked by `tests/unit/test_repo_files.py`.
* Performance numbers in the README were measured on a 1-vCPU Linux sandbox with a local PostgreSQL, not on the reference laptop.
* Batches must be loaded in order (see above). Marts are fully recomputed each day.
* The `master-branch-latest` Synthea jar is not pinned by checksum.
