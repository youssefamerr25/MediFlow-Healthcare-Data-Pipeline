"""Data-quality checks with severity.

severity 'error' -> the run STOPS (DataQualityError) after all checks were evaluated and stored.
severity 'warn'  -> logged and stored, the run continues.
Every result is written to audit.dq_results (visible in Grafana and, via task logs/XCom, in the Airflow UI).
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

import psycopg

from hospital_dwh.config import Settings
from hospital_dwh.extract.schemas import FORBIDDEN_COLUMN_NAMES
from hospital_dwh.utils.audit import get_batch_state
from hospital_dwh.utils.db import connect

logger = logging.getLogger(__name__)


class DataQualityError(RuntimeError):
    """At least one check with severity 'error' failed."""


@dataclass(frozen=True)
class Check:
    name: str
    entity: str
    stage: str          # 'raw' | 'warehouse'
    severity: str       # 'error' | 'warn'
    description: str
    sql: str | None = None                                             # returns ONE number = violations
    fn: Callable[[psycopg.Connection, str], tuple[int, str]] | None = None


@dataclass(frozen=True)
class CheckResult:
    check: Check
    violations: int
    details: str

    @property
    def passed(self) -> bool:
        return self.violations == 0


TS = r"'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$'"
DATE = r"'^\d{4}-\d{2}-\d{2}$'"
NUM = r"'^-?\d+(\.\d+)?$'"


def _neg(col: str) -> str:
    return f"(CASE WHEN {col} ~ {NUM} THEN {col}::numeric < 0 ELSE false END)"


def _unique(table: str, key: str) -> str:
    return (f"SELECT COALESCE(sum(n - 1), 0) FROM (SELECT count(*) AS n FROM {table} "  # noqa: S608
            f"WHERE batch_id = %(batch_id)s GROUP BY {key} HAVING count(*) > 1) t")


def _count(table: str, where: str) -> str:
    return f"SELECT count(*) FROM {table} WHERE batch_id = %(batch_id)s AND ({where})"  # noqa: S608


def _fn_row_count_source_vs_staging(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    source = get_batch_state(conn, batch_id).get("source_rows", {})
    bad = []
    for entity, expected in source.items():
        got = conn.execute(f"SELECT count(*) FROM stg.raw_{entity} WHERE batch_id = %s", (batch_id,)).fetchone()[0]  # noqa: S608
        if got != expected:
            bad.append(f"{entity}: source={expected} staging={got}")
    if not source:
        bad.append("no source row counts recorded for this batch (check_files did not run)")
    return len(bad), "; ".join(bad) or f"{len(source)} entities reconcile"


def _fn_batch_completeness(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    empty = []
    for entity in ("patients", "organizations", "providers", "payers", "encounters", "conditions", "medications"):
        n = conn.execute(f"SELECT count(*) FROM stg.raw_{entity} WHERE batch_id = %s", (batch_id,)).fetchone()[0]  # noqa: S608
        if n == 0:
            empty.append(entity)
    return len(empty), ("empty entities: " + ", ".join(empty)) if empty else "all 7 entities have rows"


def _fn_raw_minus_dedup_equals_clean(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    stats = get_batch_state(conn, batch_id).get("stats", {})
    bad = []
    for entity, s in stats.items():
        if s["raw"] - s["dedup_removed"] != s["clean"]:
            bad.append(f"{entity}: raw {s['raw']} - dedup {s['dedup_removed']} != clean {s['clean']}")
    for entity in stats:
        n = conn.execute(f"SELECT count(*) FROM stg.clean_{entity} WHERE batch_id = %s", (batch_id,)).fetchone()[0]  # noqa: S608
        if n != stats[entity]["clean"]:
            bad.append(f"{entity}: clean table has {n}, transform reported {stats[entity]['clean']}")
    if not stats:
        bad.append("no transform statistics recorded")
    return len(bad), "; ".join(bad) or "raw - duplicates = clean for all entities"


def _fn_clean_vs_warehouse(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    bad = []
    for clean, fact in (("clean_encounters", "fact_encounter"), ("clean_conditions", "fact_condition"),
                        ("clean_medications", "fact_medication")):
        a = conn.execute(f"SELECT count(*) FROM stg.{clean} WHERE batch_id = %s", (batch_id,)).fetchone()[0]  # noqa: S608
        b = conn.execute(f"SELECT count(*) FROM dwh.{fact} WHERE batch_id = %s", (batch_id,)).fetchone()[0]  # noqa: S608
        if a != b:
            bad.append(f"{fact}: staging={a} warehouse={b}")
    return len(bad), "; ".join(bad) or "staging and warehouse row counts match for 3 facts"


def _fn_pii_absent(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    rows = conn.execute(
        "SELECT table_schema || '.' || table_name || '.' || column_name FROM information_schema.columns "
        "WHERE table_schema IN ('stg', 'dwh', 'mart') AND lower(column_name) = ANY(%s)",
        (sorted(FORBIDDEN_COLUMN_NAMES),),
    ).fetchall()
    found = [r[0] for r in rows]
    return len(found), ("forbidden columns: " + ", ".join(found)) if found else "no direct identifiers in stg/dwh/mart"


def _fn_dim_patient_sync(conn: psycopg.Connection, batch_id: str) -> tuple[int, str]:
    n = conn.execute(
        "SELECT count(*) FROM stg.clean_patients s WHERE s.batch_id = %s AND NOT EXISTS "
        "(SELECT 1 FROM dwh.dim_patient d WHERE d.patient_id = s.patient_id AND d.row_hash = s.row_hash)",
        (batch_id,),
    ).fetchone()[0]
    return n, f"{n} staged patients without a matching dimension version"


RAW_CHECKS: list[Check] = [
    Check("batch_completeness", "all", "raw", "error", "All 7 files of the batch were loaded and are not empty",
          fn=_fn_batch_completeness),
    Check("row_count_source_vs_staging", "all", "raw", "error", "Rows in the source CSV (manifest) = rows in raw staging",
          fn=_fn_row_count_source_vs_staging),
    Check("patients_key_not_null", "patients", "raw", "error", "patients.id is not null",
          sql=_count("stg.raw_patients", "id IS NULL")),
    Check("patients_key_unique", "patients", "raw", "error", "patients.id is unique within the batch",
          sql=_unique("stg.raw_patients", "id")),
    Check("organizations_key_unique", "organizations", "raw", "error", "organizations.id is not null and unique",
          sql="SELECT (SELECT count(*) FROM stg.raw_organizations WHERE batch_id = %(batch_id)s AND id IS NULL) + "
              "(" + _unique("stg.raw_organizations", "id") + ")"),
    Check("providers_key_unique", "providers", "raw", "error", "providers.id is not null and unique",
          sql="SELECT (SELECT count(*) FROM stg.raw_providers WHERE batch_id = %(batch_id)s AND id IS NULL) + "
              "(" + _unique("stg.raw_providers", "id") + ")"),
    Check("payers_key_unique", "payers", "raw", "error", "payers.id is not null and unique",
          sql="SELECT (SELECT count(*) FROM stg.raw_payers WHERE batch_id = %(batch_id)s AND id IS NULL) + "
              "(" + _unique("stg.raw_payers", "id") + ")"),
    Check("encounters_key_not_null", "encounters", "raw", "error", "encounters.id, patient, start, stop are not null",
          sql=_count("stg.raw_encounters", "id IS NULL OR patient IS NULL OR start IS NULL OR stop IS NULL")),
    Check("encounters_key_unique", "encounters", "raw", "error", "encounters.id is unique within the batch",
          sql=_unique("stg.raw_encounters", "id")),
    Check("encounters_timestamp_format", "encounters", "raw", "error", "start/stop look like 2026-10-01T10:00:00Z",
          sql=_count("stg.raw_encounters", f"start !~ {TS} OR stop !~ {TS}")),
    Check("encounters_stop_after_start", "encounters", "raw", "error", "stop >= start",
          sql=_count("stg.raw_encounters",
                     f"CASE WHEN start ~ {TS} AND stop ~ {TS} THEN stop::timestamptz < start::timestamptz ELSE false END")),
    Check("encounters_cost_format", "encounters", "raw", "error", "cost columns are numeric",
          sql=_count("stg.raw_encounters", f"base_encounter_cost !~ {NUM} OR total_claim_cost !~ {NUM} "
                                          f"OR payer_coverage !~ {NUM}")),
    Check("encounters_costs_non_negative", "encounters", "raw", "error", "costs are >= 0",
          sql=_count("stg.raw_encounters", " OR ".join(_neg(c) for c in
                                                       ("base_encounter_cost", "total_claim_cost", "payer_coverage")))),
    Check("encounters_coverage_le_total", "encounters", "raw", "warn", "payer_coverage <= total_claim_cost",
          sql=_count("stg.raw_encounters",
                     f"CASE WHEN payer_coverage ~ {NUM} AND total_claim_cost ~ {NUM} "
                     "THEN payer_coverage::numeric > total_claim_cost::numeric + 0.005 ELSE false END")),
    Check("conditions_key_valid", "conditions", "raw", "error", "patient, encounter, code not null; start is a date",
          sql=_count("stg.raw_conditions",
                     f"patient IS NULL OR encounter IS NULL OR code IS NULL OR start IS NULL OR start !~ {DATE}")),
    Check("conditions_natural_key_unique", "conditions", "raw", "warn", "(patient, encounter, code, start) unique",
          sql=_unique("stg.raw_conditions", "patient, encounter, code, start")),
    Check("medications_key_valid", "medications", "raw", "error", "patient, encounter, code not null; start is a timestamp",
          sql=_count("stg.raw_medications",
                     f"patient IS NULL OR encounter IS NULL OR code IS NULL OR start IS NULL OR start !~ {TS}")),
    Check("medications_cost_valid", "medications", "raw", "error", "costs numeric and >= 0",
          sql=_count("stg.raw_medications",
                     f"base_cost !~ {NUM} OR totalcost !~ {NUM} OR payer_coverage !~ {NUM} OR dispenses !~ '^\\d+$' OR "
                     + " OR ".join(_neg(c) for c in ("base_cost", "totalcost", "payer_coverage")))),
    Check("medications_stop_after_start", "medications", "raw", "error", "stop >= start (when stop is present)",
          sql=_count("stg.raw_medications",
                     f"CASE WHEN start ~ {TS} AND stop ~ {TS} THEN stop::timestamptz < start::timestamptz ELSE false END")),
    Check("medications_natural_key_unique", "medications", "raw", "warn",
          "(patient, encounter, code, start, stop) unique",
          sql=_unique("stg.raw_medications", "patient, encounter, code, start, COALESCE(stop, '')")),
]

WAREHOUSE_CHECKS: list[Check] = [
    Check("row_count_raw_minus_dedup_equals_clean", "all", "warehouse", "error",
          "Raw rows minus removed duplicates = clean rows", fn=_fn_raw_minus_dedup_equals_clean),
    Check("row_count_staging_vs_warehouse", "facts", "warehouse", "error",
          "Clean staging rows = fact rows loaded for the batch", fn=_fn_clean_vs_warehouse),
    Check("dim_patient_in_sync", "dim_patient", "warehouse", "error",
          "Every staged patient has a dimension version with the same hash", fn=_fn_dim_patient_sync),
    Check("dim_patient_one_current_row", "dim_patient", "warehouse", "error", "Exactly one current version per patient",
          sql="SELECT count(*) FROM (SELECT patient_id FROM dwh.dim_patient WHERE patient_key <> -1 GROUP BY patient_id "
              "HAVING count(*) FILTER (WHERE is_current) <> 1) t"),
    Check("dim_patient_no_overlapping_versions", "dim_patient", "warehouse", "error",
          "Validity intervals of one patient never overlap",
          sql="SELECT count(*) FROM dwh.dim_patient a JOIN dwh.dim_patient b ON a.patient_id = b.patient_id "
              "AND a.patient_key < b.patient_key AND a.valid_from < b.valid_to AND b.valid_from < a.valid_to"),
    Check("fact_encounter_patient_known", "fact_encounter", "warehouse", "error",
          "No encounter points to the unknown patient (-1)",
          sql=_count("dwh.fact_encounter", "patient_key = -1")),
    Check("fact_condition_patient_known", "fact_condition", "warehouse", "error",
          "No condition points to the unknown patient", sql=_count("dwh.fact_condition", "patient_key = -1")),
    Check("fact_medication_patient_known", "fact_medication", "warehouse", "error",
          "No medication points to the unknown patient", sql=_count("dwh.fact_medication", "patient_key = -1")),
    Check("fact_encounter_unknown_members", "fact_encounter", "warehouse", "warn",
          "Encounters pointing to unknown organization/provider/payer/class",
          sql=_count("dwh.fact_encounter",
                     "organization_key = -1 OR provider_key = -1 OR payer_key = -1 OR encounter_class_key = -1")),
    Check("fact_unknown_condition_or_medication", "fact_condition/medication", "warehouse", "warn",
          "Facts pointing to unknown condition/medication",
          sql="SELECT (SELECT count(*) FROM dwh.fact_condition WHERE batch_id = %(batch_id)s AND condition_key = -1) + "
              "(SELECT count(*) FROM dwh.fact_medication WHERE batch_id = %(batch_id)s AND medication_key = -1)"),
    Check("referential_integrity_facts", "facts", "warehouse", "error",
          "Every foreign key of the batch's facts finds its dimension row",
          sql="""SELECT
              (SELECT count(*) FROM dwh.fact_encounter f WHERE f.batch_id = %(batch_id)s AND NOT (
                  EXISTS (SELECT 1 FROM dwh.dim_patient d WHERE d.patient_key = f.patient_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_organization d WHERE d.organization_key = f.organization_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_provider d WHERE d.provider_key = f.provider_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_payer d WHERE d.payer_key = f.payer_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_encounter_class d WHERE d.encounter_class_key = f.encounter_class_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_date d WHERE d.date_key = f.start_date_key)))
            + (SELECT count(*) FROM dwh.fact_condition f WHERE f.batch_id = %(batch_id)s AND NOT (
                  EXISTS (SELECT 1 FROM dwh.fact_encounter e WHERE e.encounter_key = f.encounter_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_condition d WHERE d.condition_key = f.condition_key)))
            + (SELECT count(*) FROM dwh.fact_medication f WHERE f.batch_id = %(batch_id)s AND NOT (
                  EXISTS (SELECT 1 FROM dwh.fact_encounter e WHERE e.encounter_key = f.encounter_key) AND
                  EXISTS (SELECT 1 FROM dwh.dim_medication d WHERE d.medication_key = f.medication_key)))"""),
    Check("fact_encounter_stop_after_start", "fact_encounter", "warehouse", "error", "stop_ts >= start_ts",
          sql=_count("dwh.fact_encounter", "stop_ts < start_ts")),
    Check("fact_costs_non_negative", "facts", "warehouse", "error", "Costs are >= 0",
          sql="SELECT (SELECT count(*) FROM dwh.fact_encounter WHERE batch_id = %(batch_id)s AND "
              "(base_encounter_cost < 0 OR total_claim_cost < 0 OR payer_coverage < 0 OR patient_cost < 0)) + "
              "(SELECT count(*) FROM dwh.fact_medication WHERE batch_id = %(batch_id)s AND "
              "(base_cost < 0 OR total_cost < 0 OR payer_coverage < 0))"),
    Check("fact_age_group_known", "facts", "warehouse", "warn", "Age group could be derived (birth date known)",
          sql="SELECT (SELECT count(*) FROM dwh.fact_encounter WHERE batch_id = %(batch_id)s AND "
              "age_group_at_encounter = 'unknown') + (SELECT count(*) FROM dwh.fact_condition WHERE batch_id = "
              "%(batch_id)s AND age_group_at_onset = 'unknown')"),
    Check("pii_columns_absent", "schema", "warehouse", "error",
          "No direct-identifier column exists in stg/dwh/mart", fn=_fn_pii_absent),
]

ALL_CHECKS = RAW_CHECKS + WAREHOUSE_CHECKS


def evaluate(conn: psycopg.Connection, check: Check, batch_id: str) -> CheckResult:
    if check.fn is not None:
        violations, details = check.fn(conn, batch_id)
    else:
        violations = int(conn.execute(check.sql, {"batch_id": batch_id}).fetchone()[0] or 0)
        details = f"{violations} violating row(s)" if violations else "ok"
    return CheckResult(check, int(violations), details)


def run_checks(settings: Settings, batch_id: str, stage: str, run_id: str = "manual") -> list[CheckResult]:
    """Run all checks of a stage, store results, raise DataQualityError if any 'error' check failed."""
    checks = RAW_CHECKS if stage == "raw" else WAREHOUSE_CHECKS
    results: list[CheckResult] = []
    with connect(settings, autocommit=True) as conn:
        conn.execute("DELETE FROM audit.dq_results WHERE batch_id = %s AND stage = %s", (batch_id, stage))
        for check in checks:
            try:
                result = evaluate(conn, check, batch_id)
            except psycopg.Error as exc:  # a broken check is a failed check, never a silent pass
                result = CheckResult(check, 1, f"check could not run: {exc}".replace("\n", " "))
            results.append(result)
            conn.execute(
                "INSERT INTO audit.dq_results (run_id, batch_id, stage, check_name, entity, severity, status, "
                "violations, details) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (run_id, batch_id, stage, check.name, check.entity, check.severity,
                 "pass" if result.passed else "fail", result.violations, result.details[:2000]),
            )
            level = logging.INFO if result.passed else (logging.ERROR if check.severity == "error" else logging.WARNING)
            logger.log(level, "[DQ %-9s] %-5s %-8s %-42s %s", stage, "PASS" if result.passed else "FAIL",
                       check.severity, check.name, result.details)
    failed = [r for r in results if not r.passed and r.check.severity == "error"]
    if failed:
        raise DataQualityError(
            f"{len(failed)} data-quality error(s) in batch {batch_id} ({stage}): "
            + "; ".join(f"{r.check.name} -> {r.details}" for r in failed)
        )
    return results
