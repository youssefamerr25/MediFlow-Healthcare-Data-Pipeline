"""The pipeline must FAIL LOUDLY (and leave an audit trail) when the data is bad."""
import csv
import shutil

import pytest

from hospital_dwh import pipeline
from hospital_dwh.extract.files import BatchFilesError
from hospital_dwh.extract.reader import SchemaDriftError
from hospital_dwh.quality.checks import DataQualityError
from hospital_dwh.utils.db import connect
from hospital_dwh.utils.manifest import write_manifest

pytestmark = pytest.mark.integration


def q1(settings, sql, params=None):
    with connect(settings, autocommit=True) as conn:
        return conn.execute(sql, params).fetchone()[0]


def _rewrite(path, fn):
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    header, body = rows[0], rows[1:]
    header, body = fn(header, body)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(body)
    write_manifest(path.parent, path.parent.name)   # keep the manifest consistent: the problem is the DATA


def test_corrupted_batch_is_stopped_by_validate_raw(new_db):
    settings = new_db(["2026-10-04"])
    batch_dir = settings.incoming_dir / "2026-10-04"

    def corrupt(header, body):
        i_start, i_stop, i_cost = header.index("START"), header.index("STOP"), header.index("TOTAL_CLAIM_COST")
        body[0][i_stop], body[0][i_start] = body[0][i_start], body[0][i_stop]   # stop < start
        body[1][i_cost] = "-50.00"                                              # negative cost
        body[2][0] = body[3][0]                                                 # duplicate encounter id
        return header, body

    _rewrite(batch_dir / "encounters.csv", corrupt)
    pipeline.check_files("2026-10-04", settings)
    pipeline.load_staging("2026-10-04", settings)
    with pytest.raises(DataQualityError) as exc:
        pipeline.validate_raw("2026-10-04", settings)
    message = str(exc.value)
    assert "encounters_stop_after_start" in message
    assert "encounters_costs_non_negative" in message
    assert "encounters_key_unique" in message
    # results + failure are stored for diagnosis, and nothing reached the warehouse
    assert q1(settings, "SELECT count(*) FROM audit.dq_results WHERE status = 'fail' AND severity = 'error'") >= 3
    assert q1(settings, "SELECT status FROM audit.batch_state WHERE batch_id = '2026-10-04'") == "failed"
    assert q1(settings, "SELECT count(*) FROM audit.etl_run_log WHERE step = 'validate_raw' AND status = 'failed'") == 1
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter") == 0


def test_run_batch_stops_at_first_failing_step(new_db):
    settings = new_db(["2026-10-05"])
    _rewrite(settings.incoming_dir / "2026-10-05" / "encounters.csv",
             lambda h, b: (h, [[*r[:h.index("TOTAL_CLAIM_COST")], "-1", *r[h.index("TOTAL_CLAIM_COST") + 1:]] for r in b]))
    with pytest.raises(DataQualityError):
        pipeline.run_batch("2026-10-05", settings)
    steps = [r[0] for r in connect(settings, autocommit=True).execute(
        "SELECT step FROM audit.etl_run_log WHERE status <> 'running' ORDER BY log_id").fetchall()]
    assert steps == ["check_files", "load_staging", "validate_raw"]       # later steps never ran


def test_schema_drift_fails_before_loading(new_db):
    settings = new_db(["2026-10-06"])
    _rewrite(settings.incoming_dir / "2026-10-06" / "conditions.csv",
             lambda h, b: ([*h[:-1], "DESCRIPTION_TEXT"], b))
    pipeline.check_files("2026-10-06", settings)
    with pytest.raises(SchemaDriftError):
        pipeline.load_staging("2026-10-06", settings)
    assert q1(settings, "SELECT count(*) FROM stg.raw_conditions") == 0


def test_missing_file_fails_check_files(new_db):
    settings = new_db(["2026-10-07"])
    (settings.incoming_dir / "2026-10-07" / "medications.csv").unlink()
    with pytest.raises(BatchFilesError, match="medications.csv"):
        pipeline.check_files("2026-10-07", settings)
    assert q1(settings, "SELECT status FROM audit.batch_state WHERE batch_id = '2026-10-07'") == "failed"


def test_file_changed_after_manifest_is_detected(new_db):
    settings = new_db(["2026-10-08"])
    path = settings.incoming_dir / "2026-10-08" / "payers.csv"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    path.write_bytes(path.read_bytes().replace(b"Medicare", b"Medicarx"))
    with pytest.raises(BatchFilesError, match="checksum"):
        pipeline.check_files("2026-10-08", settings)


def test_unknown_patient_is_a_quality_error_not_a_silent_drop(new_db):
    settings = new_db(["2026-10-09"])
    # remove one patient from patients.csv but keep their encounters
    victim = {}

    def drop_patient(header, body):
        victim["id"] = body[0][0]
        return header, body[1:]

    _rewrite(settings.incoming_dir / "2026-10-09" / "patients.csv", drop_patient)
    with pytest.raises(DataQualityError, match="fact_encounter_patient_known"):
        pipeline.run_batch("2026-10-09", settings)
    # the rows were NOT dropped: they sit in the fact table on the explicit unknown member (-1)
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter WHERE patient_key = -1") > 0
    assert q1(settings, "SELECT count(*) FROM dwh.fact_encounter") == q1(settings, "SELECT count(*) FROM stg.raw_encounters")


def test_orphan_condition_aborts_the_fact_load(new_db):
    settings = new_db(["2026-10-10"])
    _rewrite(settings.incoming_dir / "2026-10-10" / "conditions.csv",
             lambda h, b: (h, [[*r[:h.index("ENCOUNTER")], "no-such-encounter", *r[h.index("ENCOUNTER") + 1:]] if i == 0 else r
                               for i, r in enumerate(b)]))
    from hospital_dwh.load.warehouse import LoadError
    with pytest.raises(LoadError, match="reference an encounter"):
        pipeline.run_batch("2026-10-10", settings)
    assert q1(settings, "SELECT count(*) FROM dwh.fact_condition") == 0       # transaction rolled back


def test_ordinary_batch_after_failed_one_recovers(new_db):
    """After the data is fixed the same batch can simply be re-run."""
    settings = new_db(["2026-10-11"])
    good = settings.incoming_dir.parent / "backup"
    shutil.copytree(settings.incoming_dir / "2026-10-11", good)
    _rewrite(settings.incoming_dir / "2026-10-11" / "encounters.csv",
             lambda h, b: (h, [[*r[:h.index("BASE_ENCOUNTER_COST")], "-5", *r[h.index("BASE_ENCOUNTER_COST") + 1:]] for r in b]))
    with pytest.raises(DataQualityError):
        pipeline.run_batch("2026-10-11", settings)
    shutil.rmtree(settings.incoming_dir / "2026-10-11")
    shutil.copytree(good, settings.incoming_dir / "2026-10-11")
    pipeline.run_batch("2026-10-11", settings)
    assert q1(settings, "SELECT status FROM audit.batch_state WHERE batch_id = '2026-10-11'") == "completed"
