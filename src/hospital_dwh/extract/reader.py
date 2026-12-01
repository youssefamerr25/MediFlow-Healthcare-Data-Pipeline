"""Extract: read the CSV files of ONE batch, validate headers, drop identifiers.

Design rules
- Every column is read as text (dtype=str): no silent type guessing; types are applied in transform/.
- The header must match the expected Synthea layout exactly (as a set). If Synthea changes its export format
  the pipeline FAILS LOUDLY (SchemaDriftError) instead of loading shifted/garbage data.
"""
from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from hospital_dwh.extract.schemas import ENTITY_ORDER, SPECS, FileSpec

logger = logging.getLogger(__name__)


class ExtractError(RuntimeError):
    """Base class for extract problems."""


class MissingFileError(ExtractError):
    pass


class SchemaDriftError(ExtractError):
    pass


@dataclass
class ExtractResult:
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    source_rows: dict[str, int] = field(default_factory=dict)


def read_header(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader(fh), [])


def validate_header(path: Path, spec: FileSpec, strict: bool = True) -> None:
    """Raise SchemaDriftError when the header differs from the expected one."""
    actual = read_header(path)
    expected = list(spec.header)
    missing = [c for c in expected if c not in actual]
    extra = [c for c in actual if c not in expected]
    duplicated = sorted({c for c in actual if actual.count(c) > 1})
    problems = []
    if missing:
        problems.append(f"missing columns {missing}")
    if extra and strict:
        problems.append(f"unexpected columns {extra}")
    if duplicated:
        problems.append(f"duplicated columns {duplicated}")
    missing_needed = [c for c in spec.keep if c not in actual]
    if problems or missing_needed:
        raise SchemaDriftError(
            f"Schema drift in {path.name}: " + "; ".join(problems or [f"missing needed columns {missing_needed}"])
            + ". Update hospital_dwh/extract/schemas.py after reviewing docs/data-dictionary.md."
        )


def read_entity(path: Path, spec: FileSpec, strict: bool = True) -> tuple[pd.DataFrame, int]:
    """Read one CSV. Returns (dataframe with the kept columns lower-cased, rows in the source file)."""
    if not path.exists():
        raise MissingFileError(f"Required file is missing: {path}")
    validate_header(path, spec, strict)
    df = pd.read_csv(
        path, dtype=str, keep_default_na=False, na_filter=False, usecols=list(spec.keep), encoding="utf-8-sig"
    )
    source_rows = len(df)
    df = df[list(spec.keep)]
    df.columns = list(spec.raw_columns)
    logger.info("Extracted %-13s rows=%-6d kept=%d dropped=%d", spec.entity, source_rows, len(spec.keep),
                len(spec.dropped))
    return df, source_rows


def extract_batch(batch_dir: Path, strict: bool = True) -> ExtractResult:
    """Read all entities of a batch directory."""
    result = ExtractResult()
    for entity in ENTITY_ORDER:
        spec = SPECS[entity]
        df, n = read_entity(batch_dir / spec.filename, spec, strict)
        result.frames[entity] = df
        result.source_rows[entity] = n
    return result
