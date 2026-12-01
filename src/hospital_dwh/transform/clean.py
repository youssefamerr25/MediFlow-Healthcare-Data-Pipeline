"""Transform: pure pandas functions (DataFrame in -> DataFrame out). No database access here,
which makes them easy to unit-test.

Every function returns (clean_dataframe, stats) where stats = {"raw": n_in, "dedup_removed": k, "clean": n_out}.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

AGE_BINS = [0, 18, 35, 50, 65, 80, 200]
AGE_LABELS = ["0-17", "18-34", "35-49", "50-64", "65-79", "80+"]
MARITAL_MAP = {"M": "Married", "S": "Single", "D": "Divorced", "W": "Widowed", "": "Unknown"}


def md5_of(*parts: object) -> str:
    text = "|".join("" if p is None or (not isinstance(p, str) and pd.isna(p)) else str(p) for p in parts)
    return hashlib.md5(text.encode()).hexdigest()  # noqa: S324 - fingerprint, not security


def _strip(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        out[col] = out[col].astype("string").str.strip().replace("", pd.NA)
    return out


def _dedup(df: pd.DataFrame, key: list[str] | str) -> tuple[pd.DataFrame, int]:
    before = len(df)
    out = df.drop_duplicates(subset=key, keep="last").reset_index(drop=True)
    return out, before - len(out)


def _stats(raw: int, removed: int, clean: int) -> dict:
    return {"raw": raw, "dedup_removed": removed, "clean": clean}


def to_date(series: pd.Series) -> pd.Series:
    """Parse ISO dates/timestamps into datetime64 (naive, UTC wall time); invalid values become NaT."""
    return pd.to_datetime(series, utc=True, errors="coerce").dt.tz_localize(None)


def to_utc_timestamp(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, errors="coerce")


def to_money(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").round(2)


def age_group(birth: pd.Series, event: pd.Series) -> pd.Series:
    """Age in whole years at `event` time, bucketed. Missing/invalid -> 'unknown'."""
    b = pd.to_datetime(birth, errors="coerce")
    e = pd.to_datetime(event, errors="coerce")
    if getattr(e.dt, "tz", None) is not None:
        e = e.dt.tz_convert("UTC").dt.tz_localize(None)
    years = e.dt.year - b.dt.year - (
        (e.dt.month < b.dt.month) | ((e.dt.month == b.dt.month) & (e.dt.day < b.dt.day))
    ).astype("int64")
    years = years.where(b.notna() & e.notna())
    years = years.where(years >= 0)
    labels = pd.cut(years, bins=AGE_BINS, labels=AGE_LABELS, right=False)
    return labels.astype("object").where(labels.notna(), "unknown")


def transform_patients(df: pd.DataFrame, batch_id: str) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d, removed = _dedup(_strip(df), "id")
    out = pd.DataFrame({
        "batch_id": batch_id,
        "patient_id": d["id"],
        "birth_date": to_date(d["birthdate"]),
        "death_date": to_date(d["deathdate"]),
        "gender": d["gender"].str.upper(),
        "race": d["race"].str.lower(),
        "ethnicity": d["ethnicity"].str.lower(),
        "marital_status": d["marital"].fillna("").map(MARITAL_MAP).fillna("Unknown"),
        "city": d["city"],
        "county": d["county"],
        "state": d["state"],
        "zip3": d["zip"].str[:3],
    })
    out["row_hash"] = [
        md5_of(m, c, co, s, z, dd.date() if pd.notna(dd) else "")
        for m, c, co, s, z, dd in zip(out["marital_status"], out["city"], out["county"], out["state"],
                                      out["zip3"], out["death_date"], strict=True)
    ]
    out["birth_date"] = out["birth_date"].dt.date
    out["death_date"] = out["death_date"].dt.date
    return out, _stats(raw, removed, len(out))


def transform_organizations(df: pd.DataFrame, batch_id: str) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d, removed = _dedup(_strip(df), "id")
    out = pd.DataFrame({"batch_id": batch_id, "organization_id": d["id"], "name": d["name"], "city": d["city"],
                        "state": d["state"], "zip": d["zip"]})
    return out, _stats(raw, removed, len(out))


def transform_providers(df: pd.DataFrame, batch_id: str) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d, removed = _dedup(_strip(df), "id")
    out = pd.DataFrame({"batch_id": batch_id, "provider_id": d["id"], "organization_id": d["organization"],
                        "gender": d["gender"].str.upper(), "specialty": d["speciality"].str.title()})
    return out, _stats(raw, removed, len(out))


def transform_payers(df: pd.DataFrame, batch_id: str) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d, removed = _dedup(_strip(df), "id")
    out = pd.DataFrame({"batch_id": batch_id, "payer_id": d["id"], "name": d["name"],
                        "ownership": d["ownership"].str.upper()})
    return out, _stats(raw, removed, len(out))


def _birth_lookup(patient_birth: pd.Series, ids: pd.Series) -> pd.Series:
    return ids.map(patient_birth)


def transform_encounters(df: pd.DataFrame, batch_id: str, birth_dates: pd.Series) -> tuple[pd.DataFrame, dict]:
    """`birth_dates` is a Series indexed by patient_id (date of birth) used for the age group."""
    raw = len(df)
    d, removed = _dedup(_strip(df), "id")
    start, stop = to_utc_timestamp(d["start"]), to_utc_timestamp(d["stop"])
    total, coverage = to_money(d["total_claim_cost"]), to_money(d["payer_coverage"])
    out = pd.DataFrame({
        "batch_id": batch_id,
        "encounter_id": d["id"],
        "patient_id": d["patient"],
        "organization_id": d["organization"],
        "provider_id": d["provider"],
        "payer_id": d["payer"],
        "encounter_class": d["encounterclass"].str.lower(),
        "encounter_code": d["code"],
        "encounter_description": d["description"],
        "start_ts": start,
        "stop_ts": stop,
        "duration_minutes": ((stop - start).dt.total_seconds() / 60).round(2),
        "base_encounter_cost": to_money(d["base_encounter_cost"]),
        "total_claim_cost": total,
        "payer_coverage": coverage,
        "patient_cost": (total - coverage).round(2),
    })
    out["age_group"] = age_group(_birth_lookup(birth_dates, out["patient_id"]), out["start_ts"])
    return out, _stats(raw, removed, len(out))


def transform_conditions(df: pd.DataFrame, batch_id: str, birth_dates: pd.Series) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d = _strip(df)
    d["start_d"] = to_date(d["start"])
    d["stop_d"] = to_date(d["stop"])
    d["row_key"] = [md5_of(p, e, c, s.date() if pd.notna(s) else "")
                    for p, e, c, s in zip(d["patient"], d["encounter"], d["code"], d["start_d"], strict=True)]
    d, removed = _dedup(d, "row_key")
    out = pd.DataFrame({
        "batch_id": batch_id,
        "row_key": d["row_key"],
        "patient_id": d["patient"],
        "encounter_id": d["encounter"],
        "condition_code": d["code"],
        "condition_description": d["description"],
        "code_system": d["system"],
        "start_date": d["start_d"],
        "stop_date": d["stop_d"],
        "duration_days": (d["stop_d"] - d["start_d"]).dt.days.astype("Int64"),
        "is_disorder": d["description"].fillna("").str.endswith("(disorder)"),
    })
    out["age_group"] = age_group(_birth_lookup(birth_dates, out["patient_id"]), out["start_date"])
    out["start_date"] = out["start_date"].dt.date
    out["stop_date"] = out["stop_date"].dt.date
    return out, _stats(raw, removed, len(out))


def transform_medications(df: pd.DataFrame, batch_id: str, birth_dates: pd.Series) -> tuple[pd.DataFrame, dict]:
    raw = len(df)
    d = _strip(df)
    d["start_t"] = to_utc_timestamp(d["start"])
    d["stop_t"] = to_utc_timestamp(d["stop"])
    # NOTE: the natural key includes STOP. Synthea can emit two prescriptions of the same drug that start at the
    # same instant (e.g. a single dispense and a longer course) - they are different business events.
    d["row_key"] = [md5_of(p, e, c, s, t) for p, e, c, s, t in
                    zip(d["patient"], d["encounter"], d["code"], d["start"], d["stop"], strict=True)]
    d, removed = _dedup(d, "row_key")
    out = pd.DataFrame({
        "batch_id": batch_id,
        "row_key": d["row_key"],
        "patient_id": d["patient"],
        "encounter_id": d["encounter"],
        "payer_id": d["payer"],
        "medication_code": d["code"],
        "medication_description": d["description"],
        "start_ts": d["start_t"],
        "stop_ts": d["stop_t"],
        "duration_days": ((d["stop_t"] - d["start_t"]).dt.total_seconds() // 86400).astype("Int64"),
        "base_cost": to_money(d["base_cost"]),
        "payer_coverage": to_money(d["payer_coverage"]),
        "dispenses": pd.to_numeric(d["dispenses"], errors="coerce").astype("Int64"),
        "total_cost": to_money(d["totalcost"]),
    })
    out["age_group"] = age_group(_birth_lookup(birth_dates, out["patient_id"]), out["start_ts"])
    return out, _stats(raw, removed, len(out))


def py_value(v):
    """Convert pandas/numpy scalars to plain Python values (None for missing) so psycopg can adapt them."""
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if isinstance(v, np.generic):
        return v.item()
    return v


def to_rows(df: pd.DataFrame) -> list[tuple]:
    columns = [df[c].tolist() for c in df.columns]
    return [tuple(py_value(v) for v in row) for row in zip(*columns, strict=True)]
