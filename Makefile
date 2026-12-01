# OPTIONAL convenience wrapper. Everything is implemented in tasks.py (works on Windows without make).
PY ?= python

.PHONY: up up-lite dashboard down status backfill dq test lint reset clean
up:        ; $(PY) tasks.py up
up-lite:   ; $(PY) tasks.py up --lite
dashboard: ; $(PY) tasks.py up --dashboard
down:      ; $(PY) tasks.py down
status:    ; $(PY) tasks.py status
backfill:  ; $(PY) tasks.py backfill
dq:        ; $(PY) tasks.py dq $(DATE)
test:      ; $(PY) tasks.py test
lint:      ; $(PY) tasks.py lint
reset:     ; $(PY) tasks.py reset
clean:     ; $(PY) tasks.py clean
