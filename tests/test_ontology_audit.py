"""Tests for src/eligo/ontology_audit.py (Part 3 step 5).

Runs the fixture pipeline (ontology.py, ancestors.py, ontology_audit.py, all with --fixture) on the
constructed files in tests/fixtures/umls, and checks collect() directly with small summaries.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology_audit as oa  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "out" / "reports"


@pytest.fixture(scope="module")
def audit():
    for script in ("src/eligo/ontology.py", "src/eligo/ancestors.py", "src/eligo/ontology_audit.py"):
        p = subprocess.run([sys.executable, script, "--fixture"], cwd=ROOT, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    return json.loads((OUT / "ontology_audit.json").read_text(encoding="utf-8"))


def test_counts_come_from_the_build(audit):
    assert audit["slice"]["concepts"] == 11 and audit["slice"]["isa_links"] == 9
    assert audit["ancestors"]["rows"] == 40 and audit["ancestors"]["max_depth"] == 6
    assert audit["synthea"]["condition_codes"] == 6


def test_inactive_seeds_and_t2d_children_are_listed(audit):
    assert [r["snomed_code"] for r in audit["inactive_seeds_exact_match_only"]] == ["999999001"]
    assert audit["ancestors"]["synthea_codes_under_44054006"] == ["90781000119102"]


def test_fixture_hash_check_is_reported_as_not_checked(audit):
    assert audit["versions"]["umls_sha256_checked_during_build"] is False
    assert "not checked (fixture)" in audit["checks"].values()


def test_report_files_are_lf_and_hold_no_umls_names(audit):
    md = (OUT / "ontology_audit.md").read_bytes()
    assert b"\r\n" not in md and b"\r\n" not in (OUT / "ontology_audit.json").read_bytes()
    text = md.decode("utf-8")
    for umls_name in ("Clinical finding", "Disorder of endocrine system", "Diabetes Mellitus, Type 2"):
        assert umls_name not in text        # names from the (constructed) UMLS files never reach the report
    assert "## Governance and freshness" in text


def test_failed_known_pair_stops():
    slice_summary = {"known_pair_check": "failed", "sha256_checked": True}
    with pytest.raises(ValueError, match="known_pair_check"):
        oa.collect(slice_summary, {"known_child_check": "passed"}, [], {}, {}, False)
