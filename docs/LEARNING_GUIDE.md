# Learning guide: how this data warehouse works, layer by layer

For beginners. Read it in the order the data flows. Each layer has **What**, **Why**, **How (where in the code)** and 3 self-check questions
(answers at the end). Run the project first (see [getting-started.md](getting-started.md)) and look at every thing you read about.

```
Synthea CSV -> daily batches -> check -> staging (raw) -> validate -> transform (clean) -> dimensions -> facts -> quality -> marts -> dashboard
```

---

## Layer 1 - Source data (Synthea)
**What.** Synthea is a simulator that creates *synthetic* patients with a whole life of encounters (visits), conditions, medications, costs.
**Why.** Real hospital data cannot be put on GitHub. Synthetic data behaves like real data (messy, historical, many tables) with zero privacy risk.
**How.** `data/sample/*.csv` (7 files, 113 patients). `synthea/` regenerates it in Docker. Headers are documented in [data-dictionary.md](data-dictionary.md).

## Layer 2 - Daily batches
**What.** `scripts/split_into_daily_batches.py` cuts the sample into 30 folders `data/incoming/2026-10-01 ... 2026-10-30`, each with a `_manifest.json` (row counts + checksums).
`simulate_patient_changes.py` makes 8 patients move to another city on a later day.
**Why.** Companies receive data every day, not once. Batches let us practise *incremental* loading, *idempotency* and *slowly changing dimensions*.
**How.** A patient and all his/her records land on the same day, so every batch is self-consistent.

## Layer 3 - File check (`check_files`)
**What.** Is the folder there? All 7 files present, not empty, row counts and checksums equal to the manifest?
**Why.** Fail early and cheaply: it is better to stop than to load half a day.
**How.** `extract/files.py`, first Airflow task.

