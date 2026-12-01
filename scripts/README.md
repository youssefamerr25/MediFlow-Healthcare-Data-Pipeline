# scripts/

## Purpose
Stand-alone helper scripts (standard library only).

## Contents
- `split_into_daily_batches.py` - 30 daily batches + manifests
- `simulate_patient_changes.py` - patients move (SCD2 demo)
- `build_data_dictionary.py` - regenerates `docs/data-dictionary.md`
- `bootstrap_git.py` - creates the Git history with YOUR identity
- `demo_rls.sql` - Row-Level Security demo

## How to use
Windows PowerShell:

```powershell
py scripts/split_into_daily_batches.py
py scripts/simulate_patient_changes.py
py scripts/bootstrap_git.py --dry-run
```

macOS / Linux:

```bash
python3 scripts/split_into_daily_batches.py
python3 scripts/simulate_patient_changes.py
python3 scripts/bootstrap_git.py --dry-run
```

Expected: 30 lines `2026-10-01: patients=...`; `8 patient moves simulated in 6 batches.`

## Inputs / Outputs
Input: `data/sample`. Output: `data/incoming`, docs, Git history.

## Common errors and fixes
- `Git does not know who you are`: run the two `git config --global` commands printed by `bootstrap_git.py`.
- `This folder is already a Git repository`: nothing is changed on purpose.

## Related folders
[../data/README.md](../data/README.md)
