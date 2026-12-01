#!/usr/bin/env python3
"""Create the local Git repository with ~10 Conventional-Commit commits - authored by YOU.

Why a script? So the history tells a clear story (scaffold -> docs -> data -> SQL -> code -> tests -> CI) and the
commits carry YOUR git identity (git config --global user.name / user.email), not a tool's.

Usage (from the project folder):
    python scripts/bootstrap_git.py --repo YOUR_GITHUB_USERNAME/synthea-hospital-dwh
    python scripts/bootstrap_git.py --dry-run          # show the plan, change nothing

Standard library only. Works on Windows, macOS and Linux.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = "OWNER/REPO"

COMMITS: list[tuple[str, list[str]]] = [
    ("chore: scaffold repository with tooling and project policies",
     [".gitignore", ".gitattributes", ".editorconfig", ".dockerignore", ".pre-commit-config.yaml", "LICENSE",
      "pyproject.toml", "requirements", ".env.example", "Makefile", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"]),
    ("docs: add README, architecture, star schema and operating guides",
     ["README.md", "docs/README.md", "docs/getting-started.md", "docs/windows-guide.md", "docs/verification-checklist.md",
      "docs/architecture.md", "docs/data-dictionary.md", "docs/star-schema.md", "docs/runbook.md", "docs/security.md",
      "docs/ASSUMPTIONS.md", "docs/decisions", "docs/images"]),
    ("feat(data): add Synthea sample dataset and data folders", ["data"]),
    ("feat(sql): add staging, star schema, marts and row-level security", ["sql"]),
    ("feat(etl): add extract, transform and load modules and batch scripts",
     ["src/README.md", "src/hospital_dwh/__init__.py", "src/hospital_dwh/__main__.py", "src/hospital_dwh/config.py",
      "src/hospital_dwh/logging_setup.py", "src/hospital_dwh/extract", "src/hospital_dwh/transform",
      "src/hospital_dwh/load", "src/hospital_dwh/utils", "src/hospital_dwh/README.md", "scripts"]),
    ("feat(quality): add data-quality checks and pipeline orchestration",
     ["src/hospital_dwh/quality", "src/hospital_dwh/pipeline.py", "src/hospital_dwh/cli.py"]),
    ("feat(airflow): add daily DAG with retries and failure alerting", ["dags"]),
    ("feat(docker): add Compose stack, images, Grafana dashboard and Synthea generator",
     ["docker", "docker-compose.yml", "dashboards", "synthea", "tasks.py"]),
    ("test: add unit, integration and DAG tests", ["tests"]),
    ("ci: add GitHub Actions workflow and repository templates", [".github"]),
    ("docs: add learning guide and interview notes", ["docs"]),   # whatever is left in docs/
]

TEXT_SUFFIXES = {".md", ".py", ".yml", ".yaml", ".toml", ".txt", ".sql", ".sh", ".json", ".cfg"}
SKIP_DIRS = {".git", ".venv", "__pycache__", "incoming", "raw", ".pytest_cache", ".ruff_cache"}


def git(*args: str, check: bool = True, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, check=check, text=True, capture_output=True)


def fail(message: str) -> None:
    print(f"\nERROR: {message}\n", file=sys.stderr)
    raise SystemExit(1)


def check_prerequisites(dry_run: bool) -> tuple[str, str]:
    try:
        version = git("--version").stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        fail("Git is not installed. Install it from https://git-scm.com/downloads and open a NEW terminal.")
    print(version)
    name = git("config", "--get", "user.name", check=False).stdout.strip()
    email = git("config", "--get", "user.email", check=False).stdout.strip()
    if not name or not email:
        fail("Git does not know who you are yet. Run these two commands (with YOUR data), then run this script again:\n\n"
             '    git config --global user.name "Your Name"\n'
             '    git config --global user.email "you@example.com"\n\n'
             "(The e-mail should be the one you use on GitHub, so the commits are linked to your profile.)")
    if (ROOT / ".git").exists() and not dry_run:
        fail("This folder is already a Git repository (.git exists). Nothing was changed.\n"
             "To start over, delete the .git folder first (careful: this deletes the history).")
    return name, email


def replace_placeholder(repo: str) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}", repo):
        fail(f"--repo must look like OWNER/REPO (for example ahmed-eldebeky/synthea-hospital-dwh), got: {repo!r}")
    changed = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES and path.name not in {"Makefile", "LICENSE"}:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        raw = path.read_bytes()
        if PLACEHOLDER.encode() in raw:
            path.write_bytes(raw.replace(PLACEHOLDER.encode(), repo.encode()))
            changed.append(str(path.relative_to(ROOT)).replace("\\", "/"))
    return changed


def existing(paths: list[str]) -> list[str]:
    return [p for p in paths if (ROOT / p).exists()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", help="GitHub OWNER/REPO, used to fix the badge and links in README and docs")
    parser.add_argument("--dry-run", action="store_true", help="print the plan only")
    args = parser.parse_args()

    name, email = check_prerequisites(args.dry_run)
    print(f"Commits will be authored by: {name} <{email}>")
    if args.dry_run:
        for i, (message, paths) in enumerate(COMMITS, 1):
            print(f"{i:>2}. {message}\n      {', '.join(existing(paths))}")
        return 0

    if args.repo:
        changed = replace_placeholder(args.repo)
        print(f"Replaced {PLACEHOLDER} with {args.repo} in {len(changed)} file(s).")
    elif (ROOT / "README.md").exists() and PLACEHOLDER in (ROOT / "README.md").read_text(encoding="utf-8"):
        print(f"Tip: run again with --repo YOU/REPO to replace the {PLACEHOLDER} placeholder (CI badge, links).")

    git("init", "-b", "main")
    count = 0
    for message, paths in COMMITS:
        found = existing(paths)
        if found:
            git("add", "--", *found)
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            continue                                  # nothing new in this group
        git("commit", "-m", message)
        count += 1
        print(f"  committed: {message}")
    leftovers = git("status", "--porcelain").stdout.strip()
    if leftovers:
        git("add", "-A")
        git("commit", "-m", "chore: add remaining project files")
        count += 1
        print("  committed: chore: add remaining project files")

    tracked = git("ls-files").stdout.splitlines()
    forbidden = [t for t in tracked if t == ".env" or t.startswith("data/incoming/") and not t.endswith("README.md")]
    if forbidden:
        fail(f"Unexpected tracked files: {forbidden}")
    print(f"\nDone: {count} commits on branch 'main'.\n")
    repo = args.repo or "YOUR_USERNAME/synthea-hospital-dwh"
    print("Next steps:\n"
          f"  1. On GitHub create an EMPTY repository named {repo.split('/')[-1]} (no README, no .gitignore, no licence).\n"
          f"  2. git remote add origin https://github.com/{repo}.git\n"
          "  3. git push -u origin main")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
