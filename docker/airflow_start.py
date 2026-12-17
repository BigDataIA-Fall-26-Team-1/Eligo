"""Start command for the deployed Airflow (docker/airflow.Dockerfile): sets the admin password, then runs
`airflow standalone` (UI on port 8080, scheduler, DAG processor and triggerer in one process group, SQLite).

The password comes from ELIGO_AIRFLOW_PASSWORD (from Secrets Manager in the ECS task); it is written to the simple
auth manager's passwords file at start-up and never baked into the image. Without it the task stops."""

import json
import os
import sys
from pathlib import Path

password = os.environ.get("ELIGO_AIRFLOW_PASSWORD", "")
if not password:
    sys.exit("ELIGO_AIRFLOW_PASSWORD is not set: pass it to the task from Secrets Manager")
path = Path(os.environ["AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE"])
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({"admin": password}))
path.chmod(0o600)
os.execvp("airflow", ["airflow", "standalone"])
