# ADR 0005: `tasks.py` instead of Make

**Context.** Teammates use Windows without developer tools; `make` is not available there.
**Decision.** A single standard-library Python script (`tasks.py`) wraps `docker compose` and prints each command. A `Makefile` exists only as a thin optional wrapper.
**Consequences.** Same commands on every OS; everything `tasks.py` does is also documented as a plain `docker compose` command, so it is never a black box.
