"""Command line (LITE mode): `python -m hospital_dwh.cli <command>`.

It calls the very same step functions as the Airflow DAG.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, timedelta

from hospital_dwh import pipeline
from hospital_dwh.config import ConfigError, get_settings
from hospital_dwh.logging_setup import setup_logging
from hospital_dwh.utils.db import connect

logger = logging.getLogger("hospital_dwh.cli")


def _cmd_init_db(args, settings) -> int:
    applied = pipeline.init_db(settings)
    print(f"Applied {len(applied)} SQL files.")
    return 0


def _cmd_run_batch(args, settings) -> int:
    pipeline.init_db(settings)
    results = pipeline.run_batch(args.batch, settings)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("seconds", "message")} for k, v in results.items()},
                     indent=2))
    return 0


def _cmd_step(args, settings) -> int:
    result = pipeline.STEPS[args.name](args.batch, settings)
    print(json.dumps(result, indent=2, default=str))
    return 0


def _cmd_backfill(args, settings) -> int:
    pipeline.init_db(settings)
    start = date.fromisoformat(args.start) if args.start else settings.simulation_start_date
    days = args.days or settings.simulation_days
    failed = []
    for i in range(days):
        batch = (start + timedelta(days=i)).isoformat()
        if not (settings.incoming_dir / batch).is_dir():
            logger.warning("Skipping %s: no batch folder (run prepare-batches)", batch)
            continue
        try:
            pipeline.run_batch(batch, settings)
        except Exception as exc:  # noqa: BLE001 - keep going is NOT desired: batches must stay in order
            failed.append(batch)
            logger.error("Batch %s failed: %s", batch, exc)
            break
    if failed:
        print(f"Backfill stopped at failed batch {failed[0]} (later batches depend on it).")
        return 1
    print("Backfill finished.")
    return 0


def _cmd_dq(args, settings) -> int:
    with connect(settings, autocommit=True) as conn:
        rows = conn.execute(
            "SELECT stage, check_name, severity, status, violations, details FROM audit.dq_results "
            "WHERE batch_id = %s ORDER BY result_id", (args.batch,)).fetchall()
    if not rows:
        print(f"No data-quality results for batch {args.batch}.")
        return 1
    for stage, name, sev, status, n, details in rows:
        print(f"{stage:<9} {status.upper():<4} {sev:<5} {name:<42} {n:>5}  {details}")
    failed = sum(1 for r in rows if r[3] == "fail" and r[2] == "error")
    print(f"\n{len(rows)} checks, {failed} failed with severity error.")
    return 1 if failed else 0


def _cmd_status(args, settings) -> int:
    with connect(settings, autocommit=True) as conn:
        rows = conn.execute("SELECT batch_id, status, last_step, attempts, updated_at FROM audit.batch_state "
                            "ORDER BY batch_id").fetchall()
        kpi = conn.execute("SELECT patients, encounters, conditions, medications FROM mart.v_kpis").fetchone()
    for b, s, step, att, ts in rows:
        print(f"{b}  {s:<16} last_step={step:<16} attempts={att}  {ts:%Y-%m-%d %H:%M:%S}")
    print(f"\nWarehouse: patients={kpi[0]} encounters={kpi[1]} conditions={kpi[2]} medications={kpi[3]}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hospital_dwh", description="Synthea hospital data warehouse pipeline (LITE mode)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create schemas/tables/marts/security (idempotent)").set_defaults(fn=_cmd_init_db)
    s = sub.add_parser("run-batch", help="run all steps for one batch")
    s.add_argument("--batch", required=True, help="batch id = date, e.g. 2026-10-01")
    s.set_defaults(fn=_cmd_run_batch)
    s = sub.add_parser("step", help="run ONE step (same functions the DAG tasks call)")
    s.add_argument("name", choices=list(pipeline.STEP_ORDER))
    s.add_argument("--batch", required=True)
    s.set_defaults(fn=_cmd_step)
    s = sub.add_parser("backfill", help="run consecutive daily batches")
    s.add_argument("--start", help="first batch date (default SIMULATION_START_DATE)")
    s.add_argument("--days", type=int, help="number of days (default SIMULATION_DAYS)")
    s.set_defaults(fn=_cmd_backfill)
    s = sub.add_parser("dq", help="print the data-quality results of a batch")
    s.add_argument("--batch", required=True)
    s.set_defaults(fn=_cmd_dq)
    sub.add_parser("status", help="batch status + warehouse row counts").set_defaults(fn=_cmd_status)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = get_settings()
        setup_logging(settings.log_level)
        return args.fn(args, settings)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        logger.error("%s: %s", type(exc).__name__, exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
