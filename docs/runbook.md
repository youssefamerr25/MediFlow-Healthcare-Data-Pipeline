# Runbook: what to do when something fails

## Where to look first

1. `python tasks.py status` - container state and the status of every batch (`audit.batch_state`).
2. Airflow UI -> DAG `hospital_dwh_daily` -> click the red task -> **Logs**.
3. `python tasks.py dq 2026-10-05` - data-quality results of one batch.
4. SQL: `SELECT * FROM audit.etl_run_log WHERE status = 'failed' ORDER BY log_id DESC LIMIT 10;`

## Failure catalogue

| Failing step | Typical message | Meaning | Fix |
|--------------|----------------|---------|-----|
| `check_files` | `Batch folder not found` | batches not created | `python tasks.py prepare-batches` |
| `check_files` | `file missing` / `checksum differs from manifest` | batch incomplete or edited after creation | restore the file or recreate the batch (`prepare-batches`) |
| `load_staging` | `Schema drift in encounters.csv: unexpected columns [...]` | the source layout changed (new Synthea version?) | compare with [data-dictionary.md](data-dictionary.md); update `extract/schemas.py` deliberately; never relax blindly |
| `validate_raw` | `data-quality error(s) ... encounters_stop_after_start` | bad source data | fix the file / ask the data owner; rerun the day |
| `transform` | `ConfigError` / connection errors | wrong `.env` or Postgres down | `python tasks.py logs postgres` |
| `load_facts` | `N conditions row(s) reference an encounter that does not exist` | broken reference in the source | fix the source; nothing was loaded (transaction rolled back) |
| `quality_checks` | `fact_encounter_patient_known` | an encounter references a patient that is not in any batch yet | load the batch that contains the patient first, then rerun |
| any | `connection refused` | Postgres container not healthy | `python tasks.py status`, wait or `python tasks.py logs postgres` |
| Airflow | task stays `queued` | scheduler is down/out of memory | `python tasks.py logs airflow-scheduler`; use LITE mode on weak machines |

## Re-running

* **Any day can be re-run safely** (idempotent): staging rows of the batch are replaced, dimensions compare `row_hash`, facts are upserted by natural key.
  `python tasks.py run-day 2026-10-05` or Airflow: *Clear* the failed task (it re-runs from there).
* **Order matters for SCD2**: batches must be loaded chronologically. The DAG uses `depends_on_past=True`, so a failed day blocks later days on purpose.
  If you must repair an old day, run it **before** later days or accept that a patient change in that old day may be ignored.
* **Backfill all**: `python tasks.py backfill`.

## Start from zero

`python tasks.py reset` deletes database volumes and `data/incoming`. Then `python tasks.py up` and `python tasks.py backfill`.
The initial database setup (roles, databases) only runs when the Postgres volume is created - if you change passwords in `.env` later, reset.

## Alerts

Failures always go to the log and to `audit.etl_run_log` (`step LIKE 'alert:%'`). E-mail is sent only if `SMTP_HOST` and `ALERT_EMAIL_TO` are set in `.env`.
