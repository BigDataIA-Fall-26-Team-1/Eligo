"""Tests for src/eligo/ontology_rdf.py (Part 3 step 10a).

Unit tests on small hand-made graphs (each check that must stop is shown failing), and the fixture pipeline on
the constructed files in tests/fixtures/umls (no licensed files, no network).
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology_rdf as o  # noqa: E402

# 88805009 is a 84114007 is a 56265001; 22298006 is a 56265001 and a 999; 44054006 is a 73211009
CONCEPTS = {"88805009", "84114007", "56265001", "22298006", "999", "44054006", "73211009", "714628002"}
ISA = [("88805009", "84114007"), ("84114007", "56265001"), ("22298006", "56265001"), ("22298006", "999"),
       ("44054006", "73211009")]
SYNTHEA = {"88805009", "84114007", "22298006", "44054006", "714628002"}


def _isa(pairs=ISA):
    return [{"child_code": c, "parent_code": p} for c, p in pairs]


def _closure(pairs=ISA):
    parents = {}
    for c, p in pairs:
        parents.setdefault(c, set()).add(p)
    rows = []
    for c in sorted(CONCEPTS):
        seen, todo = {c}, [c]
        while todo:
            for p in parents.get(todo.pop(), ()):
                if p not in seen:
                    seen.add(p)
                    todo.append(p)
        rows += [{"code": c, "ancestor_code": a} for a in sorted(seen)]
    return rows


def _exp(patient, rule, distance):
    return {"patient_code": patient, "rule_code": rule, "distance": str(distance)}


EXPANDED = [_exp("88805009", "56265001", 2), _exp("22298006", "56265001", 1), _exp("44054006", "44054006", 0)]


def _check(isa=ISA, ancestors=None, expanded=EXPANDED):
    g = o.build_graph(CONCEPTS, _isa(isa))
    return o.check(g, CONCEPTS, _isa(isa), _closure() if ancestors is None else ancestors, expanded, SYNTHEA)


def test_sparql_agrees_with_a_correct_ancestors_table():
    s = _check()
    assert (s["rdf_classes"], s["rdf_subclassof_statements"]) == (8, 5)
    assert s["sparql_ancestor_pairs"] == s["ancestors_csv_pairs"] == len(_closure())
    assert s["synthea_codes_under_44054006"] == [] and s["expanded_mapping_rows_checked"] == 3


def test_a_missing_parent_in_the_table_stops():
    # a bug that dropped 22298006's second parent (polyhierarchy) from ancestors.csv
    table = [r for r in _closure() if (r["code"], r["ancestor_code"]) != ("22298006", "999")]
    with pytest.raises(o.RdfCheckError, match="1 only in SPARQL"):
        _check(ancestors=table)


def test_an_extra_pair_in_the_table_stops():
    table = _closure() + [{"code": "714628002", "ancestor_code": "73211009"}]
    with pytest.raises(o.RdfCheckError, match="1 pair\\(s\\) only in ancestors.csv"):
        _check(ancestors=table)


def test_expanded_row_whose_rule_is_not_above_stops():
    with pytest.raises(o.RdfCheckError, match="does not find 73211009"):
        _check(expanded=[_exp("88805009", "73211009", 1)])


def test_expanded_row_in_the_wrong_direction_stops():
    with pytest.raises(o.RdfCheckError, match="does not find 88805009"):
        _check(expanded=[_exp("56265001", "88805009", 2)])     # a parent never satisfies a child rule


def test_prediabetes_under_diabetes_stops():
    isa = ISA + [("714628002", "73211009")]                    # constructed: not true in SNOMED CT
    table = _closure(isa)
    with pytest.raises(o.RdfCheckError, match="prediabetes"):
        _check(isa=isa, ancestors=table)


def test_synthea_code_under_t2d_must_agree_and_is_reported():
    isa = ISA + [("88805009", "44054006")]                     # constructed
    s = _check(isa=isa, ancestors=_closure(isa))
    assert s["synthea_codes_under_44054006"] == ["88805009"]


def test_fixture_run():
    for script in ("ontology", "ancestors", "expand_mapping", "ontology_rdf"):
        p = subprocess.run([sys.executable, f"src/eligo/{script}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    out = ROOT / "tests" / "fixtures" / "out"
    report = json.loads((out / "reports" / "ontology_rdf_check.json").read_text(encoding="utf-8"))
    assert (report["rdf_classes"], report["rdf_subclassof_statements"]) == (11, 9)
    assert report["sparql_ancestor_pairs"] == report["ancestors_csv_pairs"] == 40
    assert report["pairs_only_in_ancestors_csv"] == report["pairs_only_in_sparql"] == 0
    assert report["synthea_codes_under_44054006"] == ["90781000119102"]     # constructed in the fixture
    assert all(v.startswith("passed") for v in report["checks"].values())
    assert (out / "ontology" / "slice.ttl").exists()
    text = (out / "reports" / "ontology_rdf_check.json").read_text(encoding="utf-8")
    assert "Type 2 diabetes mellitus" not in text                          # no UMLS names in the report
