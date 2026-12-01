#!/usr/bin/env python3
"""Cross-platform task runner (standard library only). Works on Windows PowerShell, macOS and Linux.

Run `python tasks.py --help` (on Windows you can also type `py tasks.py --help`).
Every command is only a thin wrapper around plain `docker compose` / `python` commands, which are printed
before they run, so you can always copy them and run them yourself (see docs/getting-started.md).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
VENV = ROOT / ".venv"
SERVICE_WEB = "airflow-webserver"
SERVICE_SCHED = "airflow-scheduler"
DAG_ID = "hospital_dwh_daily"


# ----------------------------------------------------------------------------- helpers
def read_env() -> dict[str, str]:
    """Minimal .env parser (KEY=VALUE, # comments)."""
    values: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    return values


def ensure_env() -> None:
    if not ENV_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        print("Created .env from .env.example (LOCAL-DEV-ONLY passwords). Edit it if a port is already in use.")


def run(cmd: list[str], check: bool = True, capture: bool = False, env: dict | None = None):
    print("$ " + " ".join(cmd))
    merged = {**os.environ, **(env or {})}
    result = subprocess.run(cmd, cwd=ROOT, check=False, text=True, capture_output=capture, env=merged)
    if check and result.returncode != 0:
        if capture and result.stdout:
            print(result.stdout)
        if capture and result.stderr:
            print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    return result


def docker_available() -> bool:
    if shutil.which("docker") is None:
        print("Docker was not found. Install Docker Desktop (https://www.docker.com/products/docker-desktop/) "
              "and start it, then try again.", file=sys.stderr)
        return False
    return True


def compose(*args: str, check: bool = True, capture: bool = False):
    ensure_env()
    return run(["docker", "compose", *args], check=check, capture=capture)


def python_for_dev() -> str:
    """The virtual environment's python if `setup-dev` was run, else the current interpreter."""
    candidate = VENV / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
    return str(candidate) if candidate.exists() else sys.executable


def wait_for_service_healthy(service: str, timeout: int = 240) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = compose("ps", "--format", "{{.Name}} {{.Health}} {{.State}}", service, check=False, capture=True)
        out = (res.stdout or "").strip()
        if "healthy" in out and "unhealthy" not in out:
            return
        time.sleep(5)
    raise SystemExit(f"{service} did not become healthy within {timeout}s. Check: python tasks.py logs {service}")


# ----------------------------------------------------------------------------- commands
def cmd_env(args) -> None:
    ensure_env()
    print(f".env is ready at {ENV_FILE}")


def cmd_prepare_batches(args) -> None:
    """Create data/incoming/YYYY-MM-DD/ batches (stdlib only, runs on the host)."""
    env = read_env()
    start = args.start_date or env.get("SIMULATION_START_DATE", "2026-10-01")
    days = str(args.days or env.get("SIMULATION_DAYS", "30"))
    out = args.out or str(ROOT / "data" / "incoming")
    run([sys.executable, "scripts/split_into_daily_batches.py", "--out", out, "--days", days, "--start-date", start])
    run([sys.executable, "scripts/simulate_patient_changes.py", "--incoming", out])


def ensure_batches() -> None:
    incoming = ROOT / "data" / "incoming"
    if not incoming.is_dir() or not any(p.is_dir() for p in incoming.iterdir()):
        print("No daily batches found - creating them from data/sample ...")
        cmd_prepare_batches(argparse.Namespace(start_date=None, days=None, out=None))


def cmd_up(args) -> None:
    if not docker_available():
        raise SystemExit(1)
    ensure_env()
    ensure_batches()
    if args.mode == "lite":
        compose("up", "-d", "--build", "postgres")
        wait_for_service_healthy("postgres")
        compose("run", "--rm", "--build", "pipeline", "init-db")
        print("\nLITE mode is ready. Next:  python tasks.py backfill   (or: python tasks.py run-day 2026-10-01)")
        return
    flags = ["--profile", "dashboard"] if args.dashboard else []
    compose(*flags, "up", "-d", "--build")
    env = read_env()
    print("\nStack started. It takes ~1-2 minutes until Airflow is ready.")
    print(f"  Airflow : http://localhost:{env.get('AIRFLOW_HOST_PORT', '8080')}  (user/password from .env, default admin/admin)")
    if args.dashboard:
        print(f"  Grafana : http://localhost:{env.get('GRAFANA_HOST_PORT', '3000')}  (default admin/admin)")
    print("Next:  python tasks.py backfill")


def cmd_down(args) -> None:
    if docker_available():
        compose("--profile", "dashboard", "--profile", "lite", "--profile", "tools", "down")


def cmd_status(args) -> None:
    if not docker_available():
        raise SystemExit(1)
    compose("ps", "--all")
    res = compose("ps", "--status", "running", "--services", check=False, capture=True)
    if "postgres" in (res.stdout or ""):
        compose("run", "--rm", "pipeline", "status", check=False)


def _full_mode_running() -> bool:
    res = compose("ps", "--status", "running", "--services", check=False, capture=True)
    return SERVICE_SCHED in (res.stdout or "")


def cmd_backfill(args) -> None:
    """Run all daily batches. FULL mode -> Airflow backfill; LITE mode (or --lite) -> Python CLI."""
    if not docker_available():
        raise SystemExit(1)
    ensure_batches()
    env = read_env()
    start = date.fromisoformat(env.get("SIMULATION_START_DATE", "2026-10-01"))
    days = int(env.get("SIMULATION_DAYS", "30"))
    end = start + timedelta(days=days - 1)
    if args.lite or not _full_mode_running():
        print("Running in LITE mode (python CLI inside a container).")
        compose("run", "--rm", "pipeline", "backfill")
        return
    compose("exec", SERVICE_SCHED, "airflow", "dags", "backfill", "-s", start.isoformat(), "-e", end.isoformat(),
            "--reset-dagruns", "-y", DAG_ID)


def cmd_run_day(args) -> None:
    if not docker_available():
        raise SystemExit(1)
    ensure_batches()
    if args.lite or not _full_mode_running():
        compose("run", "--rm", "pipeline", "run-batch", "--batch", args.date)
    else:
        compose("exec", SERVICE_SCHED, "airflow", "dags", "backfill", "-s", args.date, "-e", args.date,
                "--reset-dagruns", "-y", DAG_ID)


def cmd_dq(args) -> None:
    if docker_available():
        compose("run", "--rm", "pipeline", "dq", "--batch", args.date)


def cmd_psql(args) -> None:
    if not docker_available():
        raise SystemExit(1)
    env = read_env()
    user = args.user or "hospital_loader"
    passwords = {"hospital_loader": env.get("LOADER_PASSWORD", ""), "analyst_demo": env.get("ANALYST_DEMO_PASSWORD", ""),
                 "grafana_ro": env.get("GRAFANA_RO_PASSWORD", ""), "postgres": env.get("POSTGRES_SUPERUSER_PASSWORD", "")}
    compose("exec", "-e", f"PGPASSWORD={passwords.get(user, '')}", "postgres", "psql", "-h", "127.0.0.1", "-U", user,
            "-d", env.get("WAREHOUSE_DB", "warehouse"))


def cmd_rls_demo(args) -> None:
    """Run scripts/demo_rls.sql as the Postgres superuser inside the warehouse database."""
    if not docker_available():
        raise SystemExit(1)
    ensure_env()
    env = read_env()
    cmd = ["docker", "compose", "exec", "-T", "-e", f"PGPASSWORD={env.get('POSTGRES_SUPERUSER_PASSWORD', '')}", "postgres",
           "psql", "-h", "127.0.0.1", "-U", "postgres", "-d", env.get("WAREHOUSE_DB", "warehouse"), "-f", "-"]
    print("$ " + " ".join(cmd[:5]) + " ... < scripts/demo_rls.sql")
    with (ROOT / "scripts" / "demo_rls.sql").open("rb") as fh:
        raise SystemExit(subprocess.run(cmd, cwd=ROOT, stdin=fh, check=False).returncode)


def cmd_logs(args) -> None:
    if docker_available():
        compose("logs", "--tail", "100", *(["-f"] if not args.no_follow else []), *([args.service] if args.service else []))


def cmd_setup_dev(args) -> None:
    """DEV mode: create .venv and install the test/lint dependencies (needs only Python 3.10+)."""
    if not VENV.exists():
        run([sys.executable, "-m", "venv", str(VENV)])
    py = python_for_dev()
    run([py, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    run([py, "-m", "pip", "install", "--quiet", "-r", "requirements/dev.txt"])
    print("DEV environment ready. Try:  python tasks.py test")


def cmd_test(args) -> None:
    """DEV mode: unit tests only (no Docker, no database). Add --all to include integration tests."""
    py = python_for_dev()
    target = ["tests"] if args.all else ["tests/unit"]
    run([py, "-m", "pytest", "-q", *target, *args.pytest_args])


def cmd_lint(args) -> None:
    py = python_for_dev()
    run([py, "-m", "ruff", "check", "."])


def cmd_generate_data(args) -> None:
    """Regenerate Synthea data with Docker (no Java on your computer) into data/raw/csv/."""
    if not docker_available():
        raise SystemExit(1)
    (ROOT / "data" / "raw").mkdir(parents=True, exist_ok=True)
    compose("--profile", "tools", "run", "--rm", "--build", "synthea")
    if args.update_sample:
        sample = ROOT / "data" / "sample"
        for name in ("patients", "encounters", "conditions", "medications", "organizations", "providers", "payers"):
            shutil.copyfile(ROOT / "data" / "raw" / "csv" / f"{name}.csv", sample / f"{name}.csv")
        print("data/sample/ was replaced. Re-create the daily batches with:  python tasks.py prepare-batches")
    else:
        print("New files are in data/raw/csv/. Add --update-sample to copy the 7 needed files into data/sample/.")


def cmd_reset(args) -> None:
    """Delete containers AND volumes (all database data) and the generated batches."""
    if not args.yes:
        answer = input("This deletes the database volumes and data/incoming. Type 'yes' to continue: ")
        if answer.strip().lower() != "yes":
            raise SystemExit("Cancelled.")
    if docker_available():
        compose("--profile", "dashboard", "--profile", "lite", "--profile", "tools", "down", "--volumes")
    shutil.rmtree(ROOT / "data" / "incoming", ignore_errors=True)
    (ROOT / "data" / "incoming").mkdir(parents=True, exist_ok=True)
    print("Reset done. Start again with: python tasks.py up")


def cmd_clean(args) -> None:
    """Remove caches (never touches data/ or the database)."""
    for pattern in ("__pycache__", ".pytest_cache", ".ruff_cache", "*.egg-info", "htmlcov"):
        for path in ROOT.rglob(pattern):
            if ".venv" in path.parts or ".git" in path.parts:
                continue
            shutil.rmtree(path, ignore_errors=True)
    for log in ROOT.glob("logs"):
        shutil.rmtree(log, ignore_errors=True)
    print("Caches removed.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tasks.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", metavar="command", required=True)

    s = sub.add_parser("env", help="create .env from .env.example if missing")
    s.set_defaults(fn=cmd_env)
    s = sub.add_parser("prepare-batches", help="create the 30 daily batches in data/incoming (no Docker needed)")
    s.add_argument("--start-date")
    s.add_argument("--days", type=int)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_prepare_batches)
    s = sub.add_parser("up", help="start the stack (FULL by default)")
    s.add_argument("--mode", choices=["full", "lite"], default="full")
    s.add_argument("--lite", dest="mode", action="store_const", const="lite", help="shortcut for --mode lite")
    s.add_argument("--dashboard", action="store_true", help="also start Grafana")
    s.set_defaults(fn=cmd_up)
    s = sub.add_parser("down", help="stop everything (data is kept)")
    s.set_defaults(fn=cmd_down)
    s = sub.add_parser("status", help="containers + batch status")
    s.set_defaults(fn=cmd_status)
    s = sub.add_parser("backfill", help="load all 30 daily batches")
    s.add_argument("--lite", action="store_true", help="force the Python CLI even if Airflow is running")
    s.set_defaults(fn=cmd_backfill)
    s = sub.add_parser("run-day", help="load ONE batch, e.g. run-day 2026-10-01")
    s.add_argument("date")
    s.add_argument("--lite", action="store_true")
    s.set_defaults(fn=cmd_run_day)
    s = sub.add_parser("dq", help="print data-quality results of a batch, e.g. dq 2026-10-01")
    s.add_argument("date")
    s.set_defaults(fn=cmd_dq)
    s = sub.add_parser("psql", help="open a psql shell in the warehouse database")
    s.add_argument("--user", choices=["hospital_loader", "analyst_demo", "grafana_ro", "postgres"])
    s.set_defaults(fn=cmd_psql)
    s = sub.add_parser("rls-demo", help="run the row-level-security demo (scripts/demo_rls.sql)")
    s.set_defaults(fn=cmd_rls_demo)
    s = sub.add_parser("logs", help="show container logs")
    s.add_argument("service", nargs="?")
    s.add_argument("--no-follow", action="store_true")
    s.set_defaults(fn=cmd_logs)
    s = sub.add_parser("setup-dev", help="DEV mode: create .venv + install test dependencies")
    s.set_defaults(fn=cmd_setup_dev)
    s = sub.add_parser("test", help="DEV mode: run unit tests (add --all for integration tests)")
    s.add_argument("--all", action="store_true")
    s.add_argument("pytest_args", nargs="*")
    s.set_defaults(fn=cmd_test)
    s = sub.add_parser("lint", help="run ruff")
    s.set_defaults(fn=cmd_lint)
    s = sub.add_parser("generate-data", help="regenerate Synthea data in Docker")
    s.add_argument("--update-sample", action="store_true", help="copy the 7 needed files into data/sample")
    s.set_defaults(fn=cmd_generate_data)
    s = sub.add_parser("reset", help="delete containers, volumes and generated batches")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_reset)
    s = sub.add_parser("clean", help="remove caches")
    s.set_defaults(fn=cmd_clean)
    return p


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 10):  # noqa: UP036 - friendly message instead of a SyntaxError-like crash
        print("Python 3.10 or newer is required for tasks.py", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)
    args.fn(args)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
