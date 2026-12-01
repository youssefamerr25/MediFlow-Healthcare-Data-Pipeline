"""Batch manifest: a small JSON file listing every file of a batch with its row count and SHA-256.

Standard library only, so scripts/ can use it without installing anything.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

MANIFEST_NAME = "_manifest.json"


def count_csv_rows(path: Path) -> int:
    """Number of data records (header excluded). Uses the csv module so quoted newlines are handled."""
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        next(reader, None)
        return sum(1 for row in reader if row)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(batch_dir: Path, batch_id: str) -> dict:
    files = {}
    for path in sorted(batch_dir.glob("*.csv")):
        files[path.name] = {"rows": count_csv_rows(path), "sha256": sha256_of(path)}
    return {"batch_id": batch_id, "files": files}


def write_manifest(batch_dir: Path, batch_id: str) -> Path:
    manifest = build_manifest(batch_dir, batch_id)
    target = batch_dir / MANIFEST_NAME
    target.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target


def read_manifest(batch_dir: Path) -> dict | None:
    path = batch_dir / MANIFEST_NAME
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def parse_batch_id(batch_id: str) -> date:
    """A batch id is an ISO date (YYYY-MM-DD). Raises ValueError otherwise."""
    if len(batch_id) != 10:
        raise ValueError(f"Invalid batch id {batch_id!r}: expected YYYY-MM-DD")
    return date.fromisoformat(batch_id)
