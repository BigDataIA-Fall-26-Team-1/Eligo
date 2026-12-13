"""Tests for src/eligo/candidates.py (Part 3 step 6).

Uses the fixed HashEmbedding, never the real model, so no download and no network. Names come from the
constructed files in tests/fixtures/umls (see its README.md). No licensed files are needed.
"""

import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import candidates as ca  # noqa: E402

FX_META = ROOT / "tests" / "fixtures" / "umls" / "META"
OUT = ROOT / "tests" / "fixtures" / "out" / "ontology"

CONCEPTS = {
    "44054006": {"name": "Type 2 diabetes mellitus", "synthea": "Y", "active": "Y"},
    "73211009": {"name": "Diabetes mellitus", "synthea": "N", "active": "Y"},
    "230690007": {"name": "Cerebrovascular accident", "synthea": "Y", "active": "Y"},
    "26929004": {"name": "Alzheimer's disease", "synthea": "Y", "active": "Y"},
}
NAMES = [("44054006", "Type 2 diabetes mellitus"), ("44054006", "Diabetes mellitus type 2"),
         ("73211009", "Diabetes mellitus"), ("230690007", "Cerebrovascular accident"),
         ("26929004", "Alzheimer's disease")]


@pytest.fixture
def index(tmp_path):
    col = ca.build_index(tmp_path / "chroma", NAMES, CONCEPTS, ca.HashEmbedding())
    exact = {}
    for code, name in NAMES:
        exact.setdefault(ca.normalize(name), set()).add(code)
    return col, exact


def test_normalize():
    assert ca.normalize("  Heart   Failure ") == "heart failure"


def test_hash_embedding_is_fixed_and_unit_length():
    e = ca.HashEmbedding()
    a, b = e(["heart failure"])[0], e(["heart failure"])[0]
    assert a == b and len(a) == 64
    assert math.isclose(sum(x * x for x in a), 1.0, rel_tol=1e-9)


def test_only_the_pinned_model_is_accepted():
    with pytest.raises(ca.BuildError, match="not supported"):
        ca.model_embedding("some-other-model")


def test_slice_names_skip_suppressed_foreign_and_outside_codes():
    slice_codes = {"44054006", "73211009", "999999001"}
    names = ca.slice_names(FX_META / "MRCONSO.RRF", slice_codes)
    texts = {n for _, n in names}
    assert {"Type 2 diabetes mellitus", "Diabetes mellitus type 2", "Diabetes mellitus"} <= texts
    assert "NIDDM" not in texts and "Diabetes mellitus, NOS" not in texts      # suppressed (SUPPRESS O)
    assert "Diabetes tipo 2" not in texts                                        # not English
    assert {c for c, _ in names} <= slice_codes                                  # nothing outside the slice


def test_exact_match_comes_first(index):
    col, exact = index
    out = ca.lookup_candidates("diabetes mellitus", col, CONCEPTS, exact, k=3)
    assert out[0]["snomed_code"] == "73211009" and out[0]["method"] == "exact" and out[0]["rank"] == 1


def test_candidates_are_distinct_slice_codes_up_to_k(index):
    col, exact = index
    out = ca.lookup_candidates("diabetes", col, CONCEPTS, exact, k=3)
    codes = [r["snomed_code"] for r in out]
    assert len(codes) == 3 and len(set(codes)) == 3 and set(codes) <= set(CONCEPTS)
    assert [r["rank"] for r in out] == [1, 2, 3]


def test_k_larger_than_the_index(index):
    col, exact = index
    assert len(ca.lookup_candidates("stroke", col, CONCEPTS, exact, k=10)) == len(CONCEPTS)


def test_fixture_run():
    for script in ("src/eligo/ontology.py", "src/eligo/candidates.py"):
        p = subprocess.run([sys.executable, script, "--fixture"], cwd=ROOT, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    s = json.loads(p.stdout[p.stdout.index("{"):])
    assert s["slice_codes"] == 11 and s["names_indexed"] == 12 and s["terms"] == 5
    assert s["v1_rows_with_code_in_candidates"] == 1
    assert s["v1_rows_not_found"] == ["made-up term -> 888888888"]
    with open(OUT / "candidates_terms.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    top = [r for r in rows if r["rule_term"] == "type 2 diabetes mellitus" and r["rank"] == "1"][0]
    assert top["snomed_code"] == "44054006" and top["method"] == "exact"
    assert b"\r\n" not in (OUT / "candidates_terms.csv").read_bytes()
