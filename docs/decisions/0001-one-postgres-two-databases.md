# ADR 0001: One PostgreSQL container with two databases

**Context.** Teammates have 8 GB laptops. Airflow needs a metadata database; the warehouse needs another.
**Decision.** One `postgres:16.6` container with databases `warehouse` (owner `hospital_loader`) and `airflow` (owner `airflow`), created by an init script on first start.
**Consequences.** Saves ~300 MB RAM versus two containers. Both databases share CPU and disk; the roles are isolated by `CONNECT` privileges. For production, separate servers.
