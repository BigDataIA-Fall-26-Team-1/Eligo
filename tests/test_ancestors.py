"""Tests for src/eligo/ancestors.py (Part 3 step 4).

Small hand-made link sets, plus the fixture pipeline (ontology.py --fixture, then ancestors.py --fixture)
on the constructed files in tests/fixtures/umls. No licensed files are needed.
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ancestors as an  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "out" / "ontology"

# top <- disease <- diabetes <- t2d <- micro ; disease <- stroke
EDGES = [("404684003", "138875005"), ("64572001", "404684003"), ("73211009", "64572001"),
         ("44054006", "73211009"), ("90781000119102", "44054006"), ("230690007", "64572001")]
CONCEPTS = {c for e in EDGES for c in e}


def test_every_code_has_itself_at_distance_zero():
    table, _ = an.build(CONCEPTS, EDGES)
    assert all(table[c][c] == 0 for c in CONCEPTS)


def test_ancestors_and_distances():
    table, _ = an.build(CONCEPTS, EDGES)
    assert table["44054006"] == {"44054006": 0, "73211009": 1, "64572001": 2, "404684003": 3, "138875005": 4}


def test_child_satisfies_parent_never_the_reverse():
    table, _ = an.build(CONCEPTS, EDGES)
    assert "44054006" in table["90781000119102"]           # child -> parent: yes
    assert "90781000119102" not in table["44054006"]       # parent -> child: no
    assert "230690007" not in table["44054006"]            # siblings are not ancestors


def test_shortest_distance_with_two_parents():
    edges = EDGES + [("90781000119102", "64572001")]       # a second, shorter path
    table, _ = an.build(CONCEPTS, edges)
    assert table["90781000119102"]["64572001"] == 1


def test_link_to_missing_concept_stops():
    with pytest.raises(an.AncestorError, match="not in slice_concepts"):
        an.build(CONCEPTS - {"73211009"}, EDGES)


def test_own_parent_stops():
    with pytest.raises(an.AncestorError, match="own parent"):
        an.build(CONCEPTS, EDGES + [("64572001", "64572001")])


def test_loop_stops():
    with pytest.raises(an.AncestorError, match="loop"):
        an.build(CONCEPTS, EDGES + [("73211009", "90781000119102")])


def test_reversed_known_pair_stops():
    edges = [("73211009", "44054006"), ("44054006", "138875005")]
    with pytest.raises(an.AncestorError, match="known child"):
        an.build({"73211009", "44054006", "138875005"}, edges)


@pytest.fixture(scope="module")
def run():
    for script in ("src/eligo/ontology.py", "src/eligo/ancestors.py"):
        p = subprocess.run([sys.executable, script, "--fixture"], cwd=ROOT, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_fixture_run(run):
    assert run["concepts"] == 11 and run["isa_links"] == 9
    assert run["roots"] == ["138875005", "999999001"]
    assert run["inactive_seeds_exact_match_only"] == ["999999001"]
    assert run["synthea_codes_under_t2d"] == ["90781000119102"]
    assert run["max_depth"] == 6           # 90781000119102 up to 138875005


def test_fixture_ancestors_file(run):
    assert b"\r\n" not in (OUT / "ancestors.csv").read_bytes()
    with open(OUT / "ancestors.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == run["ancestor_rows"]
    assert {"code": "44054006", "ancestor_code": "73211009", "distance": "1"} in rows
