# ADR 0002: Thin DAG, logic in `src/`

**Context.** Logic written inside a DAG file is hard to test and cannot run without Airflow (weak laptops, CI).
**Decision.** The DAG only calls the nine functions of `hospital_dwh.pipeline`; the LITE command line calls the same functions. Each step reads/writes the database, so it is restartable alone.
**Consequences.** Unit and integration tests need no Airflow; LITE mode is trivial; the DAG test only checks structure. Passing data between tasks through the database costs a little I/O.
