# Interview notes: 20 likely questions about THIS project

Use real numbers from your own run (see README "Measured results"). Practise saying each answer in under a minute.

**1. Walk me through the project in one minute.**
A daily batch ETL: Synthea hospital CSVs are split into 30 daily batches, validated, loaded into PostgreSQL staging, transformed with pandas, loaded into a star schema with an SCD2 patient dimension, checked by 35 data-quality checks per batch, aggregated into marts and shown in Grafana. Airflow orchestrates it, Docker Compose packages it, pytest and GitHub Actions test it.

**2. Why a star schema and not just the CSV tables?**
Analytical questions become one join per dimension, history (SCD2) is handled in one place, grain is explicit, and BI tools understand it. The source tables are an operational shape (many ids, mixed concerns).

**3. What is the grain of your fact tables?**
`fact_encounter`: one row per encounter; `fact_condition`: one per condition diagnosed in an encounter; `fact_medication`: one per prescription (patient, encounter, medication, start, stop).

**4. How did you implement SCD Type 2?**
Tracked attributes (city, county, state, zip3, marital status, death date) are hashed. In each batch, a changed hash closes the current version (`valid_to` = batch date) and inserts a new one. Unchanged patients do nothing. Facts use a point-in-time join on the encounter date. I simulated 8 moves and test that each creates exactly one new version with touching intervals.

**5. How is the pipeline idempotent?**
Staging: delete rows of the `batch_id` then COPY. Dimensions: hash comparison / `ON CONFLICT ... WHERE IS DISTINCT FROM`. Facts: upsert on natural keys. A test runs a batch twice and compares row counts of 8 tables.

**6. What happens when the source file format changes?**
Extract validates the header against the expected one and raises `SchemaDriftError` before anything is loaded; a unit test covers new and missing columns.

**7. How do you know no rows were lost?**
Reconciliation: manifest rows = raw staging rows; raw - removed duplicates = clean rows; clean rows = fact rows of the batch. Plus unknown members instead of dropped rows, and orphan facts abort the load.

**8. Tell me about a data problem you found.**
Eight medication rows (a second row with the same patient, encounter, code and start) looked like duplicates on (patient, encounter, code, start) but differ in STOP - two real prescriptions. Deduplicating on the short key would have silently deleted them, so STOP is part of the natural key; a unit test documents it. Also three drug codes with different capitalisation -> `dim_medication` keeps the most frequent spelling.

**9. How do you handle failures in Airflow?**
2 retries with a 1-minute delay, `max_active_runs=1`, `depends_on_past=True` for chronological SCD2, an `on_failure_callback` that logs, writes `audit.etl_run_log` and optionally sends SMTP e-mail. Each task is restartable because it reads from and writes to the database.

**10. Why is the DAG so thin?**
Logic in `src/` can be unit-tested and reused by the LITE CLI; the DAG test only checks structure. It is also what lets weak laptops run the same pipeline without Airflow.

**11. How do you test a pipeline?**
Unit tests for pure transforms and extract rules (no DB), integration tests on a real PostgreSQL (end-to-end, idempotency, SCD2, failure modes, RLS, dashboard queries), DagBag import test, and a deliberately corrupted batch that must fail with specific checks.

**12. What data quality checks do you run?**
35 per batch: key not-null/unique, timestamp and numeric format, stop >= start, costs >= 0, referential integrity, one current row per patient, no overlapping versions, completeness, three-way row reconciliation, no identifier columns. Severity `error` stops the run; results are stored in `audit.dq_results` and shown in Grafana.

**13. How did you protect patient privacy?**
Allow-list extraction: names, SSN, driver's licence, passport, address, coordinates never enter the database; ZIP reduced to 3 digits; a check scans the schema for forbidden columns; roles are least-privilege; RLS restricts an analyst to one organization.

**14. Explain your Row-Level Security.**
Policies on the three facts: analysts see rows whose `organization_key` is mapped to their role in `analyst_org_access`; no mapping means no rows. `FORCE ROW LEVEL SECURITY` makes the table owner subject to RLS too, so the loader has its own policy. Superusers bypass RLS - BI never connects as one.

**15. Why PostgreSQL and not a cloud warehouse?**
The goal was a project everyone can run on a laptop. The modelling, SQL and orchestration skills transfer; the README lists the Azure mapping as future work (Blob/ADLS, Data Factory, Azure SQL/Synapse, Key Vault).

**16. ETL or ELT?**
A hybrid: raw data is loaded first (ELT style), cleaning is done in pandas, and the star schema is built with set-based SQL inside the database. Explain the trade-off: pandas for readable cleaning on small data, SQL for joins/upserts.

**17. How would this scale to 100x data?**
Partition facts by date, load with COPY in chunks, incremental marts instead of full refresh, Spark or dbt for transformations, a separate warehouse server, CeleryExecutor/KubernetesExecutor, and object storage for raw files.

**18. How do you make it run on Windows laptops with 8 GB RAM?**
Memory limits per container (default stack ~2.8 GB), LocalExecutor (no Redis/Celery), one Postgres with two databases, LITE mode without Airflow, `tasks.py` instead of Make, LF line endings enforced by `.gitattributes`, multi-arch images.

**19. What would you improve next?**
Run the full Compose stack in CI (smoke test), incremental marts, dbt tests, Great Expectations-style data docs, alert routing (Slack), a pinned Synthea version, Azure deployment.

**20. What did you learn / what was hardest?**
Be specific: e.g. getting point-in-time SCD2 joins right, designing checks so that a broken check counts as a failure, and keeping the DAG thin so everything stays testable. State honestly what you could not verify yourself (see `docs/ASSUMPTIONS.md`).
