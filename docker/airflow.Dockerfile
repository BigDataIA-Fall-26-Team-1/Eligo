# Eligo Airflow (#60): the eligo_daily DAG on the committed fixture, as its own ECS task.
# Build from the repo root of a fresh clone of the final commit (so no git-ignored local files get in):
#   docker build -f docker/airflow.Dockerfile -t eligo-airflow:<tag> .
# Run: needs ELIGO_AIRFLOW_PASSWORD (Secrets Manager); UI on port 8080, user admin.
# The image holds the repo's pipeline files and the fixture only: no DVC data, no S3 access, no API key.

FROM apache/airflow:3.4.0-python3.11

USER root
RUN mkdir -p /opt/eligo && chown -R airflow:root /opt/eligo
USER airflow
WORKDIR /opt/eligo

# The pipeline's own venv, separate from Airflow's packages (same pins as the repo).
COPY --chown=airflow:root requirements.txt ./
RUN python -m venv /opt/eligo/.venv \
    && /opt/eligo/.venv/bin/pip install --no-cache-dir -r requirements.txt

# Only what the fixture run needs (checked with a run of every stage on a copy holding just these paths).
COPY --chown=airflow:root params.yaml dvc.yaml ./
COPY --chown=airflow:root src ./src
COPY --chown=airflow:root prompts ./prompts
COPY --chown=airflow:root mappings ./mappings
COPY --chown=airflow:root outputs/cache ./outputs/cache
COPY --chown=airflow:root tests/fixtures ./tests/fixtures
COPY --chown=airflow:root docker/airflow_start.py ./docker/airflow_start.py
COPY --chown=airflow:root dags/eligo_daily.py /opt/airflow/dags/eligo_daily.py

ENV ELIGO_REPO=/opt/eligo \
    ELIGO_PYTHON=/opt/eligo/.venv/bin/python \
    ELIGO_DATA_MODES=fixture \
    AIRFLOW__CORE__LOAD_EXAMPLES=False \
    AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=False \
    AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS=admin:admin \
    AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE=/opt/airflow/simple_auth_manager_passwords.json \
    AIRFLOW__API__WORKERS=1 \
    AIRFLOW__CORE__PARALLELISM=4

EXPOSE 8080
CMD ["python", "/opt/eligo/docker/airflow_start.py"]
