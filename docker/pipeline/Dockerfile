# LITE mode image: just Python + pipeline dependencies (no Airflow). Multi-arch base image.
FROM python:3.15-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/opt/project/src \
    PROJECT_ROOT=/opt/project

WORKDIR /opt/project
COPY requirements/base.txt /tmp/requirements/base.txt
RUN pip install -r /tmp/requirements/base.txt

# Code is bind-mounted by docker-compose.yml. Usage: docker compose run --rm pipeline run-batch --batch 2026-10-01
ENTRYPOINT ["python", "-m", "hospital_dwh.cli"]
CMD ["--help"]
