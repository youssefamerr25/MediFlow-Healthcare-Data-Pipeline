import csv
from pathlib import Path

import pytest

from hospital_dwh.extract import files, reader
from hospital_dwh.extract.schemas import ENTITY_ORDER, FORBIDDEN_COLUMN_NAMES, SPECS
from hospital_dwh.utils.manifest import write_manifest

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_committed_sample_matches_the_expected_headers():
    for entity in ENTITY_ORDER:
        spec = SPECS[entity]
        with (SAMPLE / spec.filename).open(encoding="utf-8") as fh:
            assert next(csv.reader(fh)) == list(spec.header), entity


def test_extract_drops_every_direct_identifier():
    patients, rows = reader.read_entity(SAMPLE / "patients.csv", SPECS["patients"])
    assert rows == len(patients) == 113
    assert not set(patients.columns) & {"ssn", "drivers", "passport", "first", "last", "address", "lat", "lon"}
    flat = " ".join(patients.astype(str).to_numpy().ravel())
    import re
    assert not re.search(r"\b\d{3}-\d{2}-\d{4}\b", flat)            # no SSN-shaped value survives
    for spec in SPECS.values():
        assert not {c.lower() for c in spec.keep} & FORBIDDEN_COLUMN_NAMES, spec.entity


def test_everything_is_read_as_text():
    enc, _ = reader.read_entity(SAMPLE / "encounters.csv", SPECS["encounters"])
    assert all(str(t) in ("object", "string") for t in enc.dtypes)
    assert enc["total_claim_cost"].iloc[0].replace(".", "").isdigit()


def _copy(tmp_path, name, mutate):
    src = (SAMPLE / name).read_text(encoding="utf-8").splitlines()
    target = tmp_path / name
    target.write_text("\n".join(mutate(src)) + "\n", encoding="utf-8")
    return target


def test_schema_drift_new_column_is_rejected(tmp_path):
    path = _copy(tmp_path, "payers.csv", lambda lines: [lines[0] + ",NEW_COLUMN", *[x + ",1" for x in lines[1:]]])
    with pytest.raises(reader.SchemaDriftError, match="unexpected columns"):
        reader.read_entity(path, SPECS["payers"])
    reader.read_entity(path, SPECS["payers"], strict=False)       # explicitly relaxed mode tolerates extras


def test_schema_drift_missing_column_is_rejected_even_when_relaxed(tmp_path):
    path = _copy(tmp_path, "conditions.csv", lambda lines: [lines[0].replace("CODE,", "", 1), *lines[1:]])
    with pytest.raises(reader.SchemaDriftError, match="missing"):
        reader.read_entity(path, SPECS["conditions"], strict=False)


def test_missing_file(tmp_path):
    with pytest.raises(reader.MissingFileError):
        reader.read_entity(tmp_path / "nope.csv", SPECS["patients"])


def _batch(tmp_path):
    batch = tmp_path / "2026-10-01"
    batch.mkdir()
    for entity in ENTITY_ORDER:
        lines = (SAMPLE / SPECS[entity].filename).read_text(encoding="utf-8").splitlines()[:6]
        (batch / SPECS[entity].filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_manifest(batch, batch.name)
    return batch


def test_check_batch_files_ok_and_failures(tmp_path):
    batch = _batch(tmp_path)
    assert files.check_batch_files(batch)["patients"] == 5
    (batch / "payers.csv").write_text((batch / "payers.csv").read_text(encoding="utf-8") + "x,y,z\n", encoding="utf-8")
    with pytest.raises(files.BatchFilesError, match="payers.csv"):
        files.check_batch_files(batch)
    (batch / "_manifest.json").unlink()
    with pytest.raises(files.BatchFilesError, match="manifest"):
        files.check_batch_files(batch)
    with pytest.raises(files.BatchFilesError, match="not found"):
        files.check_batch_files(tmp_path / "2099-01-01")


def test_empty_file_fails_completeness(tmp_path):
    batch = _batch(tmp_path)
    header = (batch / "providers.csv").read_text(encoding="utf-8").splitlines()[0]
    (batch / "providers.csv").write_text(header + "\n", encoding="utf-8")
    write_manifest(batch, batch.name)
    with pytest.raises(files.BatchFilesError, match="no data rows"):
        files.check_batch_files(batch)
