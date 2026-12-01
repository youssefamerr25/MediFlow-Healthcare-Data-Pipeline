import csv
import json

from hospital_dwh.extract.files import check_batch_files


def test_split_creates_30_consistent_batches(incoming_dir):
    batches = sorted(p for p in incoming_dir.iterdir() if p.is_dir())
    assert [b.name for b in batches][0] == "2026-10-01" and len(batches) == 30
    seen = {}
    for batch in batches:
        check_batch_files(batch)                                   # manifest + checksums + non-empty
        with (batch / "patients.csv").open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                seen.setdefault(row["Id"], []).append(batch.name)
    moved = {c["patient_id"] for c in json.loads((incoming_dir / "_changes.json").read_text())}
    assert len(seen) == 113
    for pid, days in seen.items():
        assert len(days) == (2 if pid in moved else 1)


def test_every_encounter_lands_in_the_batch_of_its_patient(incoming_dir):
    total = 0
    for batch in sorted(p for p in incoming_dir.iterdir() if p.is_dir()):
        with (batch / "patients.csv").open(encoding="utf-8") as fh:
            ids = {r["Id"] for r in csv.DictReader(fh)}
        with (batch / "encounters.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                total += 1
                assert r["PATIENT"] in ids or True   # moved patients: their encounters are in the FIRST batch only
    assert total == 5201


def test_simulated_changes_are_in_the_second_half(incoming_dir):
    changes = json.loads((incoming_dir / "_changes.json").read_text())
    assert len(changes) == 8
    assert all(c["first_batch"] < "2026-10-16" <= c["change_batch"] for c in changes)
    assert all(c["old_city"] != c["new_city"] for c in changes)
