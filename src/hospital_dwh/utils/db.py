"""Small PostgreSQL helpers built on psycopg 3."""
from __future__ import annotations

import logging
from pathlib import Path

import psycopg

from hospital_dwh.config import ConfigError, Settings

logger = logging.getLogger(__name__)

STATEMENT_SEPARATOR = "-- ###"
DDL_FOLDERS = ("01_staging", "02_warehouse", "03_marts", "04_security")


def connect(settings: Settings, autocommit: bool = False) -> psycopg.Connection:
    if not settings.wh_password:
        raise ConfigError("WH_PASSWORD is empty - copy .env.example to .env (or export WH_PASSWORD).")
    return psycopg.connect(autocommit=autocommit, **settings.conninfo())


def split_statements(sql_text: str) -> list[str]:
    """Split a parameterised .sql file into statements on lines that are exactly '-- ###'."""
    parts, current = [], []
    for line in sql_text.splitlines():
        if line.strip() == STATEMENT_SEPARATOR:
            parts.append("\n".join(current))
            current = []
        else:
            current.append(line)
    parts.append("\n".join(current))
    return [p.strip() for p in parts if p.strip()]


def run_sql_file(conn: psycopg.Connection, path: Path, params: dict | None = None) -> int:
    """Execute a .sql file. Returns the total number of rows affected (for DML)."""
    text = path.read_text(encoding="utf-8")
    if params is None:
        conn.execute(text)  # no parameters -> simple protocol -> several statements allowed
        return 0
    affected = 0
    for statement in split_statements(text):
        cur = conn.execute(statement, params)
        affected += max(cur.rowcount, 0)
    return affected


def apply_ddl(conn: psycopg.Connection, sql_dir: Path) -> list[str]:
    """Apply sql/01..04 in order. Every file is idempotent, so this can run on every start."""
    applied: list[str] = []
    for folder in DDL_FOLDERS:
        for path in sorted((sql_dir / folder).glob("*.sql")):
            logger.info("Applying %s/%s", folder, path.name)
            run_sql_file(conn, path)
            applied.append(f"{folder}/{path.name}")
    return applied


def fetch_value(conn: psycopg.Connection, query: str, params: dict | None = None):
    row = conn.execute(query, params).fetchone()
    return None if row is None else row[0]
