"""Audit trail written with SHORT, SEPARATE autocommit connections.

Why separate connections? If the main transaction fails and rolls back, the audit rows describing the
failure must survive - otherwise we would lose exactly the information we need.
"""
from __future__ import annotations

import json
import logging

from hospital_dwh.config import Settings
from hospital_dwh.utils.db import connect

logger = logging.getLogger(__name__)


def start_step(settings: Settings, run_id: str, batch_id: str | None, step: str) -> int:
    with connect(settings, autocommit=True) as conn:
        row = conn.execute(
            "INSERT INTO audit.etl_run_log (run_id, batch_id, step, status) VALUES (%s, %s, %s, 'running') "
            "RETURNING log_id",
            (run_id, batch_id, step),
        ).fetchone()
        return int(row[0])


def finish_step(settings: Settings, log_id: int, status: str, rows_in=None, rows_out=None, message=None) -> None:
    with connect(settings, autocommit=True) as conn:
        conn.execute(
            "UPDATE audit.etl_run_log SET status = %s, finished_at = now(), rows_in = %s, rows_out = %s, "
            "message = %s WHERE log_id = %s",
            (status, rows_in, rows_out, (message or "")[:4000], log_id),
        )


def log_event(settings: Settings, run_id: str, batch_id: str | None, step: str, status: str, message: str) -> None:
    """One-shot audit row (used by the failure callback)."""
    with connect(settings, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO audit.etl_run_log (run_id, batch_id, step, status, finished_at, message) "
            "VALUES (%s, %s, %s, %s, now(), %s)",
            (run_id, batch_id, step, status, message[:4000]),
        )


def set_batch_state(
    settings: Settings,
    batch_id: str,
    status: str,
    step: str,
    source_rows: dict | None = None,
    stats: dict | None = None,
    new_attempt: bool = False,
) -> None:
    with connect(settings, autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO audit.batch_state (batch_id, status, last_step, source_rows, stats, attempts)
            VALUES (%(b)s, %(s)s, %(step)s, COALESCE(%(src)s::jsonb, '{}'::jsonb),
                    COALESCE(%(st)s::jsonb, '{}'::jsonb), 1)
            ON CONFLICT (batch_id) DO UPDATE SET
                status = EXCLUDED.status,
                last_step = EXCLUDED.last_step,
                source_rows = CASE WHEN %(src)s::jsonb IS NULL THEN audit.batch_state.source_rows
                                   ELSE EXCLUDED.source_rows END,
                stats = CASE WHEN %(st)s::jsonb IS NULL THEN audit.batch_state.stats
                             ELSE audit.batch_state.stats || EXCLUDED.stats END,
                attempts = audit.batch_state.attempts + CASE WHEN %(new)s THEN 1 ELSE 0 END,
                updated_at = now()
            """,
            {
                "b": batch_id,
                "s": status,
                "step": step,
                "src": None if source_rows is None else json.dumps(source_rows),
                "st": None if stats is None else json.dumps(stats),
                "new": new_attempt,
            },
        )


def get_batch_state(conn, batch_id: str) -> dict:
    """Return {'status', 'source_rows', 'stats'} for a batch (empty dict if unknown)."""
    row = conn.execute(
        "SELECT status, source_rows, stats FROM audit.batch_state WHERE batch_id = %s", (batch_id,)
    ).fetchone()
    if row is None:
        return {}
    return {"status": row[0], "source_rows": row[1] or {}, "stats": row[2] or {}}
