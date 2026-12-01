"""Load: COPY data into the staging tables (fast bulk loading with psycopg 3)."""
from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence

import pandas as pd
import psycopg
from psycopg import sql

from hospital_dwh.extract.reader import ExtractResult
from hospital_dwh.extract.schemas import SPECS
from hospital_dwh.transform.clean import to_rows

logger = logging.getLogger(__name__)

CLEAN_TABLES = {
    "patients": "clean_patients",
    "organizations": "clean_organizations",
    "providers": "clean_providers",
    "payers": "clean_payers",
    "encounters": "clean_encounters",
    "conditions": "clean_conditions",
    "medications": "clean_medications",
}


def replace_batch_rows(
    conn: psycopg.Connection, table: str, batch_id: str, columns: Sequence[str], rows: Iterable[tuple]
) -> int:
    """DELETE the rows of this batch, then COPY the new ones (=> re-running a batch never duplicates data)."""
    target = sql.Identifier("stg", table)
    conn.execute(sql.SQL("DELETE FROM {} WHERE batch_id = %s").format(target), (batch_id,))
    cols = sql.SQL(", ").join(sql.Identifier(c) for c in columns)
    statement = sql.SQL("COPY {} ({}) FROM STDIN").format(target, cols)
    n = 0
    with conn.cursor() as cur, cur.copy(statement) as copy:
        for row in rows:
            copy.write_row(row)
            n += 1
    return n


def load_raw(conn: psycopg.Connection, batch_id: str, extracted: ExtractResult) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entity, df in extracted.frames.items():
        spec = SPECS[entity]
        columns = ("batch_id", *spec.raw_columns)
        rows = ((batch_id, *(None if v == "" else v for v in row)) for row in df.itertuples(index=False, name=None))
        counts[entity] = replace_batch_rows(conn, spec.raw_table, batch_id, columns, rows)
        logger.info("stg.%s: %d rows loaded for batch %s", spec.raw_table, counts[entity], batch_id)
    return counts


def load_clean(conn: psycopg.Connection, batch_id: str, frames: dict[str, pd.DataFrame]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entity, df in frames.items():
        table = CLEAN_TABLES[entity]
        counts[entity] = replace_batch_rows(conn, table, batch_id, list(df.columns), to_rows(df))
        logger.info("stg.%s: %d rows loaded for batch %s", table, counts[entity], batch_id)
    return counts
