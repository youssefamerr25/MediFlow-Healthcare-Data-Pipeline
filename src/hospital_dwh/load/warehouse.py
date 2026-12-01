"""Load: set-based SQL from staging into the star schema (dimensions BEFORE facts)."""
from __future__ import annotations

import logging
from pathlib import Path

import psycopg

from hospital_dwh.utils.db import run_sql_file

logger = logging.getLogger(__name__)


class LoadError(RuntimeError):
    """A load rule was violated (e.g. a fact references an encounter that does not exist)."""


DIMENSION_FILES = (
    "10_dim_organization.sql", "11_dim_provider.sql", "12_dim_payer.sql", "13_dim_encounter_class.sql",
    "14_dim_condition.sql", "15_dim_medication.sql", "20_dim_patient_scd2.sql",
)


def load_dimensions(conn: psycopg.Connection, sql_dir: Path, batch_id: str) -> dict[str, int]:
    params = {"batch_id": batch_id, "effective_date": batch_id}
    affected: dict[str, int] = {}
    for name in DIMENSION_FILES:
        affected[name.removesuffix(".sql")] = run_sql_file(conn, sql_dir / "05_load" / name, params)
        logger.info("%-28s rows affected: %d", name, affected[name.removesuffix(".sql")])
    return affected


_ORPHANS = (
    ("conditions", "stg.clean_conditions"),
    ("medications", "stg.clean_medications"),
)


def load_facts(conn: psycopg.Connection, sql_dir: Path, batch_id: str) -> dict[str, int]:
    """Encounters first; conditions/medications need their encounter. Orphans abort the load (never dropped)."""
    params = {"batch_id": batch_id}
    affected = {"fact_encounter": run_sql_file(conn, sql_dir / "05_load" / "30_fact_encounter.sql", params)}
    for entity, table in _ORPHANS:
        orphans = conn.execute(
            f"SELECT count(*) FROM {table} c WHERE c.batch_id = %(batch_id)s AND NOT EXISTS "  # noqa: S608
            "(SELECT 1 FROM dwh.fact_encounter e WHERE e.encounter_id = c.encounter_id)",
            params,
        ).fetchone()[0]
        if orphans:
            raise LoadError(f"{orphans} {entity} row(s) reference an encounter that does not exist - load aborted")
    affected["fact_condition"] = run_sql_file(conn, sql_dir / "05_load" / "31_fact_condition.sql", params)
    affected["fact_medication"] = run_sql_file(conn, sql_dir / "05_load" / "32_fact_medication.sql", params)
    for name, n in affected.items():
        logger.info("%-16s rows upserted: %d", name, n)
    return affected


def refresh_marts(conn: psycopg.Connection) -> list[str]:
    names = [f"{s}.{m}" for s, m in conn.execute(
        "SELECT schemaname, matviewname FROM pg_matviews WHERE schemaname = 'mart' ORDER BY matviewname").fetchall()]
    for name in names:
        conn.execute(f"REFRESH MATERIALIZED VIEW {name}")  # noqa: S608 - names come from the catalog
        logger.info("Refreshed %s", name)
    return names
