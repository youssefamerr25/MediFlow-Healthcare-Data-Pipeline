#!/usr/bin/env python3
"""Split the Synthea sample into 30 daily batches (data/incoming/YYYY-MM-DD/) to simulate a daily feed.

Rules
- Every PATIENT (and all of his/her encounters, conditions, medications) goes to exactly one day. Patients are
  ordered by SHA-256 of their id and dealt round-robin, so the split is deterministic and every day gets patients.
- Reference files (organizations, providers, payers) are copied into EVERY batch (a full snapshot each day).
- A _manifest.json (row counts + SHA-256) is written per batch; the pipeline uses it to detect incomplete batches.

Standard library only. Usage:  python scripts/split_into_daily_batches.py [--days 30] [--start-date 2026-10-01]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hospital_dwh.utils.manifest import write_manifest  # noqa: E402

PATIENT_FILES = {"encounters.csv": "PATIENT", "conditions.csv": "PATIENT", "medications.csv": "PATIENT"}
REFERENCE_FILES = ("organizations.csv", "providers.csv", "payers.csv")


def read_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        return header, [row for row in reader if row]


def write_rows(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "sample")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "incoming")
    parser.add_argument("--days", type=int, default=int(os.environ.get("SIMULATION_DAYS", "30")))
    parser.add_argument("--start-date", default=os.environ.get("SIMULATION_START_DATE", "2026-10-01"))
    args = parser.parse_args()

    start = date.fromisoformat(args.start_date)
    p_header, p_rows = read_rows(args.source / "patients.csv")
    id_col = p_header.index("Id")
    ordered = sorted(p_rows, key=lambda r: hashlib.sha256(r[id_col].encode()).hexdigest())
    day_of_patient = {row[id_col]: i % args.days for i, row in enumerate(ordered)}

    # remove old batch folders (only date-named ones) so a re-run starts clean
    if args.out.exists():
        for child in args.out.iterdir():
            if child.is_dir() and len(child.name) == 10 and child.name[4] == "-":
                shutil.rmtree(child)
    args.out.mkdir(parents=True, exist_ok=True)

    per_day: dict[int, dict[str, list[list[str]]]] = {d: {"patients.csv": []} for d in range(args.days)}
    for row in p_rows:
        per_day[day_of_patient[row[id_col]]]["patients.csv"].append(row)
    headers = {"patients.csv": p_header}
    for filename, pcol in PATIENT_FILES.items():
        header, rows = read_rows(args.source / filename)
        headers[filename] = header
        idx = header.index(pcol)
        for d in range(args.days):
            per_day[d][filename] = []
        for row in rows:
            per_day[day_of_patient[row[idx]]][filename].append(row)

    for d in range(args.days):
        batch_id = (start + timedelta(days=d)).isoformat()
        batch_dir = args.out / batch_id
        for filename, rows in per_day[d].items():
            write_rows(batch_dir / filename, headers[filename], rows)
        for filename in REFERENCE_FILES:
            shutil.copyfile(args.source / filename, batch_dir / filename)
        write_manifest(batch_dir, batch_id)
        print(f"{batch_id}: patients={len(per_day[d]['patients.csv']):>3} "
              f"encounters={len(per_day[d]['encounters.csv']):>5} conditions={len(per_day[d]['conditions.csv']):>5} "
              f"medications={len(per_day[d]['medications.csv']):>5}")
    print(f"\nCreated {args.days} batches in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
