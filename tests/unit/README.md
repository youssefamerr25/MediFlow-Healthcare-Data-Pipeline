# tests/unit/

## Purpose
Fast tests without database or Docker (DEV mode).

## Contents
- `test_transform.py`, `test_extract.py`, `test_utils_and_config.py`, `test_batch_scripts.py`, `test_repo_files.py`, `test_bootstrap_git.py`, `test_tasks_py.py`

## How to use
Windows PowerShell:

```powershell
py -m pytest tests/unit -q
```

macOS / Linux:

```bash
python3 -m pytest tests/unit -q
```

Expected: all pass in a few seconds.

## Inputs / Outputs
Input: sample data, temp folders. Output: pass/fail.

## Common errors and fixes
- `test_bootstrap_git` needs the `git` executable.

## Related folders
[../integration/README.md](../integration/README.md)
