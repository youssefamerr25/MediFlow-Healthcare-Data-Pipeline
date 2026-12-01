"""scripts/bootstrap_git.py is tested in a TEMPORARY copy of the project with a temporary git identity."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _copy_project(dst: Path) -> Path:
    ignore = shutil.ignore_patterns(".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "incoming", ".env")
    target = dst / "project"
    shutil.copytree(ROOT, target, ignore=ignore)
    (target / "data" / "incoming").mkdir(parents=True, exist_ok=True)
    return target


def _env(tmp_path: Path, identity: bool) -> dict:
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tname = Test Student\n\temail = student@example.com\n" if identity else "", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM="1", HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    return env


def _run(project: Path, env: dict, *args: str):
    return subprocess.run([sys.executable, "scripts/bootstrap_git.py", *args], cwd=project, env=env, text=True,
                          capture_output=True, check=False)


def test_creates_conventional_commits_with_the_users_identity(tmp_path):
    project = _copy_project(tmp_path)
    result = _run(project, _env(tmp_path, True), "--repo", "student/synthea-hospital-dwh")
    assert result.returncode == 0, result.stderr + result.stdout
    env = _env(tmp_path, True)

    def git(*a):
        return subprocess.run(["git", *a], cwd=project, env=env, text=True, capture_output=True, check=True).stdout

    subjects = git("log", "--reverse", "--format=%s").splitlines()
    assert 9 <= len(subjects) <= 12
    assert all(s.split(":")[0].split("(")[0] in {"chore", "docs", "feat", "test", "ci"} for s in subjects), subjects
    assert subjects[0].startswith("chore") and subjects[-1].startswith("docs")
    assert set(git("log", "--format=%an <%ae>").splitlines()) == {"Test Student <student@example.com>"}
    assert git("rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    tracked = git("ls-files").splitlines()
    assert ".env" not in tracked and not any(t.startswith("data/incoming/") and not t.endswith("README.md") for t in tracked)
    assert "data/sample/patients.csv" in tracked and "tasks.py" in tracked
    assert git("status", "--porcelain").strip() == ""            # everything committed
    readme = (project / "README.md").read_text(encoding="utf-8")
    assert "student/synthea-hospital-dwh" in readme and "OWNER/REPO" not in readme


def test_aborts_without_a_git_identity(tmp_path):
    project = _copy_project(tmp_path)
    result = _run(project, _env(tmp_path, False))
    assert result.returncode == 1
    assert "git config --global user.name" in result.stderr
    assert not (project / ".git").exists()


def test_refuses_to_touch_an_existing_repository(tmp_path):
    project = _copy_project(tmp_path)
    env = _env(tmp_path, True)
    assert _run(project, env).returncode == 0
    second = _run(project, env)
    assert second.returncode == 1 and "already a Git repository" in second.stderr


def test_rejects_a_bad_repo_name(tmp_path):
    project = _copy_project(tmp_path)
    result = _run(project, _env(tmp_path, True), "--repo", "not a repo name")
    assert result.returncode == 1 and "OWNER/REPO" in result.stderr


def test_dry_run_changes_nothing(tmp_path):
    project = _copy_project(tmp_path)
    result = _run(project, _env(tmp_path, True), "--dry-run")
    assert result.returncode == 0 and "feat(sql)" in result.stdout
    assert not (project / ".git").exists()
