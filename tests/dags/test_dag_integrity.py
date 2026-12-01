"""DAG integrity tests. Skipped when Apache Airflow is not installed (DEV mode)."""
import os
from pathlib import Path

import pytest

pytest.importorskip("airflow", reason="apache-airflow not installed (see requirements/airflow-ci.txt)")

os.environ.setdefault("AIRFLOW__CORE__LOAD_EXAMPLES", "False")
os.environ.setdefault("AIRFLOW__CORE__UNIT_TEST_MODE", "True")
os.environ.setdefault("WH_PASSWORD", "unused-in-this-test")

from airflow.models import DagBag  # noqa: E402

from hospital_dwh.pipeline import STEP_ORDER  # noqa: E402

DAGS = Path(__file__).resolve().parents[2] / "dags"


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=str(DAGS), include_examples=False)


def test_dag_imports_without_errors(dagbag):
    assert dagbag.import_errors == {}
    assert "hospital_dwh_daily" in dagbag.dags


def test_dag_settings(dagbag):
    dag = dagbag.dags["hospital_dwh_daily"]
    assert dag.max_active_runs == 1 and dag.catchup is True
    assert dag.default_args["retries"] >= 1 and dag.default_args["on_failure_callback"] is not None
    assert str(dag.schedule_interval) == "@daily"


def test_task_chain_is_linear_and_complete(dagbag):
    dag = dagbag.dags["hospital_dwh_daily"]
    assert [t.task_id for t in dag.topological_sort()] == list(STEP_ORDER)
    for upstream, downstream in zip(STEP_ORDER, STEP_ORDER[1:], strict=False):
        assert downstream in dag.get_task(upstream).downstream_task_ids


def test_every_task_has_retries_and_callback(dagbag):
    for task in dagbag.dags["hospital_dwh_daily"].tasks:
        assert task.retries >= 1
        assert task.on_failure_callback is not None
