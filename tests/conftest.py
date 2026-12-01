"""Shared fixtures."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def incoming_dir(tmp_path_factory) -> Path:
    """30 daily batches + 8 simulated patient moves, generated from the committed sample into a temp folder."""
    out = tmp_path_factory.mktemp("incoming")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "split_into_daily_batches.py"), "--out", str(out),
                    "--start-date", "2026-10-01", "--days", "30"], check=True, capture_output=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "simulate_patient_changes.py"), "--incoming", str(out)],
                   check=True, capture_output=True)
    return out
