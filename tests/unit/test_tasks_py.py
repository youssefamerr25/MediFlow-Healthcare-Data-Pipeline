"""tasks.py is the cross-platform entry point for teammates: it must import everywhere and expose every promised command."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def tasks():
    spec = importlib.util.spec_from_file_location("tasks_module", ROOT / "tasks.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_promised_command_exists(tasks):
    parser = tasks.build_parser()
    choices = set(parser._subparsers._group_actions[0].choices)
    promised = {"up", "down", "status", "backfill", "run-day", "dq", "test", "lint", "psql", "logs", "generate-data",
                "reset", "clean"}
    assert promised <= choices


def test_help_runs_without_any_dependency():
    result = subprocess.run([sys.executable, str(ROOT / "tasks.py"), "--help"], capture_output=True, text=True, check=False)
    assert result.returncode == 0 and "backfill" in result.stdout


def test_env_parser_and_env_creation(tasks, tmp_path, monkeypatch):
    example = tmp_path / ".env.example"
    example.write_text("# comment\nA=1\nB = two words \n\nC=\n", encoding="utf-8")
    monkeypatch.setattr(tasks, "ENV_EXAMPLE", example)
    monkeypatch.setattr(tasks, "ENV_FILE", tmp_path / ".env")
    tasks.ensure_env()
    assert tasks.read_env() == {"A": "1", "B": "two words", "C": ""}
    (tmp_path / ".env").write_text("A=changed\n", encoding="utf-8")
    tasks.ensure_env()                                   # never overwrites an existing .env
    assert tasks.read_env() == {"A": "changed"}


def test_docker_missing_gives_friendly_exit(tasks, monkeypatch, capsys):
    monkeypatch.setattr(tasks.shutil, "which", lambda name: None)
    assert tasks.docker_available() is False
    assert "Docker Desktop" in capsys.readouterr().err


def test_python_for_dev_falls_back_to_current_interpreter(tasks, tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, "VENV", tmp_path / "missing-venv")
    assert tasks.python_for_dev() == sys.executable


def test_compose_file_and_env_example_exist_next_to_tasks_py(tasks):
    assert (ROOT / "docker-compose.yml").exists() and tasks.ENV_EXAMPLE.exists()
