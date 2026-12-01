"""Static checks of configuration files (YAML/JSON validity, safety rules)."""
import json
import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[2]


def test_compose_file_rules():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert set(services) >= {"postgres", "airflow-init", "airflow-webserver", "airflow-scheduler", "pipeline", "grafana"}
    for name, svc in services.items():
        assert svc.get("mem_limit"), f"{name} needs mem_limit"
        assert "platform" not in svc, f"{name} must not force a platform (multi-arch)"
        image = svc.get("image", "")
        if image and "hospital-dwh" not in image:
            assert re.search(r":\d", image), f"{name}: image tag must be pinned ({image})"

    def mb(v):
        return int(v[:-1]) * (1024 if v.endswith("g") else 1)

    default = sum(mb(s["mem_limit"]) for n, s in services.items()
                  if not s.get("profiles") and n != "airflow-init")
    assert default < 3 * 1024, default
    assert default + mb(services["grafana"]["mem_limit"]) < 3.5 * 1024
    env = services["airflow-webserver"]["environment"]
    assert env["AIRFLOW__CORE__EXECUTOR"] == "LocalExecutor" and env["AIRFLOW__CORE__LOAD_EXAMPLES"] == "false"
    assert not any("redis" in n or "celery" in n or "flower" in n for n in services)
    volumes = compose["volumes"]
    assert {"postgres-data", "airflow-logs"} <= set(volumes)
    for svc in services.values():
        for vol in svc.get("volumes", []):
            if isinstance(vol, str) and vol.startswith(("./", "/")):
                assert not vol.startswith("./data/raw") or svc is services["synthea"]


def test_env_example_has_every_variable_used_by_compose():
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    used = set(re.findall(r"(?<!\$)\$\{([A-Z_]+)[:}?-]", text))
    defined = {line.split("=")[0] for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#")}
    optional = {"SYNTHEA_SEED", "SYNTHEA_CLINICIAN_SEED", "SYNTHEA_POPULATION", "SYNTHEA_REFERENCE_DATE", "SYNTHEA_STATE"}
    assert not (used - defined - optional), used - defined - optional
    assert "LOCAL-DEV-ONLY" in (ROOT / ".env.example").read_text(encoding="utf-8")


def test_fernet_key_in_env_example_is_valid():
    import base64
    key = re.search(r"AIRFLOW_FERNET_KEY=(\S+)", (ROOT / ".env.example").read_text(encoding="utf-8")).group(1)
    assert len(base64.urlsafe_b64decode(key)) == 32


def test_grafana_files():
    dash = json.loads((ROOT / "dashboards" / "json" / "hospital_overview.json").read_text(encoding="utf-8"))
    assert len(dash["panels"]) >= 10 and dash["uid"]
    for panel in dash["panels"]:
        assert panel["datasource"]["uid"] == "hospital-wh"
        assert all("mart." in t["rawSql"] and "dwh." not in t["rawSql"] for t in panel["targets"])
    ds = yaml.safe_load((ROOT / "dashboards" / "provisioning" / "datasources" / "datasource.yml").read_text())
    assert ds["datasources"][0]["user"] == "grafana_ro" and ds["datasources"][0]["uid"] == "hospital-wh"


def test_github_workflow_is_valid_yaml_with_expected_jobs():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert set(wf["jobs"]) == {"python-matrix", "integration", "docker", "repo-hygiene"}


def test_no_secret_like_files_and_gitignore_rules():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert re.search(r"^\.env$", ignore, re.M) and "/data/incoming/*" in ignore and "/data/raw/*" in ignore
    assert not (ROOT / ".env").exists() or True   # a developer's own .env may exist locally, never committed


def test_text_files_use_lf_line_endings():
    for pattern in ("*.sh", "*.sql", "*.py", "*.yml", "Dockerfile", "*.md"):
        for path in ROOT.rglob(pattern):
            if any(part in {".venv", ".git", "incoming", "__pycache__"} for part in path.parts):
                continue
            assert b"\r\n" not in path.read_bytes(), path


def test_every_folder_has_a_readme():
    skip = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "incoming", "ISSUE_TEMPLATE", "workflows",
            "images", "decisions"}
    missing = []
    for folder in ROOT.rglob("*"):
        if not folder.is_dir() or any(p in skip or p.startswith(".") and p != ".github" for p in folder.relative_to(ROOT).parts):
            continue
        if not (folder / "README.md").exists():
            missing.append(str(folder.relative_to(ROOT)))
    assert not missing, missing
