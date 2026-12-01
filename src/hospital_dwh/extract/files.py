"""Pre-flight check of a batch folder (first Airflow task: check_files)."""
from __future__ import annotations

import logging
from pathlib import Path

from hospital_dwh.extract.reader import MissingFileError
from hospital_dwh.extract.schemas import ENTITY_ORDER, SPECS
from hospital_dwh.utils.manifest import MANIFEST_NAME, count_csv_rows, read_manifest, sha256_of

logger = logging.getLogger(__name__)


class BatchFilesError(MissingFileError):
    """The batch folder is missing, incomplete or does not match its manifest."""


def check_batch_files(batch_dir: Path) -> dict[str, int]:
    """Verify presence, non-emptiness and manifest agreement. Returns {entity: rows per manifest}."""
    if not batch_dir.is_dir():
        raise BatchFilesError(f"Batch folder not found: {batch_dir} (run `tasks.py prepare-batches` first)")
    manifest = read_manifest(batch_dir)
    if manifest is None:
        raise BatchFilesError(f"{MANIFEST_NAME} is missing in {batch_dir}: the batch is incomplete")
    problems: list[str] = []
    rows: dict[str, int] = {}
    for entity in ENTITY_ORDER:
        filename = SPECS[entity].filename
        path = batch_dir / filename
        entry = manifest["files"].get(filename)
        if not path.exists():
            problems.append(f"{filename}: file missing")
            continue
        if entry is None:
            problems.append(f"{filename}: not listed in manifest")
            continue
        actual_rows = count_csv_rows(path)
        if actual_rows == 0:
            problems.append(f"{filename}: file has no data rows")
        if actual_rows != entry["rows"]:
            problems.append(f"{filename}: {actual_rows} rows but manifest says {entry['rows']}")
        if sha256_of(path) != entry["sha256"]:
            problems.append(f"{filename}: checksum differs from manifest (file changed after batch creation)")
        rows[entity] = entry["rows"]
    if problems:
        raise BatchFilesError("Batch " + batch_dir.name + " failed the file check: " + "; ".join(problems))
    logger.info("Batch %s: %d files present and consistent with the manifest", batch_dir.name, len(rows))
    return rows
