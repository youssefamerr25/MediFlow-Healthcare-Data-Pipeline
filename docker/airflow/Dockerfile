# Airflow 2.10.5 + our Python dependencies. Multi-arch (amd64 / arm64) base image: do NOT force a platform.
FROM apache/airflow:2.10.5-python3.11

ARG AIRFLOW_VERSION=2.10.5
ARG PYTHON_VERSION=3.11
ARG CONSTRAINTS_URL=https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt

COPY requirements/base.txt requirements/airflow-image.txt /tmp/requirements/
# The official constraints file keeps every transitive dependency compatible with this Airflow version.
RUN pip install --no-cache-dir -r /tmp/requirements/airflow-image.txt --constraint "${CONSTRAINTS_URL}"

# Code and DAGs are bind-mounted by docker-compose.yml (see PYTHONPATH there), not copied into the image.
