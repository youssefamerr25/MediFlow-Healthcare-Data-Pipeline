# Verification checklist (for teammates)

The project owner could verify the Python code, SQL, tests and the Airflow DAG on Linux, but **could not run Docker, Docker Compose,
GitHub Actions or Windows**. Please run this checklist on your machine and report every deviation
(GitHub issue with the *Bug report* template, or a message to the owner). Copy the table, fill the last column.

Machine: OS ______  RAM ______  Docker Desktop version ______  Docker memory limit ______

| # | Step (PowerShell: `py tasks.py ...`) | Expected result | OK? / what happened |
|---|------|------|------|
| 1 | `git clone` + `Copy-Item .env.example .env` | `.env` exists | |
| 2 | `py tasks.py prepare-batches` | 30 folders in `data/incoming`, last line `8 patient moves simulated in 6 batches.` | |
| 3 | `py tasks.py test` (after `py tasks.py setup-dev`) | all unit tests pass (see README for the number) | |
| 4 | `py tasks.py lint` | `All checks passed!` | |
| 5 | `docker compose config --quiet` | no output, exit code 0 | |
| 6 | `py tasks.py up` | images build, containers start (3 running + `airflow-init` exited 0) | |
| 7 | open http://localhost:8080 and log in | DAG `hospital_dwh_daily` is listed | |
| 8 | `py tasks.py backfill` | finishes without error; Airflow grid shows green runs | |
| 9 | in Airflow open a `quality_checks` task -> Logs | 15 lines `[DQ warehouse] PASS ...` | |
| 10 | `py tasks.py dq 2026-10-01` | last line `35 checks, 0 failed with severity error.` | |
| 11 | `py tasks.py psql` then `SELECT * FROM mart.v_kpis;` | patients 113, encounters 5201, conditions 3320, medications 2014 | |
| 12 | `SELECT count(*) FROM dwh.dim_patient WHERE patient_key <> -1;` | 121 (113 patients + 8 simulated moves) | |
| 13 | run the same backfill again | counts unchanged (idempotent) | |
| 14 | `py tasks.py up --dashboard`, open http://localhost:3000 | dashboard *Hospital DWH - overview* shows data in all panels | |
| 15 | `docker stats --no-stream` | total memory of the containers < 3.5 GB | |
| 16 | `py tasks.py down`, then `py tasks.py up --lite` and `py tasks.py backfill` | same counts as step 11 | |
| 17 | break something on purpose: add a blank line at the end of `data/incoming/2026-10-05/payers.csv`, run `py tasks.py run-day 2026-10-05 --lite` | fails in `check_files` with `checksum differs from manifest`; then `py tasks.py prepare-batches` restores it | |
| 17b | `py tasks.py rls-demo` | step 2 shows 0 visible encounters, step 3 shows only one organization, step 4 shows `permission denied` errors | |
| 18 | `py tasks.py reset --yes` | containers and volumes removed | |

What to report: the step number, the exact command, the last 30 lines of output, and `py tasks.py status`.
