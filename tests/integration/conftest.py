"""Integration fixtures: a fresh PostgreSQL database per test module.

Needs a PostgreSQL superuser connection, configured with TEST_ADMIN_DSN
(default: postgresql://postgres:postgres@localhost:5432/postgres). Tests are skipped when it is unreachable.
"""
from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path

import psycopg
import pytest

from hospital_dwh.config import get_settings

ROOT = Path(__file__).resolve().parents[2]
ADMIN_DSN = os.environ.get("TEST_ADMIN_DSN", "postgresql://postgres:postgres@localhost:5432/postgres")
PASSWORDS = {"loader": "test-loader-pw", "airflow": "test-airflow-pw", "grafana": "test-grafana-pw",
             "analyst": "test-analyst-pw"}


def _admin() -> psycopg.Connection:
    return psycopg.connect(ADMIN_DSN, autocommit=True, connect_timeout=5)


@pytest.fixture(scope="session")
def admin_available():
    try:
        with _admin():
            pass
    except psycopg.Error as exc:
        pytest.skip(f"PostgreSQL admin connection not available ({exc.__class__.__name__}); set TEST_ADMIN_DSN")


@pytest.fixture(scope="session", autouse=True)
def roles(admin_available):
    """Create the cluster-wide roles once (same SQL file the Docker init script uses)."""
    sql = (ROOT / "sql" / "00_init" / "00_roles.sql").read_text(encoding="utf-8")
    with _admin() as conn:
        for key, setting in (("loader", "loader"), ("airflow", "airflow"), ("grafana", "grafana"),
                             ("analyst", "analyst")):
            conn.execute("SELECT set_config(%s, %s, false)", (f"app.{setting}_password", PASSWORDS[key]))
        conn.execute(sql)


def make_database(prefix: str = "hospital_test") -> tuple[str, dict]:
    name = f"{prefix}_{uuid.uuid4().hex[:8]}"
    with _admin() as conn:
        conn.execute(f'CREATE DATABASE "{name}" OWNER hospital_loader')
        conn.execute(f'REVOKE ALL ON DATABASE "{name}" FROM PUBLIC')
        conn.execute(f'GRANT CONNECT ON DATABASE "{name}" TO hospital_loader, hospital_analyst, grafana_ro')
    host_port = psycopg.conninfo.conninfo_to_dict(ADMIN_DSN)
    env = {
        "WH_HOST": host_port.get("host", "localhost"), "WH_PORT": str(host_port.get("port", 5432)),
        "WH_DB": name, "WH_USER": "hospital_loader", "WH_PASSWORD": PASSWORDS["loader"],
    }
    return name, env


def drop_database(name: str) -> None:
    with _admin() as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture()
def new_db(incoming_dir, tmp_path):
    """Factory: returns Settings for a brand-new empty database whose incoming dir is a private copy."""
    created: list[str] = []

    def factory(copy_batches: list[str] | None = None, init: bool = True):
        name, env = make_database()
        created.append(name)
        target = tmp_path / f"incoming_{len(created)}"
        target.mkdir()
        for batch in copy_batches or []:
            shutil.copytree(incoming_dir / batch, target / batch)
        env["INCOMING_DIR"] = str(target)
        env["SIMULATION_START_DATE"] = "2026-10-01"
        settings = get_settings({**env, "PROJECT_ROOT": str(ROOT)})
        if init:
            from hospital_dwh import pipeline
            pipeline.init_db(settings)
        return settings

    yield factory
    for name in created:
        drop_database(name)


@pytest.fixture(scope="module")
def full_load(tmp_path_factory, admin_available, roles):
    """One database with ALL 30 batches loaded - shared by the tests of a module (read-only use!)."""
    import subprocess
    import sys

    from hospital_dwh import pipeline

    incoming = tmp_path_factory.mktemp("incoming_full")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "split_into_daily_batches.py"), "--out", str(incoming),
                    "--start-date", "2026-10-01", "--days", "30"], check=True, capture_output=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "simulate_patient_changes.py"), "--incoming",
                    str(incoming)], check=True, capture_output=True)
    name, env = make_database("hospital_full")
    env.update(INCOMING_DIR=str(incoming), SIMULATION_START_DATE="2026-10-01", PROJECT_ROOT=str(ROOT))
    settings = get_settings(env)
    pipeline.init_db(settings)
    for i in range(30):
        batch = f"2026-10-{i + 1:02d}"
        pipeline.run_batch(batch, settings, run_id="test-full")
    yield settings, incoming
    drop_database(name)