## Layer 4 - Extract and staging (`load_staging`)
**What.** Read the CSVs, **check the header**, keep only allowed columns, `COPY` into `stg.raw_*` tables (all text).
**Why.** Raw staging is a safe landing zone: we keep exactly what arrived. Dropping names/SSN here is *privacy by design*. Failing on a changed header protects us from silently shifted columns (**schema drift**).
**How.** `extract/schemas.py` (the allow-list), `extract/reader.py`, `load/staging.py` (delete the batch's rows, then COPY - this makes a rerun safe).

## Layer 5 - Raw validation (`validate_raw`)
**What.** 20 checks on the raw tables: keys not null and unique, timestamps well-formed, stop >= start, costs numeric and non-negative, source rows = staged rows, all files non-empty.
**Why.** Catch bad data *before* it spreads into the warehouse. Severity `error` stops the run, `warn` is only recorded.
**How.** `quality/checks.py` (a list of `Check` objects with SQL). Results go to `audit.dq_results` and appear in the Airflow task log.

## Layer 6 - Transform (`transform`)
**What.** Types (text -> dates, timestamps, numbers), trimming, de-duplication, derived columns: `duration_minutes`, `patient_cost`, `age_group`, a `row_hash` for change detection, and `row_key` for natural keys. Output: `stg.clean_*`.
**Why.** Business-ready, typed data; all the "pandas work" in one place.
**How.** `transform/clean.py` are *pure functions* (DataFrame in, DataFrame out) - easy to unit-test without a database.

## Layer 7 - Dimensions (`load_dimensions`)
**What.** Descriptive tables: patient, organization, provider, payer, encounter class, condition, medication, date. Most are overwritten when something changes (**Type 1**). `dim_patient` keeps history (**SCD Type 2**).
**Why.** Analysts slice facts by these attributes. SCD2 answers "where did this patient live *at that time*?".
**How.** `sql/05_load/*.sql`. For SCD2 two set-based statements: close changed versions, insert new versions. Unchanged `row_hash` = nothing happens.

## Layer 8 - Facts (`load_facts`)
**What.** Measurable events with a stated **grain**: one row per encounter / condition / medication. Each fact stores *surrogate keys* to the dimensions plus measures (costs, durations).
**Why.** A star schema makes analytical queries simple and fast: one join per dimension.
**How.** `INSERT ... ON CONFLICT DO UPDATE` on natural keys (**upsert**) - rerunning a batch never duplicates rows. Missing dimension rows map to the explicit **unknown member (-1)**; orphan conditions abort the load.

## Layer 9 - Quality gate (`quality_checks`)
**What.** 15 checks on the warehouse: one current version per patient, no overlapping validity intervals, referential integrity, no unknown patients, costs, **row-count reconciliation** (source = staging = warehouse), no identifier columns.
**Why.** Proof that the load is complete and consistent - the check a data engineer is asked about in every interview.

## Layer 10 - Marts (`refresh_marts`)
**What.** Pre-aggregated materialized views in schema `mart`: top conditions, cost by class and organization, payer vs patient share, conditions by age and gender, medications per patient, encounters per day.
**Why.** Dashboards should read small, simple tables, not scan facts.

## Layer 11 - Orchestration (Airflow)
**What.** A **DAG** (directed acyclic graph) of nine tasks, scheduled `@daily`, with retries, `max_active_runs=1`, **backfill** for past days and a failure callback.
**Why.** Something must run the steps in order every day, retry transient failures and tell people when something breaks.
**How.** `dags/hospital_dwh_daily.py` is *thin*: every task calls a function from `pipeline.py`. The LITE command line calls the same functions.

## Layer 12 - Containers (Docker Compose)
**What.** Postgres, Airflow (webserver + scheduler) and optionally Grafana as containers with memory limits and named volumes.
**Why.** "Works on my machine" becomes "works on every machine".

## Layer 13 - Security
**What.** Roles with least privilege, Row-Level Security (an analyst sees only one organization), no secrets in Git.
**Why.** Healthcare data is the most sensitive data there is.

## Layer 14 - Dashboard (Grafana)
**What.** Datasource + dashboard JSON provisioned as code, read-only role. **Why.** Reproducible, reviewable dashboards.

## Layer 15 - Engineering practice (tests, CI, Git)
**What.** pytest unit and integration tests, ruff, GitHub Actions on three operating systems, Conventional Commits. **Why.** This is what makes it a *project* instead of a script.

---

## Glossary

| Term | Meaning |
|------|---------|
| **Grain** | What exactly one row of a fact table represents ("one encounter"). Decide it first. |
| **Fact / dimension** | Facts = events with numbers; dimensions = descriptive context (who, where, when). |
| **Star schema** | A fact table in the middle, dimensions around it. |
| **Surrogate key** | An artificial integer key (`patient_key`) that does not change, unlike business ids. |
| **Natural key** | The id from the source system (`patient_id`, `encounter_id`). |
| **SCD Type 1 / 2** | Overwrite history / keep history as versions with `valid_from`, `valid_to`, `is_current`. |
| **Point-in-time join** | Join a fact to the dimension version that was valid on the event date. |
| **Idempotency** | Running the same job twice gives the same result as running it once. |
| **Upsert** | Insert, or update if the key already exists (`ON CONFLICT DO UPDATE`). |
| **Staging** | A temporary landing area before the warehouse. |
| **ETL / ELT** | Transform before / after loading. Here: E, L (raw), T in Python, L (SQL) - a hybrid. |
| **Batch** | One portion of data processed together (here: one day). |
| **DAG** | The task graph Airflow runs; no cycles. |
| **Backfill** | Running a DAG for past dates. |
| **Unknown member** | The row `-1` in a dimension that receives facts whose lookup failed. |
| **Data quality check** | A query that must return 0 violating rows. |
| **Severity** | `error` stops the pipeline, `warn` only reports. |
| **Reconciliation** | Comparing row counts source vs staging vs warehouse. |
| **RLS** | Row-Level Security: the database filters rows per user. |
| **Least privilege** | Every user gets only the rights needed. |
| **Schema drift** | The source file format changes unexpectedly. |
| **Materialized view** | A stored query result, refreshed on demand. |
| **Manifest** | A file that lists what a batch should contain (rows, checksums). |

---

## Self-check questions

**Layer 1-3.** (1) Why synthetic data? (2) Why are all records of one patient in the same batch? (3) What does the manifest protect against?
**Layer 4-5.** (4) Why is raw staging all text? (5) What happens if Synthea adds a column? (6) Difference between severity `error` and `warn`?
**Layer 6.** (7) Why are transform functions pure? (8) Why is `STOP` part of the medication key? (9) What is `row_hash` for?
**Layer 7-8.** (10) What is the grain of `fact_encounter`? (11) How does a moved patient appear in `dim_patient`? (12) What does `-1` mean?
**Layer 9-10.** (13) Name three quality checks. (14) What is reconciliation? (15) Why materialized views for marts?
**Layer 11-12.** (16) Why `max_active_runs=1` and `depends_on_past`? (17) Why does the DAG only call functions? (18) Why named volumes?
**Layer 13-15.** (19) What does `FORCE ROW LEVEL SECURITY` change? (20) Why can the dashboard role not read `dwh`? (21) What does CI check that your laptop does not?

## Answers

1. No privacy risk, shareable, still realistic and messy. 2. So the batch is self-consistent (encounters find their patient) - no cross-batch references needed. 3. Missing, truncated or edited files (counts + checksums).
4. To keep exactly what arrived; typing errors can then be detected by checks instead of crashing the load. 5. `SchemaDriftError` stops `load_staging` - nothing is loaded until someone reviews the change.
6. `error` stops the run (data is unusable); `warn` is recorded and the run continues. 7. No database or files needed -> fast unit tests, deterministic.
8. Real data has two prescriptions with the same start but different stop; dropping one loses information. 9. Cheap change detection for SCD2: equal hash = no new version.
10. One row per hospital encounter. 11. Two rows: the old version closed (`valid_to` = change date, `is_current` false) and a new current one. 12. Unknown member: a lookup failed but the fact row was kept.
13. e.g. `encounters_stop_after_start`, `referential_integrity_facts`, `row_count_staging_vs_warehouse`. 14. Comparing counts at each stage to prove no row was lost or duplicated.
15. Fast reads for dashboards, computed once per batch. 16. SCD2 needs chronological order; two runs in parallel could create overlapping versions. 17. Testability and the same code in LITE mode.
18. Faster than bind mounts on Windows and no permission problems; data survives container removal. 19. The table owner is also subject to the policies (owners normally bypass RLS).
20. Least privilege: dashboards only need aggregated marts. 21. Other operating systems/Python versions, a clean environment, Docker build, secret scan, repository hygiene.
