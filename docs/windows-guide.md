# Windows guide (Windows 10/11)

## 1. One-time setup

1. Install **Docker Desktop** from https://www.docker.com/products/docker-desktop/ and choose the **WSL 2** backend when asked. Restart if requested.
2. Install **Git for Windows** (https://git-scm.com/download/win) and **Python 3.10+** (https://www.python.org/downloads/ - tick *Add python.exe to PATH*).
3. Open **PowerShell** (not CMD) and check:
   ```powershell
   docker --version
   docker compose version
   git --version
   py --version
   ```

## 2. Limit Docker's memory (important on 8 GB laptops)

Create/edit `C:\Users\<you>\.wslconfig`:
```
[wsl2]
memory=4GB
processors=4
swap=2GB
```
Then in PowerShell: `wsl --shutdown` and start Docker Desktop again. The stack needs ~3 GB (FULL) or ~3.5 GB (with Grafana); LITE needs about 1.2 GB.
If the machine is slow, use **LITE mode**: `py tasks.py up --lite`.

## 3. Daily commands (PowerShell)

```powershell
git clone https://github.com/OWNER/REPO.git
cd REPO
Copy-Item .env.example .env
py tasks.py up
py tasks.py backfill
py tasks.py status
py tasks.py down
```
Use `py` instead of `python` if `python` opens the Microsoft Store.

## 4. Typical Windows problems

| Symptom | Cause | Fix |
|---------|-------|-----|
| `error during connect ... docker_engine` / `The system cannot find the file specified` | Docker Desktop is not running | Start Docker Desktop, wait for "Engine running" |
| `bind: Only one usage of each socket address` | Port 5433, 8080 or 3000 already used | Change `POSTGRES_HOST_PORT` / `AIRFLOW_HOST_PORT` / `GRAFANA_HOST_PORT` in `.env`, then `py tasks.py down` and `up` |
| `exec /opt/.../x.sh: no such file or directory` or `$'\r': command not found` | A file was checked out with Windows (CRLF) line endings | Run `git config core.autocrlf false`, delete the folder, clone again (`.gitattributes` already forces LF) |
| Containers killed (`Exited (137)`) | Out of memory | Raise `memory=` in `.wslconfig` or use LITE mode |
| `py tasks.py ...` says `Docker was not found` | Docker Desktop not installed / not in PATH | Reinstall, open a **new** PowerShell window |
| Airflow page does not load for ~1-2 minutes after `up` | The webserver is still starting | Wait; check `py tasks.py logs airflow-webserver` |
| `Running scripts is disabled on this system` | Only for `.ps1` files | This project has none; you do not need to change the policy |
| Antivirus / slow file sharing | Bind mounts on Windows are slower | Keep the project inside your user folder, not on `D:\` network drives |

## 5. Windows-specific design choices

* No `make`, no bash needed on the host: everything is `tasks.py` (standard library only).
* Scripts inside containers are started as `bash /path/script.sh`, never relying on the executable bit.
* Database files and Airflow logs live in **named Docker volumes**, not in your folder (faster and no permission problems).
* Only code and DAGs are bind-mounted (read-only).
