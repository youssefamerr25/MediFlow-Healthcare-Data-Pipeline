"""Daily hospital data-warehouse DAG.

A THIN DAG: every task only calls a function from `hospital_dwh.pipeline` - the very same functions the LITE
command line uses. All logic (and all tests) live in src/.

    check_files -> load_staging -> validate_raw -> transform -> load_dimensions -> load_facts
                -> quality_checks -> refresh_marts -> notify

Logical date (`ds`) = batch id = folder data/incoming/<ds>/ .
Data validation is visible in the UI: open a task -> "Logs" (every DQ check is printed with PASS/FAIL)
and "XCom" (the returned summary: checks, passed, warnings, errors).
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from hospital_dwh import pipeline
from hospital_dwh.config import get_settings
from hospital_dwh.logging_setup import setup_logging
from hospital_dwh.utils.alerts import report_failure

logger = logging.getLogger(__name__)
_settings = get_settings()
setup_logging(_settings.log_level)

START = datetime.combine(_settings.simulation_start_date, datetime.min.time())
END = START + timedelta(days=_settings.simulation_days - 1)
RETRIES = int(os.environ.get("DAG_RETRIES", "2"))
RETRY_DELAY_MIN = int(os.environ.get("DAG_RETRY_DELAY_MINUTES", "1"))


def on_failure_callback(context) -> None:
    """Airflow calls this when a task finally fails (after all retries): log + audit table + optional e-mail."""
    ti = context["task_instance"]
    report_failure(
        _settings, batch_id=context.get("ds"), run_id=str(context.get("run_id")), task_id=ti.task_id,
        error=str(context.get("exception")), try_number=ti.try_number,
    )


def _run(step: str, **context) -> dict:
    """Call pipeline.<step>(batch_id=ds). The returned dict is stored as XCom (visible in the UI)."""
    batch_id = context["ds"]
    result = pipeline.STEPS[step](batch_id, get_settings(), context["run_id"])
    return {k: v for k, v in result.items() if k != "rows_per_file"}


default_args = {
    "owner": "data-engineering",
    "retries": RETRIES,
    "retry_delay": timedelta(minutes=RETRY_DELAY_MIN),
    "depends_on_past": True,       # SCD2 needs batches in chronological order
    "on_failure_callback": on_failure_callback,
}

with DAG(
    dag_id="hospital_dwh_daily",
    description="Synthea daily batch -> staging -> star schema -> marts",
    start_date=START,
    end_date=END,
    schedule="@daily",
    catchup=True,
    max_active_runs=1,
    default_args=default_args,
    dagrun_timeout=timedelta(hours=1),
    tags=["hospital", "etl", "capstone"],
    doc_md=__doc__,
) as dag:
    tasks = {
        step: PythonOperator(task_id=step, python_callable=_run, op_kwargs={"step": step}, doc_md=f"`pipeline.{step}`")
        for step in pipeline.STEP_ORDER
    }
    previous = None
    for step in pipeline.STEP_ORDER:
        if previous is not None:
            previous >> tasks[step]
        previous = tasks[step]

__all__ = ["dag", "date"]
