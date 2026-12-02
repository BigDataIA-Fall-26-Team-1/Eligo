"""Runs the whole pipeline on the committed fixture: no AWS, no network.

The fixture (tests/fixtures/raw/FIXTURE) holds 7 real trials, each one an example
from the cleaning log, so every stage and every cleaning rule is exercised.
"""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FX_REPORTS = ROOT / "tests" / "fixtures" / "reports"
FX_OUT = ROOT / "tests" / "fixtures" / "out"
STAGES = ["reconcile", "flatten", "audit_flatten", "cleaning_log", "metrics", "extract"]
RULES = FX_OUT / "rules" / "FIXTURE" / "rules.parquet"
FIXTURE_TRIALS = 7


def _hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.glob("*")) if p.is_file()}


@pytest.fixture(scope="module")
def fixture_run():
    real_before = _hashes(ROOT / "reports")
    shutil.rmtree(FX_OUT, ignore_errors=True)
    for f in FX_REPORTS.iterdir():
        if f.name != "manifest.json":
            f.unlink()
    for stage in STAGES:
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, f"{stage} failed:\n{p.stdout}\n{p.stderr}"
    return real_before


def _load(name):
    return json.loads((FX_REPORTS / name).read_text())


def test_reconcile_passes(fixture_run):
    assert _load("reconcile.json")["all_pass"]


def test_flatten_is_complete_and_lossless(fixture_run):
    stats = _load("flatten_stats.json")
    assert stats["rows"]["trials"] == FIXTURE_TRIALS
    assert stats["lossless_failures"] == 0


def test_audit_passes(fixture_run):
    assert _load("audit_flatten.json")["all_pass"]


def test_every_cleaning_rule_fires_on_its_example(fixture_run):
    with open(FX_REPORTS / "cleaning_log.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 8
    assert all(int(r["example_rows_affected"]) > 0 for r in rows)


def test_real_reports_are_untouched(fixture_run):
    assert _hashes(ROOT / "reports") == fixture_run

def test_metrics_summarise_the_run(fixture_run):
    m = _load("metrics.json")
    assert m["studies_downloaded"] == FIXTURE_TRIALS
    assert m["reconcile_checks_passed"] == m["reconcile_checks_total"]
    assert m["audit_checks_passed"] == m["audit_checks_total"]
    assert m["lossless_failures"] == 0
    assert m["cleaning_rules_with_verified_example"] == m["cleaning_rules"] == 8


def test_extract_replays_the_committed_cache(fixture_run):
    # Replay only: outputs/cache/ is committed, so this needs no API key and no network.
    s = _load("extract_stats.json")
    assert s["mode"] == "replay" and s["balanced"]
    assert s["lines_in"] == s["lines_accounted"] == 150
    assert s["not_recorded_unique_keys"] == 0 and "not_recorded" not in s["categories"]


def test_extract_is_deterministic(fixture_run):
    first = hashlib.sha256(RULES.read_bytes()).hexdigest()
    p = subprocess.run([sys.executable, "src/eligo/extract.py", "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert hashlib.sha256(RULES.read_bytes()).hexdigest() == first
