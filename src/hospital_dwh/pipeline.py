"""The pipeline steps. The Airflow DAG and the LITE command line call EXACTLY these functions.

Each step is independent (opens its own connection, reads its input from the database) so it can run
in a separate Airflow task / process. Every step returns a small dict that Airflow shows as an XCom value.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from datetime import date

import pandas as pd

from hospital_dwh.config import Settings, get_settings
from hospital_dwh.extract.files import check_batch_files
from hospital_dwh.extract.reader import extract_batch
from hospital_dwh.extract.schemas import SPECS
from hospital_dwh.load import staging, warehouse
from hospital_dwh.quality.checks import run_checks
from hospital_dwh.transform import clean
from hospital_dwh.utils import audit
from hospital_dwh.utils.alerts import send_email
from hospital_dwh.utils.db import apply_ddl, connect
from hospital_dwh.utils.manifest import parse_batch_id

logger = logging.getLogger(__name__)

STEP_ORDER = (
    "check_files", "load_staging", "validate_raw", "transform", "load_dimensions", "load_facts",
    "quality_checks", "refresh_marts", "notify",
)
STATE_AFTER = {
    "check_files": "files_ok", "load_staging": "staged", "validate_raw": "validated", "transform": "transformed",
    "load_dimensions": "dims_loaded", "load_facts": "facts_loaded", "quality_checks": "quality_ok",
    "refresh_marts": "marts_refreshed", "notify": "completed",
}


def new_run_id(prefix: str = "cli") -> str:
    return f"{prefix}-{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"


@contextmanager
def step_context(settings: Settings, run_id: str, batch_id: str, step: str):
    """Wrap a step: log, write audit rows (even on failure), set the batch state, re-raise errors."""
    parse_batch_id(batch_id)
    log_id = audit.start_step(settings, run_id, batch_id, step)
    started = time.perf_counter()
    summary: dict = {}
    logger.info("=== step %-16s batch=%s run=%s", step, batch_id, run_id)
    try:
        yield summary
    except Exception as exc:
        logger.exception("Step %s FAILED for batch %s", step, batch_id)
        audit.finish_step(settings, log_id, "failed", message=f"{type(exc).__name__}: {exc}")
        audit.set_batch_state(settings, batch_id, "failed", step)
        raise
    elapsed = round(time.perf_counter() - started, 2)
    summary["seconds"] = elapsed
    audit.finish_step(settings, log_id, "success", summary.get("rows_in"), summary.get("rows_out"),
                      f"{elapsed}s")
    logger.info("=== step %-16s OK in %.2fs", step, elapsed)


def init_db(settings: Settings | None = None) -> list[str]:
    """Create/upgrade schemas, tables, marts and security. Idempotent."""
    settings = settings or get_settings()
    with connect(settings) as conn:
        applied = apply_ddl(conn, settings.sql_dir)
        conn.commit()
    return applied


def check_files(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "check_files") as out:
        rows = check_batch_files(settings.incoming_dir / batch_id)
        audit.set_batch_state(settings, batch_id, "files_ok", "check_files", source_rows=rows, new_attempt=True)
        out.update(files=len(rows), rows_in=sum(rows.values()), rows_per_file=rows)
    return out


def load_staging(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "load_staging") as out:
        extracted = extract_batch(settings.incoming_dir / batch_id, strict=settings.strict_headers)
        dropped = {e: len(SPECS[e].dropped) for e in extracted.frames}
        with connect(settings) as conn:
            counts = staging.load_raw(conn, batch_id, extracted)
            conn.commit()
        audit.set_batch_state(settings, batch_id, "staged", "load_staging")
        out.update(rows_in=sum(extracted.source_rows.values()), rows_out=sum(counts.values()),
                   rows_per_table=counts, columns_dropped_per_file=dropped)
    return out


def validate_raw(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "validate_raw") as out:
        results = run_checks(settings, batch_id, "raw", run_id)
        audit.set_batch_state(settings, batch_id, "validated", "validate_raw")
        out.update(_dq_summary(results))
    return out


def _dq_summary(results) -> dict:
    return {
        "checks": len(results),
        "passed": sum(r.passed for r in results),
        "warnings": [f"{r.check.name}: {r.details}" for r in results if not r.passed and r.check.severity == "warn"],
        "errors": [f"{r.check.name}: {r.details}" for r in results if not r.passed and r.check.severity == "error"],
    }


def _read_raw(conn, entity: str, batch_id: str) -> pd.DataFrame:
    spec = SPECS[entity]
    cols = ", ".join(spec.raw_columns)
    cur = conn.execute(f"SELECT {cols} FROM stg.{spec.raw_table} WHERE batch_id = %s ORDER BY ctid", (batch_id,))  # noqa: S608
    return pd.DataFrame(cur.fetchall(), columns=list(spec.raw_columns), dtype="object")


def _birth_dates(conn, clean_patients: pd.DataFrame) -> pd.Series:
    """patient_id -> birth date, from the warehouse (older batches) overridden by this batch."""
    known = dict(conn.execute(
        "SELECT patient_id, birth_date FROM dwh.dim_patient WHERE is_current AND patient_key <> -1 "
        "AND birth_date IS NOT NULL").fetchall())
    known.update(dict(zip(clean_patients["patient_id"], clean_patients["birth_date"], strict=True)))
    series = pd.Series(known, dtype="object")
    return pd.to_datetime(series, errors="coerce") if len(series) else pd.Series(dtype="datetime64[ns]")


def transform(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "transform") as out, connect(settings) as conn:
        raw = {e: _read_raw(conn, e, batch_id) for e in SPECS}
        frames: dict[str, pd.DataFrame] = {}
        stats: dict[str, dict] = {}
        frames["patients"], stats["patients"] = clean.transform_patients(raw["patients"], batch_id)
        births = _birth_dates(conn, frames["patients"])
        frames["organizations"], stats["organizations"] = clean.transform_organizations(raw["organizations"], batch_id)
        frames["providers"], stats["providers"] = clean.transform_providers(raw["providers"], batch_id)
        frames["payers"], stats["payers"] = clean.transform_payers(raw["payers"], batch_id)
        frames["encounters"], stats["encounters"] = clean.transform_encounters(raw["encounters"], batch_id, births)
        frames["conditions"], stats["conditions"] = clean.transform_conditions(raw["conditions"], batch_id, births)
        frames["medications"], stats["medications"] = clean.transform_medications(raw["medications"], batch_id, births)
        counts = staging.load_clean(conn, batch_id, frames)
        conn.commit()
        for entity, s in stats.items():
            if s["dedup_removed"]:
                logger.warning("%s: %d duplicate row(s) removed", entity, s["dedup_removed"])
        audit.set_batch_state(settings, batch_id, "transformed", "transform", stats=stats)
        out.update(rows_in=sum(s["raw"] for s in stats.values()), rows_out=sum(counts.values()), stats=stats)
    return out


def load_dimensions(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "load_dimensions") as out, connect(settings) as conn:
        affected = warehouse.load_dimensions(conn, settings.sql_dir, batch_id)
        conn.commit()
        audit.set_batch_state(settings, batch_id, "dims_loaded", "load_dimensions")
        out.update(rows_out=sum(affected.values()), rows_affected=affected)
    return out


def load_facts(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "load_facts") as out, connect(settings) as conn:
        affected = warehouse.load_facts(conn, settings.sql_dir, batch_id)
        conn.commit()
        audit.set_batch_state(settings, batch_id, "facts_loaded", "load_facts")
        out.update(rows_out=sum(affected.values()), rows_affected=affected)
    return out


def quality_checks(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "quality_checks") as out:
        results = run_checks(settings, batch_id, "warehouse", run_id)
        audit.set_batch_state(settings, batch_id, "quality_ok", "quality_checks")
        out.update(_dq_summary(results))
    return out


def refresh_marts(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "refresh_marts") as out, connect(settings) as conn:
        names = warehouse.refresh_marts(conn)
        conn.commit()
        audit.set_batch_state(settings, batch_id, "marts_refreshed", "refresh_marts")
        out.update(refreshed=names)
    return out


def notify(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict:
    """Final step: log a summary of the batch (and e-mail it when SMTP is configured)."""
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    with step_context(settings, run_id, batch_id, "notify") as out, connect(settings, autocommit=True) as conn:
        enc, cond, med = (conn.execute(f"SELECT count(*) FROM dwh.fact_{t} WHERE batch_id = %s", (batch_id,))  # noqa: S608
                          .fetchone()[0] for t in ("encounter", "condition", "medication"))
        dq = conn.execute("SELECT count(*) FILTER (WHERE status = 'pass'), count(*), "
                          "count(*) FILTER (WHERE status = 'fail' AND severity = 'warn') "
                          "FROM audit.dq_results WHERE batch_id = %s", (batch_id,)).fetchone()
        text = (f"Batch {batch_id} completed: {enc} encounters, {cond} conditions, {med} medications loaded; "
                f"data quality {dq[0]}/{dq[1]} checks passed ({dq[2]} warnings).")
        logger.info(text)
        audit.set_batch_state(settings, batch_id, "completed", "notify")
        send_email(settings, f"[hospital-dwh] batch {batch_id} completed", text)
        out.update(message=text, encounters=enc, conditions=cond, medications=med,
                   dq_passed=dq[0], dq_total=dq[1], dq_warnings=dq[2])
    return out


STEPS: dict[str, Callable[..., dict]] = {
    "check_files": check_files, "load_staging": load_staging, "validate_raw": validate_raw,
    "transform": transform, "load_dimensions": load_dimensions, "load_facts": load_facts,
    "quality_checks": quality_checks, "refresh_marts": refresh_marts, "notify": notify,
}


def run_batch(batch_id: str, settings: Settings | None = None, run_id: str | None = None) -> dict[str, dict]:
    """Run all steps of one batch in order (what the LITE CLI does; the DAG runs the same steps as tasks)."""
    settings, run_id = settings or get_settings(), run_id or new_run_id()
    parse_batch_id(batch_id)
    results: dict[str, dict] = {}
    for name in STEP_ORDER:
        results[name] = STEPS[name](batch_id, settings, run_id)
    return results


def available_batches(settings: Settings) -> list[str]:
    if not settings.incoming_dir.is_dir():
        return []
    ids = []
    for p in sorted(settings.incoming_dir.iterdir()):
        if p.is_dir():
            try:
                date.fromisoformat(p.name)
                ids.append(p.name)
            except ValueError:
                continue
    return ids
