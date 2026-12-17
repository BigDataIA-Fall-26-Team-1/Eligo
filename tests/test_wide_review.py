"""Tests for src/eligo/wide_review.py: the review sheet for the wide sample's top condition terms.

Unit tests on top_terms, and the fixture run (constructed UMLS files, hash embedding; no licence, no network).
"""

import csv
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import wide_review as wr  # noqa: E402


def test_top_terms_sorts_by_rules_merges_spellings_and_cuts():
    rows = [{"rule_term": "HIV", "rules": "136"}, {"rule_term": "stroke", "rules": "7"},
            {"rule_term": " hiv ", "rules": "4"}, {"rule_term": "asthma", "rules": "7"}]
    assert wr.top_terms(rows, 2) == [("hiv", 140), ("asthma", 7)]


def test_top_terms_accepts_other_column_names():
    assert wr.top_terms([{"term": "copd", "n_rules": "12"}], 5) == [("copd", 12)]


def test_top_terms_without_a_term_column_stops():
    with pytest.raises(wr.ReviewError, match="no term column"):
        wr.top_terms([{"name": "x", "rules": "1"}], 5)


def test_fixture_run_writes_the_sheet_with_guards(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("rule_term,rules,already_in_mapping\nType 2 diabetes mellitus,50,yes\ndiabetes,32,yes\n"
                     "stroke,7,yes\nalzheimer disease,4,no\n", encoding="utf-8")
    for script in ("ontology", "ancestors", "candidates"):
        p = subprocess.run([sys.executable, f"src/eligo/{script}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    p = subprocess.run([sys.executable, "src/eligo/wide_review.py", "--fixture", "--terms", str(terms), "--top", "3"],
                       cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    with open(ROOT / "tests" / "fixtures" / "out" / "ontology" / "wide_review.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [r["rule_term"] for r in rows if r["rank"] == "1"] == ["type 2 diabetes mellitus", "diabetes", "stroke"]
    assert all(r["decision"] == "" for r in rows)
    guards = {r["snomed_code"]: r["guard"] for r in rows if r["guard"]}
    assert guards.get("714628002") == "prediabetes: never map"
    assert guards.get("44054006") == "T2D guard: only with expand = self"


def test_missing_terms_file_column_stops_and_writes_nothing(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("name,rules\nx,1\n", encoding="utf-8")
    p = subprocess.run([sys.executable, "src/eligo/wide_review.py", "--fixture", "--terms", str(bad)],
                       cwd=ROOT, capture_output=True, text=True)
    assert p.returncode != 0 and "no term column" in p.stdout + p.stderr
