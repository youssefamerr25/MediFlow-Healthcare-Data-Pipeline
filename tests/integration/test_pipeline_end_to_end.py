"""End-to-end behaviour on a real PostgreSQL: loading, idempotency, SCD2, marts, security."""
import json

import psycopg
import pytest

from hospital_dwh import pipeline
from hospital_dwh.utils.db import connect

pytestmark = pytest.mark.integration


def q(settings, sql, params=None):
    with connect(settings, autocommit=True) as conn:
        return conn.execute(sql, params).fetchall()


def q1(settings, sql, params=None):
    return q(settings, sql, params)[0][0]


def test_init_db_is_idempotent(new_db):
    settings = new_db()
    first = pipeline.init_db(settings)
    second = pipeline.init_db(settings)
    assert first == second and len(first) >= 8
    assert q1(settings, "SELECT count(*) FROM dwh.dim_date") > 50000
    assert q1(settings, "SELECT count(*) FROM dwh.dim_patient WHERE patient_key = -1") == 1


def test_single_batch_all_steps_and_row_counts(new_db):
    settings = new_db(["2026-10-01"])
    results = pipeline.run_batch("2026-10-01", settings, run_id="t-single")
    assert list(results) == list(pipeline.STEP_ORDER)
    manifest = json.loads((settings.incoming_dir / "2026-10-01" / "_manifest.json").read_text())["files"]
    # source == staging == warehouse for the three fact entities (after removing duplicates)
    assert q1(settings, "SELECT count(*) FROM stg.raw_encounters") == manifest["encounters.csv"]["rows"]
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter") == manifest["encounters.csv"]["rows"]
    assert q1(settings, "SELECT count(*) FROM dwh.fact_condition") == manifest["conditions.csv"]["rows"]
    assert q1(settings, "SELECT count(*) FROM dwh.fact_medication") == manifest["medications.csv"]["rows"]
    # data quality: everything stored, nothing failed with severity error
    assert q1(settings, "SELECT count(*) FROM audit.dq_results") >= 30
    assert q1(settings, "SELECT count(*) FROM audit.dq_results WHERE status = 'fail' AND severity = 'error'") == 0
    assert q1(settings, "SELECT status FROM audit.batch_state WHERE batch_id = '2026-10-01'") == "completed"
    # marts were refreshed
    assert q1(settings, "SELECT count(*) FROM mart.mv_encounters_per_day") > 0
    assert q1(settings, "SELECT count(*) FROM mart.mv_top_conditions") > 0


def test_rerunning_a_batch_is_idempotent(new_db):
    settings = new_db(["2026-10-02"])
    pipeline.run_batch("2026-10-02", settings)
    before = {t: q1(settings, f"SELECT count(*) FROM {t}") for t in (
        "dwh.dim_patient", "dwh.fact_encounter", "dwh.fact_condition", "dwh.fact_medication", "stg.raw_encounters",
        "stg.clean_encounters", "dwh.dim_condition", "dwh.dim_medication")}
    pipeline.run_batch("2026-10-02", settings)
    after = {t: q1(settings, f"SELECT count(*) FROM {t}") for t in before}
    assert before == after
    assert q1(settings, "SELECT attempts FROM audit.batch_state WHERE batch_id = '2026-10-02'") == 2


def test_no_direct_identifiers_reach_the_database(new_db):
    settings = new_db(["2026-10-03"])
    pipeline.run_batch("2026-10-03", settings)
    cols = q(settings, "SELECT column_name FROM information_schema.columns WHERE table_schema IN ('stg','dwh','mart')")
    names = {c[0] for c in cols}
    assert not names & {"ssn", "drivers", "passport", "first", "last", "address", "lat", "lon", "phone"}
    # and no SSN-looking value anywhere in the raw patient table
    assert q1(settings, "SELECT count(*) FROM stg.raw_patients WHERE raw_patients::text ~ '\\d{3}-\\d{2}-\\d{4}'") == 0


def test_full_backfill_scd2_and_dq(full_load):
    settings, incoming = full_load
    changes = json.loads((incoming / "_changes.json").read_text())
    total_patients = q1(settings, "SELECT count(DISTINCT patient_id) FROM dwh.dim_patient WHERE patient_key <> -1")
    versions = q1(settings, "SELECT count(*) FROM dwh.dim_patient WHERE patient_key <> -1")
    assert total_patients == 113
    assert versions == 113 + len(changes)            # every simulated move created exactly one new version
    assert q1(settings, "SELECT count(*) FROM dwh.dim_patient WHERE is_current AND patient_key <> -1") == 113
    for change in changes:
        rows = q(settings, "SELECT city, valid_from, valid_to, is_current FROM dwh.dim_patient WHERE patient_id = %s "
                           "ORDER BY valid_from", (change["patient_id"],))
        assert len(rows) == 2
        assert rows[0][0] == change["old_city"] and not rows[0][3]
        assert rows[1][0] == change["new_city"] and rows[1][3]
        assert rows[0][2] == rows[1][1]               # intervals touch: no gap, no overlap
        assert rows[1][1].isoformat() == change["change_batch"]
    assert q1(settings, "SELECT count(*) FROM audit.dq_results WHERE status = 'fail' AND severity = 'error'") == 0
    assert q1(settings, "SELECT count(*) FROM audit.batch_state WHERE status = 'completed'") == 30


