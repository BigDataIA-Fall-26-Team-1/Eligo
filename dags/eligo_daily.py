"""Part 2, #60: the eligo_daily Airflow DAG. One task per dvc.yaml stage, in dvc.yaml order.

The tasks run the same stage scripts DVC runs, read from dvc.yaml when the DAG is parsed, so the two cannot drift.
Each task runs in the repo's own .venv (not Airflow's), so Airflow's packages never mix with the pipeline's pins.

Run parameter `data`:
    fixture (default)  each stage script with --fixture: the committed 7-trial fixture, no AWS, no network, no key.
                       Stages with a --scope other than sample (extract_wide, crosscheck_wide, match_wide,
                       extract_chia) refuse --fixture by design, so they are marked skipped.
    real               `dvc repro --single-item <stage>` on the real snapshot: DVC skips a stage whose inputs have
                       not changed, and acquire stays frozen (dvc.yaml), so nothing is downloaded again.
Tasks run one after another. A task that fails (for example reconcile, which exits 1 when a check fails) stops
every later task: they are marked upstream_failed and never run.
Run parameter `fail_at` (empty by default): the named stage fails on purpose without running, to show that
behaviour (#60: "Failing reconcile skips later tasks").

Environment (optional): ELIGO_REPO (default: the folder above dags/), ELIGO_PYTHON (default <repo>/.venv/bin/python),
ELIGO_DVC (default <repo>/.venv/bin/dvc), ELIGO_DATA_MODES (default "fixture,real": the values `data` may take).
The deployed Airflow (docker/airflow.Dockerfile) sets ELIGO_DATA_MODES=fixture: its image holds the repo's Git files
and no DVC data, so only the fixture can run there.
"""

import os
import re
import shlex
from pathlib import Path

import yaml

REPO = Path(os.environ.get("ELIGO_REPO") or Path(__file__).resolve().parents[1])
PYTHON = os.environ.get("ELIGO_PYTHON") or str(REPO / ".venv" / "bin" / "python")
DVC = os.environ.get("ELIGO_DVC") or str(REPO / ".venv" / "bin" / "dvc")
# A stage run with --scope other than "sample" (wide, chia, ...) works on the real snapshot only: its script exits
# on --fixture. Matching any such scope, not a fixed list, keeps a new scope from failing the fixture run.
FIXTURE_REFUSED = re.compile(r"--scope[ =](?!sample\b)\S+")
SKIP_EXIT_CODE = 99                # BashOperator marks the task skipped on this exit code
DATA_MODES = [m.strip() for m in (os.environ.get("ELIGO_DATA_MODES") or "fixture,real").split(",") if m.strip()]


def stages(dvc_yaml=REPO / "dvc.yaml"):
    """(name, cmd) for every stage, in dvc.yaml order."""
    spec = yaml.safe_load(Path(dvc_yaml).read_text(encoding="utf-8"))
    return [(name, stage["cmd"]) for name, stage in spec["stages"].items()]


def fixture_command(cmd):
    """The stage command on the fixture, with the repo's python; None if the stage refuses --fixture."""
    if FIXTURE_REFUSED.search(cmd):
        return None
    if not cmd.startswith("python "):
        raise ValueError(f"expected a 'python ...' stage command, got {cmd!r}")
    return f"{shlex.quote(PYTHON)} {cmd[len('python '):]} --fixture"


def bash_command(name, cmd):
    """The shell script for one task. Jinja reads the run's params when the task runs."""
    fx = fixture_command(cmd)
    on_fixture = fx if fx else (f'echo "{name} runs on the real snapshot only (it refuses --fixture); skipped"; '
                                f"exit {SKIP_EXIT_CODE}")
    real = f"{shlex.quote(DVC)} repro --single-item {name}"
    return "\n".join([
        "set -euo pipefail",
        f"cd {shlex.quote(str(REPO))}",
        "{% if params.fail_at == '" + name + "' %}",
        f'echo "{name}: failing on purpose (fail_at={name}); later tasks must not run"; exit 1',
        "{% endif %}",
        '{% if params.data == "fixture" %}',
        on_fixture,
        "{% else %}",
        real,
        "{% endif %}",
    ])


try:
    import pendulum
    from airflow.providers.standard.operators.bash import BashOperator
    from airflow.sdk import DAG, Param
except ImportError:   # the repo's own venv (pytest, CI) has no Airflow: the helpers above are still testable
    DAG = None

if DAG is not None:
    with DAG(
        dag_id="eligo_daily",
        description="Eligo pipeline: one task per dvc.yaml stage, in order (#60)",
        schedule="@daily",
        start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
        catchup=False,
        max_active_runs=1,
        tags=["eligo"],
        params={
            "data": Param("fixture", enum=DATA_MODES,
                          description="fixture: committed 7-trial fixture; real: dvc repro on the real snapshot"),
            "fail_at": Param("", type="string",
                             description="a stage name to fail on purpose (shows that later tasks do not run)"),
        },
    ) as dag:
        previous = None
        for name, cmd in stages():
            task = BashOperator(task_id=name, bash_command=bash_command(name, cmd),
                                skip_on_exit_code=SKIP_EXIT_CODE)
            if previous is not None:
                previous >> task
            previous = task
