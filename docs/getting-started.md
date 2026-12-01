# Getting started

> Every command below is shown for **Windows PowerShell** and for **macOS / Linux**.
> Windows users: read [windows-guide.md](windows-guide.md) once (Docker Desktop + WSL2 setup).

## 0. What you need

| Tool | Needed for | Check |
|------|-----------|-------|
| Docker Desktop (WSL2 backend on Windows) | FULL and LITE mode | `docker --version` and `docker compose version` |
| Git | cloning, committing | `git --version` |
| Python 3.10+ | only `tasks.py` and the two batch scripts | Windows: `py --version` - macOS/Linux: `python3 --version` |

No Java, PostgreSQL or Airflow on your computer. Reference machine: 4 cores, 8 GB RAM, Docker limited to ~4 GB.

## 1. Clone and configure

```powershell
# Windows PowerShell
git clone https://github.com/OWNER/REPO.git
cd REPO
Copy-Item .env.example .env
```
```bash
# macOS / Linux
git clone https://github.com/OWNER/REPO.git
cd REPO
cp .env.example .env
```
`.env` holds LOCAL-DEV-ONLY passwords and the host ports (Postgres 5433, Airflow 8080, Grafana 3000). Change a port only if it is taken.

## 2. Pick a run mode

| Mode | Command (PowerShell: use `py tasks.py ...`; macOS/Linux: `python3 tasks.py ...`) | Plain Docker equivalent |
|------|------|------|
| **FULL** (Postgres + Airflow) | `python tasks.py up` | `docker compose up -d --build` |
| **FULL + Grafana** | `python tasks.py up --dashboard` | `docker compose --profile dashboard up -d --build` |
| **LITE** (Postgres + Python CLI) | `python tasks.py up --lite` | `docker compose up -d --build postgres` then `docker compose run --rm --build pipeline init-db` |
| **DEV** (unit tests, no Docker) | `python tasks.py setup-dev` then `python tasks.py test` | `python -m venv .venv`, install `requirements/dev.txt`, `python -m pytest tests/unit` |

`tasks.py` prints every command before running it, so you can always copy it.

## 3. Create the daily batches (first time only)

`python tasks.py up` does this automatically when `data/incoming/` is empty. By hand:

```powershell
py scripts/split_into_daily_batches.py
py scripts/simulate_patient_changes.py
```
```bash
python3 scripts/split_into_daily_batches.py
python3 scripts/simulate_patient_changes.py
```
No Python on the host? Use a container:
```powershell
docker run --rm -v "${PWD}:/work" -w /work python:3.11-slim-bookworm sh -c "python scripts/split_into_daily_batches.py && python scripts/simulate_patient_changes.py"
```
```bash
docker run --rm -v "$(pwd):/work" -w /work python:3.11-slim-bookworm sh -c "python scripts/split_into_daily_batches.py && python scripts/simulate_patient_changes.py"
```
Expected: 30 lines like `2026-10-01: patients=  4 encounters=  ...` and `8 patient moves simulated in 6 batches.`

## 4. Load the data (backfill)

```powershell
py tasks.py backfill
```
```bash
python3 tasks.py backfill
```
Plain Docker: FULL mode `docker compose exec airflow-scheduler airflow dags backfill -s 2026-10-01 -e 2026-10-30 --reset-dagruns -y hospital_dwh_daily`;
LITE mode `docker compose run --rm pipeline backfill`.

Load a single day: `python tasks.py run-day 2026-10-01`. Check its data-quality results: `python tasks.py dq 2026-10-01`
(expected last line: `35 checks, 0 failed with severity error.`).

## 5. Look at the results

* **Airflow UI** (FULL): http://localhost:8080, user/password from `.env` (default `admin` / `admin`). Open `hospital_dwh_daily`
  -> *Grid*: nine green tasks per day. Click a task -> **Logs** (each data-quality check is printed with PASS/FAIL) and **XCom** (summary).
* **Grafana** (`--dashboard`): http://localhost:3000, folder *Hospital DWH* -> *Hospital DWH - overview*.
* **SQL**: `python tasks.py psql` then e.g. `SELECT * FROM mart.v_kpis;`
  Expected after the full backfill: patients 113, encounters 5201, conditions 3320, medications 2014.
* **Row-level security demo**: `python tasks.py psql` then paste `scripts/demo_rls.sql` (see [security.md](security.md)).

## 6. Stop / reset

```
python tasks.py down      # stop, keep data
python tasks.py reset     # delete containers + database volumes + data/incoming
```
Plain Docker: `docker compose --profile dashboard --profile lite --profile tools down` (add `--volumes` to delete data).

## 7. Put it on YOUR GitHub (project owner only)

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
py scripts/bootstrap_git.py --repo YOUR_USERNAME/synthea-hospital-dwh
git remote add origin https://github.com/YOUR_USERNAME/synthea-hospital-dwh.git
git push -u origin main
```
`bootstrap_git.py` makes ~11 Conventional-Commit commits authored by **you** (it aborts if your git identity is not set) and replaces the
`OWNER/REPO` placeholder in the README badge and links. Create the empty repository on GitHub first (no README, no licence).
Try `py scripts/bootstrap_git.py --dry-run` to see the plan.
