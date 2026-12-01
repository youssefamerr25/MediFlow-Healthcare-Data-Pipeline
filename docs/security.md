# Security and privacy

## Scope

The data is **synthetic** (Synthea) - there is no real patient. We still build the project as if it were real, because that is what
an employer wants to see: privacy by design, least privilege, no secrets in Git.

## Privacy by design: direct identifiers never enter the database

The extract step reads only the columns listed in `extract/schemas.py` (`keep`). Everything else is dropped **before** the data is copied to PostgreSQL:

| Dropped | Why |
|---------|-----|
| `SSN`, `DRIVERS`, `PASSPORT` | government identifiers |
| `PREFIX`, `FIRST`, `MIDDLE`, `LAST`, `SUFFIX`, `MAIDEN` | person names |
| `ADDRESS`, `LAT`, `LON`, `BIRTHPLACE`, `FIPS` | location precision |
| `ZIP` is reduced to **3 digits** (`zip3`) | quasi-identifier (HIPAA Safe Harbor idea) |
| provider `NAME`, `NPI`, `ADDRESS`; organization/payer `PHONE`, `ADDRESS` | not needed |
| `INCOME`, `HEALTHCARE_EXPENSES`, `HEALTHCARE_COVERAGE` | not needed, sensitive |

The patient key is Synthea's random UUID - a pseudonym. Birth date stays (needed for age groups).
The check **`pii_columns_absent`** scans `information_schema` after every batch and fails the run if a forbidden column name ever appears in `stg`, `dwh` or `mart`;
a test also proves that no SSN-shaped value is present.

## Least-privilege roles

| Role | Can | Cannot |
|------|-----|--------|
| `postgres` (superuser) | create roles/databases once (init script), run `rls-demo` | - (never used by the pipeline or by BI) |
| `hospital_loader` | owns `stg`, `dwh`, `mart`, `audit`; runs the pipeline | create roles, bypass RLS (it has an explicit policy), connect to `airflow` DB |
| `hospital_analyst` (group) | `SELECT` on `dwh.*` and `mart.*` | read `stg`/`audit`, write anything |
| `analyst_demo` (member of `hospital_analyst`) | the same, **restricted by RLS** to its organization(s) | see rows of other organizations |
| `grafana_ro` | `SELECT` on `mart.*` only | touch `dwh`, `stg`, `audit` |
| `airflow` | owns the `airflow` metadata database | access the warehouse database |

`PUBLIC` has no `CONNECT` on either database, and no `CREATE` on schema `public`.

## Row-Level Security (RLS)

* Tables: `fact_encounter`, `fact_condition`, `fact_medication`. Mapping table: `dwh.analyst_org_access(role_name, organization_key)`.
* Policy for analysts: `organization_key IN (SELECT organization_key FROM dwh.analyst_org_access WHERE role_name = current_user)`.
  Conditions and medications are visible only if their encounter is visible. **No mapping row = no rows** (deny by default).
* `FORCE ROW LEVEL SECURITY` is on, so even the **table owner** is subject to RLS (by default owners bypass it). The pipeline user therefore has the explicit policy `loader_all`.
* Superusers and roles with `BYPASSRLS` always bypass RLS - never connect a BI tool as `postgres`.
* Trade-off: the marts are materialized views owned by the loader and aggregate **all** organizations; RLS protects the detailed facts, not the marts. Do not give organization-restricted users access to `mart`.
* Demo: `python tasks.py rls-demo` runs `scripts/demo_rls.sql`. Verified result on the sample data: no mapping -> 0 rows, with the busiest organization -> 510 of 5,201 encounters, `permission denied` for `stg`, `audit` and `DELETE`.

## Secrets

* Passwords live only in `.env` (git-ignored). `.env.example` contains **LOCAL-DEV-ONLY** values for a throw-away local stack.
* CI runs **gitleaks** and fails if a tracked `.env` or a file larger than 5 MB (except `data/sample`) appears. `.pre-commit-config.yaml` has the same hooks.
* Airflow: `FERNET_KEY` and webserver `SECRET_KEY` come from `.env`; `expose_config` is off. Generate your own values for anything beyond a laptop.
* For a real deployment use a secret manager (Docker/Kubernetes secrets, Azure Key Vault) instead of `.env`.

## SQL injection

All values are passed as bind parameters (`%(batch_id)s`). The only string-built SQL uses **constants** from the code (table names in a fixed list), never user input;
`ruff`'s bandit rules (`S608`) are disabled only for those lines with a comment.

## Known limitations

* Passwords in `.env.example` are public by design - change them if the ports are reachable from outside your laptop.
* Postgres traffic between containers is not encrypted (same private Docker network). Grafana/Airflow run over plain HTTP on localhost.
* There is no audit of SELECTs by analysts (only pipeline audit).
