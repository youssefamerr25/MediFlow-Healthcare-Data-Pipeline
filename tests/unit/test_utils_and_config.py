import json
from datetime import date

import pytest

from hospital_dwh.cli import build_parser
from hospital_dwh.config import ConfigError, get_settings
from hospital_dwh.pipeline import STEP_ORDER, STEPS, available_batches
from hospital_dwh.quality.checks import ALL_CHECKS, RAW_CHECKS, WAREHOUSE_CHECKS
from hospital_dwh.utils.db import split_statements
from hospital_dwh.utils.manifest import count_csv_rows, parse_batch_id, read_manifest, write_manifest


def test_settings_defaults_and_overrides(tmp_path):
    s = get_settings({"PROJECT_ROOT": str(tmp_path), "WH_PASSWORD": "x", "WH_PORT": "6000",
                      "SIMULATION_START_DATE": "2027-01-15"})
    assert s.wh_port == 6000 and s.simulation_start_date == date(2027, 1, 15)
    assert s.incoming_dir == tmp_path / "data" / "incoming" and s.strict_headers is True
    assert s.conninfo()["options"] == "-c TimeZone=UTC"


@pytest.mark.parametrize("env", [{"WH_PORT": "abc"}, {"SIMULATION_START_DATE": "yesterday"}])
def test_settings_rejects_bad_values(env):
    with pytest.raises(ConfigError):
        get_settings(env)


def test_split_statements():
    text = "SELECT 1;\n-- ###\nSELECT 2;\n  -- ###  \n\nSELECT 3;"
    assert split_statements(text) == ["SELECT 1;", "SELECT 2;", "SELECT 3;"]


def test_parse_batch_id():
    assert parse_batch_id("2026-10-01") == date(2026, 10, 1)
    for bad in ("2026-1-1", "20261001", "2026-13-01", ""):
        with pytest.raises(ValueError):
            parse_batch_id(bad)


def test_manifest_roundtrip(tmp_path):
    (tmp_path / "a.csv").write_text('h1,h2\n1,"multi\nline"\n2,x\n', encoding="utf-8")
    write_manifest(tmp_path, "2026-10-01")
    manifest = read_manifest(tmp_path)
    assert manifest["files"]["a.csv"]["rows"] == count_csv_rows(tmp_path / "a.csv") == 2
    assert len(manifest["files"]["a.csv"]["sha256"]) == 64
    json.dumps(manifest)


def test_available_batches_ignores_other_folders(tmp_path):
    for name in ("2026-10-02", "2026-10-01", "notes", "2026-99-99"):
        (tmp_path / name).mkdir()
    s = get_settings({"PROJECT_ROOT": str(tmp_path), "INCOMING_DIR": str(tmp_path)})
    assert available_batches(s) == ["2026-10-01", "2026-10-02"]


def test_pipeline_has_the_nine_dag_steps_in_order():
    assert STEP_ORDER == ("check_files", "load_staging", "validate_raw", "transform", "load_dimensions",
                          "load_facts", "quality_checks", "refresh_marts", "notify")
    assert set(STEPS) == set(STEP_ORDER)


def test_quality_check_registry_is_sane():
    names = [c.name for c in ALL_CHECKS]
    assert len(names) == len(set(names)) >= 30
    assert all(c.severity in ("error", "warn") for c in ALL_CHECKS)
    assert all(c.sql or c.fn for c in ALL_CHECKS)
    global_checks = {"dim_patient_one_current_row", "dim_patient_no_overlapping_versions"}   # whole-table invariants
    assert all("%(batch_id)s" in c.sql for c in ALL_CHECKS if c.sql and c.name not in global_checks)
    assert {c.stage for c in RAW_CHECKS} == {"raw"} and {c.stage for c in WAREHOUSE_CHECKS} == {"warehouse"}
    required = {"row_count_source_vs_staging", "batch_completeness", "encounters_stop_after_start",
                "encounters_costs_non_negative", "referential_integrity_facts", "encounters_key_unique",
                "encounters_key_not_null", "row_count_staging_vs_warehouse", "pii_columns_absent"}
    assert required <= set(names)


def test_cli_parser():
    p = build_parser()
    assert p.parse_args(["run-batch", "--batch", "2026-10-01"]).batch == "2026-10-01"
    assert p.parse_args(["step", "transform", "--batch", "2026-10-01"]).name == "transform"
    assert p.parse_args(["backfill", "--days", "3"]).days == 3
    with pytest.raises(SystemExit):
        p.parse_args(["step", "nonsense", "--batch", "x"])
