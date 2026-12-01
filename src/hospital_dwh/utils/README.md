# src/hospital_dwh/utils/

## Purpose
Helpers: database access, audit trail, batch manifest, alerts.

## Contents
- `db.py`, `audit.py`, `manifest.py` (stdlib only), `alerts.py`

## How to use
Windows PowerShell:

```powershell
py -m pytest tests/unit/test_utils_and_config.py -q
```

macOS / Linux:

```bash
python3 -m pytest tests/unit/test_utils_and_config.py -q
```

## Inputs / Outputs
Input: settings. Output: connections, audit rows, e-mail (optional).

## Common errors and fixes
- E-mail not sent: `SMTP_HOST` or `ALERT_EMAIL_TO` empty (logged, never fatal).

## Related folders
[../../../docs/runbook.md](../../../docs/runbook.md)
