# Contributing

Thanks for helping! This is a learning project, small improvements are welcome.

## Workflow
1. Create a branch: `git switch -c feat/short-description`
2. Make small commits using [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `ci:`.
3. Before pushing run: `python tasks.py lint` and `python tasks.py test` (add `--all` if you changed SQL or the pipeline; needs PostgreSQL, see `tests/integration/README.md`).
4. Open a pull request (the template lists the checks). CI must be green.

## Rules
- Never commit `.env`, passwords, tokens or real patient data. CI scans for secrets.
- Keep the DAG thin: logic belongs in `src/hospital_dwh/` and needs a test.
- SQL changes must stay idempotent (`IF NOT EXISTS`, `ON CONFLICT`).
- Every new folder gets a `README.md` (purpose, contents, how to use for PowerShell AND macOS/Linux, inputs/outputs, common errors, related folders).
- Use `pathlib`, no hard-coded OS paths, no reliance on executable bits.
