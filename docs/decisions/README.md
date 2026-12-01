# Architecture Decision Records (ADRs)

Short notes explaining *why* the project is built the way it is. Format: context, decision, consequences.

| ADR | Title |
|-----|-------|
| [0001](0001-one-postgres-two-databases.md) | One PostgreSQL container with two databases |
| [0002](0002-thin-dag-fat-library.md) | Thin DAG, logic in `src/` |
| [0003](0003-scd2-point-in-time.md) | SCD Type 2 with point-in-time fact lookup |
| [0004](0004-privacy-drop-at-extract.md) | Drop identifiers at extract time |
| [0005](0005-tasks-py-instead-of-make.md) | `tasks.py` instead of Make |

## How to use

Read them in order. To add one: copy the last file, increment the number, and add a row above.
Windows PowerShell: `Copy-Item docs/decisions/0005-tasks-py-instead-of-make.md docs/decisions/0006-your-topic.md`
macOS / Linux: `cp docs/decisions/0005-tasks-py-instead-of-make.md docs/decisions/0006-your-topic.md`

## Inputs / Outputs
Input: a decision someone had to make. Output: a short, dated, reviewable explanation.

## Common errors and fixes
* Decision changed? Do not edit the old ADR - add a new one that supersedes it.

## Related folders
[../architecture.md](../architecture.md), [../ASSUMPTIONS.md](../ASSUMPTIONS.md)
