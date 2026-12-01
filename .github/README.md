# .github/

## Purpose
GitHub configuration: CI workflow, issue and pull-request templates, Dependabot.

## Contents
- `workflows/ci.yml` - the CI pipeline
- `ISSUE_TEMPLATE/` - bug report and feature request forms
- `PULL_REQUEST_TEMPLATE.md`
- `dependabot.yml` - weekly dependency PRs

## How to use
These files work automatically once the repository is on GitHub. To preview the CI locally run the same commands the jobs run (see `workflows/README.md`).

Expected on GitHub: tab *Actions* shows four jobs after every push.

## Inputs / Outputs
Input: pushes and pull requests. Output: green/red checks on GitHub.

## Common errors and fixes
- No workflow runs: Actions disabled in *Settings -> Actions*.
- Badge shows `OWNER/REPO`: run `scripts/bootstrap_git.py --repo YOU/REPO`.

## Related folders
[../docs/verification-checklist.md](../docs/verification-checklist.md), [../tests/README.md](../tests/README.md)
