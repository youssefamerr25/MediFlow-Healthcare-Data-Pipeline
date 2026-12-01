"""Failure alerting: log + audit row + optional e-mail (SMTP settings come from environment variables)."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from hospital_dwh.config import Settings
from hospital_dwh.utils import audit

logger = logging.getLogger(__name__)


def send_email(settings: Settings, subject: str, body: str) -> bool:
    """Send an e-mail if SMTP_HOST and ALERT_EMAIL_TO are configured. Never raises (alerts must not fail the DAG)."""
    if not settings.smtp_host or not settings.alert_email_to:
        logger.info("E-mail alert skipped (SMTP_HOST / ALERT_EMAIL_TO not configured)")
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.alert_email_from or settings.smtp_user or "hospital-dwh@localhost"
    msg["To"] = settings.alert_email_to
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
        logger.info("Alert e-mail sent to %s", settings.alert_email_to)
        return True
    except Exception:  # noqa: BLE001 - alerting must never raise
        logger.exception("Could not send the alert e-mail")
        return False


def report_failure(settings: Settings, batch_id: str | None, run_id: str, task_id: str, error: str,
                   try_number: int | None = None) -> None:
    message = f"Task '{task_id}' failed (try {try_number}) for batch {batch_id}: {error}"
    logger.error("ALERT: %s", message)
    try:
        audit.log_event(settings, run_id, batch_id, f"alert:{task_id}", "failed", message)
    except Exception:  # noqa: BLE001
        logger.exception("Could not write the failure to audit.etl_run_log")
    send_email(settings, f"[hospital-dwh] FAILED {task_id} {batch_id}", message)
