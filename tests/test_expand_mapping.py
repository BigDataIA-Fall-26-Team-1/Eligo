"""Tests for src/eligo/expand_mapping.py (Part 3 step 8).

Unit tests on small hand-made rows; the fixture pipeline on the constructed files in tests/fixtures/umls;
and checks on the committed files mappings/conditions_v2.csv and mappings/conditions_v2_expanded.csv
(these need no licensed files).
"""

import csv
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import expand_mapping as em  # noqa: E402

V2 = ROOT / "mappings" / "conditions_v2.csv"
EXPANDED = ROOT / "mappings" / "conditions_v2_expanded.csv"
SYNTHEA = ROOT / "mappings" / "synthea_condition_codes.csv"

# 88805009 is a 84114007 is a 56265001; 22298006 is a 56265001
ISA = [{"child_code": "88805009", "parent_code": "84114007"}, {"child_code": "84114007", "parent_code": "56265001"},
       {"child_code": "22298006", "parent_code": "56265001"}]
ANC = [{"code": c, "ancestor_code": a} for c, a in [
    ("88805009", "88805009"), ("88805009", "84114007"), ("88805009", "56265001"),
    ("84114007", "84114007"), ("84114007", "56265001"), ("56265001", "56265001"),
    ("22298006", "22298006"), ("22298006", "56265001"),
    ("44054006", "44054006"), ("44054006", "73211009"), ("73211009", "73211009"),
    ("714628002", "714628002")]]
SYN = {"88805009": "Chronic congestive heart failure (disorder)", "84114007": "Heart failure (disorder)",
       "22298006": "Myocardial infarction (disorder)", "44054006": "Diabetes mellitus type 2 (disorder)",
       "714628002": "Prediabetes (finding)"}


def _row(term, code, expand, match_on="active"):
    return {"rule_term": term, "snomed_code": code, "expand": expand, "match_on": match_on}


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_self_row_is_one_patient_code():
    out = em.expand([_row("heart failure", "88805009", "self")], SYN, ANC, ISA)
    assert [(r["patient_code"], r["distance"], r["via"]) for r in out] == [("88805009", 0, "88805009")]


def test_children_row_lists_synthea_codes_with_path():
    out = em.expand([_row("heart failure", "84114007", "children")], SYN, ANC, ISA)
    assert [(r["patient_code"], r["via"]) for r in out] == [("84114007", "84114007"),
                                                            ("88805009", "88805009 > 84114007")]


def test_broad_parent_reaches_every_child():
    out = em.expand([_row("heart disease", "56265001", "children")], SYN, ANC, ISA)
    assert {r["patient_code"] for r in out} == {"84114007", "88805009", "22298006"}
    assert {r["patient_code"]: r["distance"] for r in out}["88805009"] == 2


def test_row_reaching_no_synthea_code_stops():
    with pytest.raises(em.ExpandError, match="reaches no code"):
        em.expand([_row("ms", "24700007", "self")], SYN, ANC, ISA)


def test_t2d_guard_stops_children_expansion():
    anc = ANC + [{"code": "90781000119102", "ancestor_code": "44054006"}]
    syn = {**SYN, "90781000119102": "Microalbuminuria due to type 2 diabetes mellitus (disorder)"}
    with pytest.raises(em.ExpandError, match="type 2 diabetes guard"):
        em.expand([_row("type 2 diabetes", "44054006", "children")], syn, anc, ISA)


def test_prediabetes_never_expanded():
    anc = ANC + [{"code": "714628002", "ancestor_code": "73211009"}]       # constructed: not true in SNOMED CT
    with pytest.raises(em.ExpandError, match="prediabetes"):
        em.expand([_row("diabetes", "73211009", "children")], SYN, anc, ISA)


def test_history_of_mi_never_expanded():
    anc = ANC + [{"code": "399211009", "ancestor_code": "399211009"},
                 {"code": "399211009", "ancestor_code": "22298006"}]     # constructed: not true in SNOMED CT
    syn = {**SYN, "399211009": "History of myocardial infarction (situation)"}
    with pytest.raises(em.ExpandError, match="history of myocardial infarction"):
        em.expand([_row("myocardial infarction", "22298006", "children", "ever")], syn, anc, ISA)


def test_fixture_run():
    for script in ("ontology", "ancestors", "expand_mapping"):
        p = subprocess.run([sys.executable, f"src/eligo/{script}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    rows = _read(ROOT / "tests" / "fixtures" / "out" / "ontology" / "conditions_v2_expanded.csv")
    assert [(r["rule_term"], r["patient_code"]) for r in rows] == [
        ("type 2 diabetes", "44054006"), ("diabetes", "44054006"), ("diabetes", "90781000119102"),
        ("stroke", "230690007")]


# ---------- the committed files ----------

def test_committed_expansion_covers_every_v2_row():
    v2, expanded = _read(V2), _read(EXPANDED)
    assert {int(r["v2_row"]) for r in expanded} == set(range(1, len(v2) + 1))
    for r in expanded:
        src = v2[int(r["v2_row"]) - 1]
        assert (r["rule_term"], r["rule_code"], r["expand"]) == (src["rule_term"], src["snomed_code"], src["expand"])


def test_committed_expansion_uses_synthea_codes_and_guards():
    synthea = {r["snomed_code"] for r in _read(SYNTHEA)}
    for r in _read(EXPANDED):
        assert r["patient_code"] in synthea, r
        assert r["patient_code"] != em.PREDIABETES, r
        assert r["patient_code"] != em.HISTORY_MI, r
        if r["rule_term"] in em.T2D_TERMS or r["rule_code"] == em.T2D:
            assert r["patient_code"] == em.T2D, r
        if r["expand"] == "self":
            assert (r["patient_code"], r["distance"]) == (r["rule_code"], "0"), r
        assert r["via"].split(" > ")[0] == r["patient_code"] and r["via"].split(" > ")[-1] == r["rule_code"], r
    assert b"\r\n" not in EXPANDED.read_bytes()