def test_totals_match_the_source_sample(full_load):
    settings, _ = full_load
    import csv
    from pathlib import Path
    sample = Path(__file__).resolve().parents[2] / "data" / "sample"
    enc_rows = sum(1 for _ in csv.reader(open(sample / "encounters.csv", encoding="utf-8"))) - 1  # noqa: SIM115
    med_rows = sum(1 for _ in csv.reader(open(sample / "medications.csv", encoding="utf-8"))) - 1  # noqa: SIM115
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter") == enc_rows
    assert q1(settings, "SELECT count(*) FROM dwh.fact_medication") == med_rows   # no real duplicates dropped
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter WHERE patient_key = -1") == 0


def test_point_in_time_patient_version(full_load):
    """Encounters link to the patient version that was valid on the encounter date."""
    settings, incoming = full_load
    changes = json.loads((incoming / "_changes.json").read_text())
    bad = q1(settings, """
        SELECT count(*) FROM dwh.fact_encounter e JOIN dwh.dim_patient p USING (patient_key)
        WHERE (e.start_ts AT TIME ZONE 'UTC')::date < p.valid_from OR (e.start_ts AT TIME ZONE 'UTC')::date >= p.valid_to""")
    assert bad == 0
    assert changes  # the simulation really produced moves


def test_marts_are_consistent_with_facts(full_load):
    settings, _ = full_load
    assert q1(settings, "SELECT sum(encounters) FROM mart.mv_encounters_per_day") == \
        q1(settings, "SELECT count(*) FROM dwh.fact_encounter")
    assert q1(settings, "SELECT sum(encounters) FROM mart.mv_payer_vs_patient_cost") == \
        q1(settings, "SELECT count(*) FROM dwh.fact_encounter")
    assert q1(settings, "SELECT count(*) FROM mart.mv_medications_per_patient") > 0
    assert q1(settings, "SELECT count(*) FROM mart.mv_condition_by_age_gender") > 0
    share = q(settings, "SELECT payer_share_pct + patient_share_pct FROM mart.mv_payer_vs_patient_cost "
                        "WHERE payer_share_pct IS NOT NULL")
    assert all(abs(float(r[0]) - 100) < 0.2 for r in share)


def _connect_as(settings, user, password):
    return psycopg.connect(host=settings.wh_host, port=settings.wh_port, dbname=settings.wh_db, user=user,
                           password=password, autocommit=True)


def test_row_level_security_and_least_privilege(full_load):
    settings, _ = full_load
    org_key, org_rows = q(settings, "SELECT organization_key, count(*) FROM dwh.fact_encounter GROUP BY 1 "
                                    "ORDER BY 2 DESC LIMIT 1")[0]
    total = q1(settings, "SELECT count(*) FROM dwh.fact_encounter")
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter") == total        # owner/loader sees everything (policy)
    with _connect_as(settings, "analyst_demo", "test-analyst-pw") as conn:
        assert conn.execute("SELECT count(*) FROM dwh.fact_encounter").fetchone()[0] == 0   # no mapping -> deny all
    with connect(settings, autocommit=True) as conn:
        conn.execute("INSERT INTO dwh.analyst_org_access VALUES ('analyst_demo', %s) ON CONFLICT DO NOTHING", (org_key,))
    with _connect_as(settings, "analyst_demo", "test-analyst-pw") as conn:
        assert conn.execute("SELECT count(*) FROM dwh.fact_encounter").fetchone()[0] == org_rows
        assert conn.execute("SELECT count(DISTINCT organization_key) FROM dwh.fact_encounter").fetchone()[0] == 1
        cond = conn.execute("SELECT count(*) FROM dwh.fact_condition").fetchone()[0]
        assert 0 < cond < q1(settings, "SELECT count(*) FROM dwh.fact_condition")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM stg.raw_patients LIMIT 1")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("DELETE FROM dwh.fact_encounter")
    with connect(settings, autocommit=True) as conn:
        conn.execute("DELETE FROM dwh.analyst_org_access WHERE role_name = 'analyst_demo'")


def test_grafana_role_sees_marts_only(full_load):
    settings, _ = full_load
    with _connect_as(settings, "grafana_ro", "test-grafana-pw") as conn:
        assert conn.execute("SELECT count(*) FROM mart.mv_top_conditions").fetchone()[0] > 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM dwh.fact_encounter LIMIT 1")


def test_every_grafana_panel_query_runs_as_the_read_only_role(full_load):
    """The dashboard-as-code is only useful if its SQL works with the least-privilege role."""
    import json
    from pathlib import Path

    settings, _ = full_load
    dashboard = json.loads((Path(__file__).resolve().parents[2] / "dashboards" / "json" / "hospital_overview.json").read_text())
    queries = [t["rawSql"] for p in dashboard["panels"] for t in p["targets"]]
    assert len(queries) >= 10
    with _connect_as(settings, "grafana_ro", "test-grafana-pw") as conn:
        for sql in queries:
            rows = conn.execute(sql).fetchall()
            assert rows is not None, sql
        kpis = conn.execute("SELECT patients, encounters FROM mart.v_kpis").fetchone()
        assert kpis[0] == 113 and kpis[1] == 5201
