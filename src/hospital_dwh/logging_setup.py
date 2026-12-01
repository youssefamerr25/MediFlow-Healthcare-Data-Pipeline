"""One place to configure logging, so every module just does `logging.getLogger(__name__)`."""
from __future__ import annotations

import logging
import sys

_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging(level: str = "INFO") -> None:
    """Configure the root logger once (safe to call many times, e.g. inside Airflow)."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    # Already configured by us, or by a host application (Airflow installs its own handlers): do not duplicate.
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler._hospital_dwh = True  # type: ignore[attr-defined]
    root.addHandler(handler)
