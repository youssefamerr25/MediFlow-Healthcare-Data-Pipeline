import pandas as pd
import pytest

from hospital_dwh.transform import clean


def _births(**kw):
    return pd.Series({k: pd.Timestamp(v) for k, v in kw.items()})


def test_age_group_boundaries():
    birth = pd.Series(pd.to_datetime(["2000-06-15"] * 7 + [None]))
    event = pd.Series(pd.to_datetime(["2000-06-14", "2018-06-14", "2018-06-15", "2035-06-15", "2050-06-15",
                                      "2065-06-15", "2080-06-15", "2020-01-01"]))
    got = clean.age_group(birth, event).tolist()
    assert got == ["unknown", "0-17", "18-34", "35-49", "50-64", "65-79", "80+", "unknown"]


def test_age_group_accepts_timezone_aware_events():
    birth = pd.Series(pd.to_datetime(["1990-01-01"]))
    event = pd.Series(pd.to_datetime(["2026-10-01T10:00:00Z"], utc=True))
    assert clean.age_group(birth, event).tolist() == ["35-49"]


def test_transform_patients_cleans_dedups_and_hashes():
    raw = pd.DataFrame({
        "id": ["p1", "p2", "p1"], "birthdate": ["1980-01-02", "1990-05-05", "1980-01-02"],
        "deathdate": ["", "", ""], "marital": ["M", "", "S"], "race": ["White", "asian", "white"],
        "ethnicity": ["nonhispanic"] * 3, "gender": ["f", "M", "f"], "city": [" Boston ", "Salem", "Cambridge"],
        "county": ["Suffolk County"] * 3, "state": ["Massachusetts"] * 3, "zip": ["02108", "01970", "02138"],
    })
    out, stats = clean.transform_patients(raw, "2026-10-01")
    assert stats == {"raw": 3, "dedup_removed": 1, "clean": 2}
    p1 = out[out.patient_id == "p1"].iloc[0]
    assert p1.city == "Cambridge" and p1.marital_status == "Single" and p1.zip3 == "021"   # last row wins
    assert out[out.patient_id == "p2"].iloc[0].marital_status == "Unknown"
    assert set(out.gender) == {"F", "M"}
    # hash changes when a tracked attribute changes, and ignores untracked ones
    moved = raw.copy()
    moved.loc[0, "city"] = "Springfield"
    out2, _ = clean.transform_patients(moved.iloc[:1], "2026-10-02")
    same, _ = clean.transform_patients(raw.iloc[[2]], "2026-10-02")
    assert out2.iloc[0].row_hash != same.iloc[0].row_hash
    again, _ = clean.transform_patients(raw.iloc[[2]], "2026-10-09")
    assert again.iloc[0].row_hash == same.iloc[0].row_hash


def _enc(**over):
    base = {"id": "e1", "start": "2026-10-01T10:00:00Z", "stop": "2026-10-01T10:45:00Z", "patient": "p1",
            "organization": "o1", "provider": "d1", "payer": "y1", "encounterclass": "Ambulatory", "code": "1",
            "description": "Visit", "base_encounter_cost": "100.00", "total_claim_cost": "250.50",
            "payer_coverage": "200.00"}
    base.update(over)
    return pd.DataFrame([base])


def test_transform_encounters_derives_duration_patient_cost_and_age_group():
    out, stats = clean.transform_encounters(_enc(), "b", _births(p1="1960-03-03"))
    row = out.iloc[0]
    assert stats["clean"] == 1
    assert row.duration_minutes == 45.0
    assert row.patient_cost == pytest.approx(50.50)
    assert row.encounter_class == "ambulatory"
    assert row.age_group == "65-79"


def test_transform_encounters_unknown_patient_gets_unknown_age_group():
    out, _ = clean.transform_encounters(_enc(), "b", _births(other="1960-03-03"))
    assert out.iloc[0].age_group == "unknown"


def test_transform_encounters_invalid_numbers_become_null_not_zero():
    out, _ = clean.transform_encounters(_enc(total_claim_cost="abc"), "b", _births(p1="1960-03-03"))
    assert pd.isna(out.iloc[0].total_claim_cost)


def test_conditions_flag_disorders_and_compute_duration():
    raw = pd.DataFrame({
        "start": ["2020-01-01", "2020-02-01", "2020-01-01"], "stop": ["2020-01-11", "", "2020-01-11"],
        "patient": ["p1", "p1", "p1"], "encounter": ["e1", "e1", "e1"], "system": ["SNOMED-CT"] * 3,
        "code": ["1", "2", "1"], "description": ["Flu (disorder)", "Employed (finding)", "Flu (disorder)"],
    })
    out, stats = clean.transform_conditions(raw, "b", _births(p1="1980-01-01"))
    assert stats == {"raw": 3, "dedup_removed": 1, "clean": 2}
    flu = out[out.condition_code == "1"].iloc[0]
    assert bool(flu.is_disorder) and flu.duration_days == 10 and flu.age_group == "35-49"
    employed = out[out.condition_code == "2"].iloc[0]
    assert not bool(employed.is_disorder) and pd.isna(employed.stop_date)


def test_medications_with_same_start_but_different_stop_are_not_duplicates():
    base = {"patient": "p1", "payer": "y", "encounter": "e1", "code": "314076", "description": "Lisinopril",
            "base_cost": "0.91", "payer_coverage": "0", "dispenses": "1", "totalcost": "0.91"}
    raw = pd.DataFrame([
        {**base, "start": "2022-06-12T00:14:42Z", "stop": "2022-06-12T00:14:42Z"},
        {**base, "start": "2022-06-12T00:14:42Z", "stop": "2023-06-11T00:14:42Z", "dispenses": "4", "totalcost": "3.64"},
        {**base, "start": "2022-06-12T00:14:42Z", "stop": "2023-06-11T00:14:42Z", "dispenses": "4", "totalcost": "3.64"},
    ])
    out, stats = clean.transform_medications(raw, "b", _births(p1="1970-01-01"))
    assert stats == {"raw": 3, "dedup_removed": 1, "clean": 2}
    assert sorted(out.dispenses.tolist()) == [1, 4]


def test_medication_without_stop_is_kept_with_null_stop():
    raw = pd.DataFrame([{"patient": "p1", "payer": "y", "encounter": "e1", "code": "1", "description": "x",
                         "base_cost": "1", "payer_coverage": "0", "dispenses": "1", "totalcost": "1",
                         "start": "2022-06-12T00:14:42Z", "stop": ""}])
    out, _ = clean.transform_medications(raw, "b", _births(p1="1970-01-01"))
    assert pd.isna(out.iloc[0].stop_ts) and pd.isna(out.iloc[0].duration_days)


def test_to_rows_converts_pandas_missing_values_to_none():
    df = pd.DataFrame({"a": ["x", pd.NA], "b": pd.array([1, None], dtype="Int64"),
                       "c": pd.to_datetime(["2026-01-01T00:00:00Z", None], utc=True), "d": [1.5, float("nan")]})
    rows = clean.to_rows(df)
    assert rows[1] == (None, None, None, None)
    assert rows[0][1] == 1 and type(rows[0][1]) is int


def test_md5_of_treats_missing_values_as_empty():
    assert clean.md5_of("a", None, pd.NA) == clean.md5_of("a", "", "")
