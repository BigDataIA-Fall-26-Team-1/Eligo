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
STAGES = ["reconcile", "flatten", "audit_flatten", "cleaning_log", "metrics", "sample", "extract",
          "crosscheck", "match"]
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


def test_crosscheck_outcomes(fixture_run):
    with open(FX_REPORTS / "agreement.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == FIXTURE_TRIALS * 3
    six = {"agree", "boundary", "disagree", "llm_only", "structured_only", "both_unrestricted"}
    assert {r["outcome"] for r in rows} <= six

    def counts(field):
        out = {}
        for r in rows:
            if r["field"] == field:
                out[r["outcome"]] = out.get(r["outcome"], 0) + 1
        return out

    assert counts("age_min") == {"agree": 2, "boundary": 1, "disagree": 1, "structured_only": 3}
    assert counts("age_max") == {"agree": 1, "both_unrestricted": 3, "structured_only": 3}
    assert counts("sex") == {"both_unrestricted": 7}
    md = (FX_REPORTS / "agreement.md").read_text()
    assert "| age_min | 2 | 1 | 1 | 0 | 3 | 0 | 2/4 = 0.500 |" in md
    assert "| age_max | 1 | 0 | 0 | 0 | 3 | 3 | 1/1 = 1.000 |" in md
    assert "| sex | 0 | 0 | 0 | 0 | 0 | 7 | n/a |" in md
    disagree, boundary = md.split("## disagree")[1].split("## boundary")
    assert "NCT00052104" in disagree and "NCT05893030" in boundary


def test_sample_on_the_fixture(fixture_run):
    s = _load("sample.json")
    assert s["mesh_term"] == "Diabetes Mellitus, Type 2" and s["eligible"] == 0 and s["selected"] == 0
    assert s["query"].count("?") == len(s["query_params"]) == 3
    with open(FX_REPORTS / "disease_area_candidates.csv") as f:
        assert len(list(csv.DictReader(f))) > 0


def test_stage_csvs_use_lf(fixture_run):
    for name in ("coverage.csv", "agreement.csv", "disease_area_candidates.csv"):
        assert b"\r" not in (FX_REPORTS / name).read_bytes(), name


MATCH_CSVS = ("match_results.csv", "match_summary.csv", "mapping_coverage.csv")


def _rows(name):
    with open(FX_REPORTS / name, newline="") as f:
        return list(csv.DictReader(f))


def test_match_one_row_per_living_patient_and_trial(fixture_run):
    # tests/fixtures/patients: 3 living patients and 1 constructed deceased record.
    summary = _rows("match_summary.csv")
    pairs = {(s["patient_id"], s["nct_id"]) for s in summary}
    assert len(summary) == len(pairs) == 3 * FIXTURE_TRIALS
    assert "constructed-deceased" not in {s["patient_id"] for s in summary}
    assert "constructed-deceased" not in {r["patient_id"] for r in _rows("match_results.csv")}
    counts = {}
    for s in summary:
        counts[s["rollup"]] = counts.get(s["rollup"], 0) + 1
    # Part 3 wide rows (#142): NCT00052104 line 3 "dementia" is now mapped (52448006 and its Synthea children):
    # 144c2edf (Alzheimer's 26929004) possible_needs_info -> possible_match; 75d6a35c possible_needs_info -> excluded
    assert counts == {"excluded": 6, "possible_needs_info": 7, "possible_match": 5, "no_rules": 3}
    assert {s["nct_id"] for s in summary if s["rollup"] == "no_rules"} == {"NCT07584135"}


def test_match_csvs_use_lf_and_are_deterministic(fixture_run):
    first = {n: hashlib.sha256((FX_REPORTS / n).read_bytes()).hexdigest() for n in MATCH_CSVS}
    for n in MATCH_CSVS:
        assert b"\r" not in (FX_REPORTS / n).read_bytes(), n
    p = subprocess.run([sys.executable, "src/eligo/match.py", "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert {n: hashlib.sha256((FX_REPORTS / n).read_bytes()).hexdigest() for n in MATCH_CSVS} == first
