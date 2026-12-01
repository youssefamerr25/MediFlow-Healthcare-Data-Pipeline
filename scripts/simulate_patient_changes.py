#!/usr/bin/env python3
"""Simulate patients who MOVE to another city, so that SCD Type 2 is genuinely exercised.

For N patients that first appear in the first half of the batches, a changed copy of the patient row
(new CITY / COUNTY / ZIP taken from another real patient) is appended to a batch in the second half.
The manifest of every touched batch is rewritten. A log is written to <incoming>/_changes.json.

Standard library only. Run it AFTER split_into_daily_batches.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hospital_dwh.utils.manifest import write_manifest  # noqa: E402


def read_rows(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        return header, [r for r in reader if r]


def write_rows(path: Path, header, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--incoming", type=Path, default=ROOT / "data" / "incoming")
    parser.add_argument("--count", type=int, default=8, help="how many patients move")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    batches = sorted(p for p in args.incoming.iterdir() if p.is_dir() and len(p.name) == 10)
    if len(batches) < 4:
        print("Need at least 4 batches - run split_into_daily_batches.py first.", file=sys.stderr)
        return 1
    rng = random.Random(args.seed)
    half = len(batches) // 2
    early, late = batches[:half], batches[half:]

    candidates = []  # (batch_dir, row)
    header = None
    for b in early:
        header, rows = read_rows(b / "patients.csv")
        candidates += [(b, r) for r in rows]
    idx = {name: header.index(name) for name in ("Id", "CITY", "COUNTY", "ZIP")}
    chosen = rng.sample(candidates, min(args.count, len(candidates)))
    pool = [r for _, r in candidates]

    changes, touched = [], set()
    for src_batch, row in chosen:
        donors = [d for d in pool if d[idx["CITY"]] != row[idx["CITY"]]]
        donor = rng.choice(donors)
        target = rng.choice(late)
        new_row = list(row)
        for col in ("CITY", "COUNTY", "ZIP"):
            new_row[idx[col]] = donor[idx[col]]
        t_header, t_rows = read_rows(target / "patients.csv")
        t_rows.append(new_row)
        write_rows(target / "patients.csv", t_header, t_rows)
        touched.add(target)
        changes.append({
            "patient_id": row[idx["Id"]], "first_batch": src_batch.name, "change_batch": target.name,
            "old_city": row[idx["CITY"]], "new_city": new_row[idx["CITY"]],
        })
    for target in touched:
        write_manifest(target, target.name)
    (args.incoming / "_changes.json").write_text(json.dumps(changes, indent=2) + "\n", encoding="utf-8")
    for c in sorted(changes, key=lambda x: x["change_batch"]):
        print(f"{c['patient_id'][:8]}...  {c['first_batch']} -> {c['change_batch']}: {c['old_city']} -> {c['new_city']}")
    print(f"\n{len(changes)} patient moves simulated in {len(touched)} batches.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
