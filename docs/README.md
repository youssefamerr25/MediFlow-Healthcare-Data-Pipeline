# docs/

## Purpose
All documentation.

## Contents
- `getting-started.md`, `windows-guide.md`, `verification-checklist.md`, `runbook.md`
- `architecture.md`, `star-schema.md`, `data-dictionary.md`, `security.md`
- `ASSUMPTIONS.md` (decisions + honesty notes), `LEARNING_GUIDE.md`, `interview-notes.md`
- `decisions/` (ADRs), `images/`

## How to use
Open the files on GitHub (Mermaid diagrams render there) or in VS Code with a Markdown preview. Start with `getting-started.md`.

Regenerate the data dictionary:

Windows PowerShell:

```powershell
py scripts/build_data_dictionary.py
```

macOS / Linux:

```bash
python3 scripts/build_data_dictionary.py
```

## Inputs / Outputs
Input: your questions. Output: answers.

## Common errors and fixes
- Mermaid not rendered locally: use GitHub or a Mermaid preview extension.

## Related folders
[../README.md](../README.md)
