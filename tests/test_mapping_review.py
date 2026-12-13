"""Tests for src/eligo/mapping_review.py (Part 3 step 7.1): the review sheet only describes candidates.

Small hand-made rows, plus the fixture pipeline on the constructed files in tests/fixtures/umls.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import mapping_review as mr  # noqa: E402

ANC = [  # code, ancestor_code (self rows included, as ancestors.py writes them)
    {"code": "88805009", "ancestor_code": "88805009"}, {"code": "88805009", "ancestor_code": "84114007"},
    {"code": "84114007", "ancestor_code": "84114007"}, {"code": "84114007", "ancestor_code": "56265001"},
    {"code": "88805009", "ancestor_code": "56265001"}, {"code": "56265001", "ancestor_code": "56265001"},
]


def test_descendants_counts_synthea_codes_at_or_below():
    under = mr.descendants_in_synthea(ANC, synthea={"88805009", "84114007"})
    assert under["84114007"] == ["84114007", "88805009"]
    assert under["56265001"] == ["84114007", "88805009"]          # a broad parent catches both
    assert under["88805009"] == ["88805009"]


def test_review_rows_flag_v1_and_sort_by_rules():
    coverage = [{"rule_term": "heart failure", "rules": "4", "trials": "2"},
                {"rule_term": "stroke", "rules": "1", "trials": "1"}]
    v1 = [{"rule_term": "heart failure", "snomed_code": "88805009"}]
    cands = [{"rule_term": "stroke", "rank": "1", "snomed_code": "230690007", "name": "x", "method": "exact", "synthea": "Y"},
             {"rule_term": "heart failure", "rank": "1", "snomed_code": "84114007", "name": "y", "method": "exact", "synthea": "Y"},
             {"rule_term": "heart failure", "rank": "2", "snomed_code": "88805009", "name": "z", "method": "nearest", "synthea": "Y"}]
    under = mr.descendants_in_synthea(ANC, {"88805009", "84114007"})
    rows = mr.build_review(coverage, v1, cands, under)
    assert [r["rule_term"] for r in rows] == ["heart failure", "heart failure", "stroke"]
    assert [r["is_v1"] for r in rows[:2]] == ["N", "Y"]
    assert rows[0]["synthea_codes_under"] == 2 and rows[2]["synthea_codes_under"] == 0


def test_fixture_run():
    for script in ("ontology", "ancestors", "candidates", "mapping_review"):
        p = subprocess.run([sys.executable, f"src/eligo/{script}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    assert "== type 2 diabetes  (rules ?, trials ?; v1: 44054006)" in p.stdout
    assert "Wrote tests/fixtures/out/ontology/mapping_review.csv" in p.stdout
