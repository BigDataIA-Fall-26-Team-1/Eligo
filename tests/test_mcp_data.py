"""Tests for the MCP data layer (src/eligo/mcp_data.py), on the committed 7-trial fixture.

The fixture tables, rules and match reports are generated first by the repo's own stage scripts with
--fixture (as tests/test_pipeline_fixture.py does): no AWS, no network, no API key.
"""

import csv
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import demo_data as dd  # noqa: E402
from eligo import mcp_contracts as c  # noqa: E402
from eligo import mcp_data as md  # noqa: E402
from eligo.config import load_params  # noqa: E402

FX_REPORTS = ROOT / "tests" / "fixtures" / "reports"
REF = date(2026, 12, 1)   # patients.reference_date in params.yaml


@pytest.fixture(scope="module")
def data():
    for stage in ("flatten", "extract", "match"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"
    return md.EligoData(fixture=True)


def _csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _living(data):
    return sorted(pid for pid, p in data.patients.items() if not p["DEATHDATE"])


def test_fixture_mode_reads_only_fixture_files(data):
    assert data.snapshot_id == "FIXTURE"
    fixtures = ROOT / "tests" / "fixtures"
    for key in ("flat", "coverage", "patients", "conditions"):
        assert fixtures in data.paths[key].parents, key
    assert all(fixtures in p.parents for p in data.paths["rules"])


def test_rules_come_from_every_file_and_duplicates_are_refused(data, tmp_path):
    assert len(data.rules) > 0
    params = load_params(fixture=True)
    two = [data.paths["rules"][0], data.paths["rules"][0]]
    with pytest.raises(ValueError, match="more than one rules file"):
        md.EligoData._load_rules(two)
    with pytest.raises(FileNotFoundError):
        md.EligoData._load_rules([tmp_path / "missing.parquet"])
    assert params["mcp"]["rules_paths"]   # the normal-mode list is set in params.yaml


def test_server_rules_carry_their_line_text(data):
    # the server loads rules through match.load_rules, so match_patient sees line_text as match.py does (#145)
    assert data.rules and all("line_text" in r and r["line_text"] is not None for r in data.rules)


def test_trial(data):
    t = data.trial("NCT07584135")
    c.GetTrialOutput(snapshot_id="FIXTURE", call_id="t", **t)
    assert t["nct_id"] == "NCT07584135" and t["extraction_status"] == "extracted"
    assert data.trial("NCT99999999") is None
    assert data.trial_exists("NCT07584135") and not data.trial_exists("NCT99999999")


def test_criteria_filters_paging_and_raw(data):
    nct = "NCT07584135"
    every = data.criteria(nct, include_non_criteria=True, limit=500)
    assert every["total_lines"] == data.coverage_summary(nct)["lines_in"]
    default = data.criteria(nct)
    assert all(line["kind"] not in ("heading", "blank") for line in default["lines"])
    assert all(line["raw_text"] is None for line in default["lines"])
    assert all(line["raw_text"] is not None for line in data.criteria(nct, include_raw=True)["lines"])
    page = data.criteria(nct, limit=2, offset=1)
    assert len(page["lines"]) == 2 and page["has_more"] and page["lines"][0] == default["lines"][1]
    assert default["limit"] == data.defaults["criteria_page_size"]
    c.GetCriteriaOutput(snapshot_id="FIXTURE", call_id="t", **default)


def test_manual_review_copy_matches_demo_data(data):
    summary = dd.add_manual_review(
        pd.DataFrame([{"nct_id": n, "rollup": "no_rules", "rules_evaluated": 0, **data._cov[n]}
                      for n in data.extracted]),
        data.coverage_rows)
    for row in summary.to_dict("records"):
        assert data.coverage_summary(row["nct_id"])["manual_review_lines"] == row["manual_review"]


def test_condition_labels_copy_matches_demo_data(data):
    assert data.labels == dd.condition_options(data.mapping_rows)


def test_inline_patient_copy_matches_demo_data(data):
    label = sorted(data.labels)[0]
    ours = md.inline_patient(60, "male", [label], [], data.labels, REF)
    theirs = dd.form_patient(60, "male", [label], [], data.labels, REF)
    assert ours == theirs
    with pytest.raises(md.UnknownConditionLabel) as e:
        md.inline_patient(60, "male", ["not a mapped condition"], [], data.labels, REF)
    assert e.value.allowed == sorted(data.labels)


def test_rules_for_filters_by_line_category(data):
    nct = next(r["nct_id"] for r in data.rules)
    out = data.rules_for(nct)
    assert out["n_rules"] > 0 and all(r["line_category"] == "rule" for r in out["rules"])
    assert data.rules_for(nct, "all")["n_rules"] >= out["n_rules"]
    c.GetRulesOutput(snapshot_id="FIXTURE", call_id="t", **out)


def test_patient_summary_shows_only_mapped_conditions(data):
    for pid in _living(data):
        s = data.patient_summary(pid)
        c.GetPatientSummaryOutput(snapshot_id="FIXTURE", call_id="t", **s)
        assert all(m["snomed_code"] in {r["snomed_code"] for r in data.mapping_rows} for m in s["mapped_conditions"])
        assert set(s) == set(c.GetPatientSummaryOutput.model_fields) - {"snapshot_id", "call_id"}


def test_match_gives_the_same_rollups_as_match_py(data):
    expected = _csv(FX_REPORTS / "match_summary.csv")
    for pid in _living(data):
        conds = [x for x in data.conditions if x["PATIENT"] == pid]
        out = data.match(data.patient(pid), conds)
        assert {t["nct_id"]: t["rollup"] for t in out["trials"]} == \
               {r["nct_id"]: r["rollup"] for r in expected if r["patient_id"] == pid}
        c.MatchPatientOutput(snapshot_id="FIXTURE", call_id="t", patient_label=pid[:8], **out)


def test_match_one_trial_and_without_reasons(data):
    pid = _living(data)[0]
    conds = [x for x in data.conditions if x["PATIENT"] == pid]
    one = data.match(data.patient(pid), conds, nct_id="NCT07584135", include_reasons=False)
    assert [t["nct_id"] for t in one["trials"]] == ["NCT07584135"]
    assert one["trials"][0]["rule_results"] is None


def test_search_finds_every_word_and_truncates(data):
    out = data.search("age years")
    assert out["n_hits"] > 0
    assert all("age" in h["text"].lower() and "years" in h["text"].lower() for h in out["hits"])
    small = data.search("age", limit=1)
    assert small["n_hits"] == 1 and small["truncated"]
    c.SearchCriteriaOutput(snapshot_id="FIXTURE", call_id="t", **out)


def test_data_layer_never_writes(data):
    watched = [data.paths["coverage"], data.paths["patients"], data.paths["conditions"], *data.paths["rules"]]
    before = {p: p.stat().st_mtime_ns for p in watched}
    md.EligoData(fixture=True).search("age")
    assert {p: p.stat().st_mtime_ns for p in watched} == before
