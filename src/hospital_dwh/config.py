"""Configuration read from environment variables (12-factor style).

Nothing is hard-coded except harmless defaults; secrets (passwords) come from the environment / .env file.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def find_project_root() -> Path:
    """Project root = folder that contains `sql/` (env PROJECT_ROOT wins)."""
    env = os.environ.get("PROJECT_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "sql").is_dir() and (parent / "src").is_dir():
            return parent
    return here.parents[2]


@dataclass(frozen=True)
class Settings:
    wh_host: str
    wh_port: int
    wh_db: str
    wh_user: str
    wh_password: str
    project_root: Path
    sql_dir: Path
    incoming_dir: Path
    sample_dir: Path
    simulation_start_date: date
    simulation_days: int
    strict_headers: bool
    log_level: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    alert_email_from: str
    alert_email_to: str

    def conninfo(self) -> dict:
        """Keyword arguments for psycopg.connect()."""
        return {
            "host": self.wh_host,
            "port": self.wh_port,
            "dbname": self.wh_db,
            "user": self.wh_user,
            "password": self.wh_password,
            "connect_timeout": 10,
            "application_name": "hospital_dwh",
            "options": "-c TimeZone=UTC",
        }


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def get_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from `env` (defaults to os.environ)."""
    e = os.environ if env is None else env
    root = Path(e.get("PROJECT_ROOT") or find_project_root()).resolve()
    try:
        start = date.fromisoformat(e.get("SIMULATION_START_DATE", "2026-10-01"))
    except ValueError as exc:
        raise ConfigError("SIMULATION_START_DATE must look like 2026-10-01") from exc
    try:
        port = int(e.get("WH_PORT", "5433"))
        days = int(e.get("SIMULATION_DAYS", "30"))
        smtp_port = int(e.get("SMTP_PORT", "587") or 587)
    except ValueError as exc:
        raise ConfigError("WH_PORT, SIMULATION_DAYS and SMTP_PORT must be integers") from exc
    return Settings(
        wh_host=e.get("WH_HOST", "localhost"),
        wh_port=port,
        wh_db=e.get("WH_DB", "warehouse"),
        wh_user=e.get("WH_USER", "hospital_loader"),
        wh_password=e.get("WH_PASSWORD", ""),
        project_root=root,
        sql_dir=Path(e.get("SQL_DIR") or root / "sql"),
        incoming_dir=Path(e.get("INCOMING_DIR") or root / "data" / "incoming"),
        sample_dir=Path(e.get("SAMPLE_DIR") or root / "data" / "sample"),
        simulation_start_date=start,
        simulation_days=days,
        strict_headers=_bool(e.get("STRICT_HEADERS"), True),
        log_level=e.get("LOG_LEVEL", "INFO").upper(),
        smtp_host=e.get("SMTP_HOST", ""),
        smtp_port=smtp_port,
        smtp_user=e.get("SMTP_USER", ""),
        smtp_password=e.get("SMTP_PASSWORD", ""),
        alert_email_from=e.get("ALERT_EMAIL_FROM", ""),
        alert_email_to=e.get("ALERT_EMAIL_TO", ""),
    )
