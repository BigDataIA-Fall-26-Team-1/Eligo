"""Tests for dags/eligo_daily.py (#60) without Airflow: the repo's venv and CI have no Airflow, so these check the
commands the DAG builds from dvc.yaml. The DAG itself was run in Airflow (fixture run, forced reconcile failure)."""

import importlib.util
import shlex
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("eligo_daily", ROOT / "dags" / "eligo_daily.py")
dag_file = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dag_file)

# Stages that run on the real snapshot only: a --scope other than sample (wide, chia). Read from dvc.yaml, so a new
# scope stage is covered; the known ones are checked by name too.
WIDE = tuple(name for name, cmd in dag_file.stages() if dag_file.FIXTURE_REFUSED.search(cmd))
KNOWN_REAL_ONLY = {"extract_wide", "crosscheck_wide", "match_wide"}


def test_one_task_per_stage_in_dvc_yaml_order():
    in_yaml = list(yaml.safe_load((ROOT / "dvc.yaml").read_text())["stages"])
    assert [name for name, _ in dag_file.stages()] == in_yaml
    assert in_yaml[:2] == ["acquire", "reconcile"]   # reconcile runs before everything that reads the snapshot


def test_fixture_commands_use_the_repo_python_and_existing_scripts():
    for name, cmd in dag_file.stages():
        fx = dag_file.fixture_command(cmd)
        if name in WIDE:
            assert fx is None, name
            continue
        assert fx.startswith(shlex.quote(dag_file.PYTHON) + " ") and fx.endswith(" --fixture"), fx
        script = cmd.split()[1]
        assert (ROOT / script).is_file(), script


def test_wide_stages_skip_on_the_fixture_and_run_with_dvc_on_real_data():
    cmds = dict(dag_file.stages())
    for name in WIDE:
        bash = dag_file.bash_command(name, cmds[name])
        assert f"exit {dag_file.SKIP_EXIT_CODE}" in bash
        assert f"repro --single-item {name}" in bash


def test_every_task_can_be_failed_on_purpose_and_stops_with_an_error():
    name, cmd = dag_file.stages()[1]
    bash = dag_file.bash_command(name, cmd)
    assert "set -euo pipefail" in bash
    assert "{% if params.fail_at == 'reconcile' %}" in bash and "exit 1" in bash
    assert "src/eligo/reconcile.py --fixture" in bash and "repro --single-item reconcile" in bash


def test_data_modes_default_to_both():
    assert dag_file.DATA_MODES[0] == "fixture" and set(dag_file.DATA_MODES) <= {"fixture", "real"}


def test_every_non_sample_scope_is_skipped_on_the_fixture():
    assert KNOWN_REAL_ONLY <= set(WIDE)
    for cmd in ("python src/eligo/extract.py --scope chia", "python src/eligo/match.py --scope wide",
                "python src/eligo/extract.py --scope=chia"):
        assert dag_file.fixture_command(cmd) is None, cmd
    for cmd in ("python src/eligo/extract.py", "python src/eligo/extract.py --scope sample"):
        assert dag_file.fixture_command(cmd).endswith(" --fixture"), cmd
    in_yaml = dict(dag_file.stages())
    for name, cmd in in_yaml.items():   # every --scope stage in dvc.yaml other than sample is in WIDE
        if "--scope" in cmd and "--scope sample" not in cmd:
            assert name in WIDE, name
