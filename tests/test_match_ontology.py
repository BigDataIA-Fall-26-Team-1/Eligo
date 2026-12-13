"""Tests for the Part 3 step 9 change to src/eligo/match.py: the expanded mapping and the "is a" path.

tests/test_match.py stays unchanged and proves the v1 behaviour (exact reason texts). These tests prove the
new part, on the committed files mappings/conditions_v1.csv and mappings/conditions_v2_expanded.csv (codes,
paths and Synthea's own descriptions only, no licensed files):
    a term's codes are the union of all its rows; a code reached by several rows counts once, with its
    shortest path; a hit below the rule code names the path in the reason; the closest hit is named first;
    the one match_on per term check still holds; the type 2 diabetes guard holds through matching.
Patients and conditions here are constructed.
"""

import csv
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.match import load_mapping, match  # noqa: E402

V1 = ROOT / "mappings" / "conditions_v1.csv"
EXPANDED = ROOT / "mappings" / "conditions_v2_expanded.csv"
REF = date(2026, 12, 1)   # patients.reference_date in params.yaml


def _rule(term, section="inclusion", field="condition_present"):
    return {"nct_id": "NCT_C", "line_no": 1, "rule_index": 0, "section": section, "field": field,
            "op": "present", "value_number": None, "unit": None, "value_text": term,
            "source_span": "span 1", "line_category": "rule"}


def _cond(code, stop=""):
    return {"START": "2020-01-01", "STOP": stop, "PATIENT": "P1", "CODE": code, "DESCRIPTION": "x"}


def _one(rule, codes, mapping):
    patient = {"Id": "P1", "BIRTHDATE": "1960-01-01", "DEATHDATE": "", "GENDER": "M"}
    results, _ = match([patient], [_cond(c) for c in codes], [rule], mapping, [], REF)
    assert len(results) == 1
    return results[0]["outcome"], results[0]["reason"]


@pytest.fixture(scope="module")
def v2():
    return load_mapping(EXPANDED)


def _write(path, rows):
    cols = ["rule_term", "rule_code", "expand", "match_on", "patient_code", "patient_description", "distance",
            "via", "v2_row"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(dict(zip(cols, r)))


# ---------- loading ----------

def test_v1_file_loads_as_before_with_distance_0_paths():
    m = load_mapping(V1)
    with open(V1, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for term in {r["rule_term"].strip().lower() for r in rows}:
        codes = {r["snomed_code"] for r in rows if r["rule_term"].strip().lower() == term}
        assert m[term]["codes"] == codes
        assert m[term]["paths"] == {c: (0, c, c) for c in codes}


def test_every_v1_term_keeps_its_codes_and_match_on_in_v2(v2):
    v1 = load_mapping(V1)
    for term, m in v1.items():
        assert m["codes"] <= v2[term]["codes"] and m["match_on"] == v2[term]["match_on"], term
        assert all(v2[term]["paths"][c] == (0, c, c) for c in m["codes"]), term


def test_heart_failure_is_the_union_of_its_two_rows(v2):
    hf = v2["heart failure"]
    assert hf["codes"] == {"84114007", "88805009"} and hf["match_on"] == "active"
    # 88805009 is reached by row 11 (distance 0) and row 15 (distance 2): counted once, shortest path kept
    assert hf["paths"]["88805009"] == (0, "88805009", "88805009")


def test_a_term_with_two_match_on_values_still_stops(tmp_path):
    p = tmp_path / "bad.csv"
    _write(p, [("heart failure", "88805009", "self", "active", "88805009", "x", 0, "88805009", 1),
               ("heart failure", "84114007", "children", "ever", "84114007", "x", 0, "84114007", 2)])
    with pytest.raises(ValueError, match="more than one match_on"):
        load_mapping(p)


def test_equal_distance_keeps_the_earlier_row(tmp_path):
    p = tmp_path / "tie.csv"
    _write(p, [("term", "200", "children", "active", "100", "x", 1, "100 > 200", 1),
               ("term", "300", "children", "active", "100", "x", 1, "100 > 300", 2)])
    assert load_mapping(p)["term"]["paths"]["100"] == (1, "200", "100 > 200")


# ---------- reasons ----------

def test_code_reached_by_two_rows_gives_the_plain_reason(v2):
    assert _one(_rule("heart failure"), ["88805009"], v2) == ("pass", "found 88805009 (active)")


def test_not_in_record_counts_distinct_codes(v2):
    assert _one(_rule("heart failure"), [], v2) == ("fail", "not in record (active, 2 mapped codes)")


def test_child_code_names_the_path(v2):
    assert _one(_rule("heart disease"), ["88805009"], v2) == (
        "pass", "found 88805009 (active), a kind of 56265001 (88805009 > 42343007 > 415991003 > 56265001)")


def test_closest_hit_is_named_first(v2):
    # 84114007 is 2 steps below 56265001, 88805009 is 3 steps below
    assert _one(_rule("heart disease"), ["88805009", "84114007"], v2) == (
        "pass", "found 84114007 (active), a kind of 56265001 (84114007 > 105981003 > 56265001)")


def test_exclusion_flips_with_a_child_code(v2):
    assert _one(_rule("malignant disease", section="exclusion"), ["254837009"], v2) == (
        "fail", "found 254837009 (active), a kind of 363346000 (254837009 > 188361007 > 363346000)")


def test_inactive_child_code_does_not_count_for_active(v2):
    patient = {"Id": "P1", "BIRTHDATE": "1960-01-01", "DEATHDATE": "", "GENDER": "M"}
    results, _ = match([patient], [_cond("88805009", stop="2024-01-01")], [_rule("heart disease")], v2, [], REF)
    assert (results[0]["outcome"], results[0]["reason"]) == ("fail", "not in record (active, 18 mapped codes)")


# ---------- type 2 diabetes guard ----------

def test_t2d_complication_and_prediabetes_are_not_diabetes(v2):
    codes = ["90781000119102", "714628002"]   # "due to type 2 diabetes" kidney code, active prediabetes
    assert _one(_rule("type 2 diabetes"), codes, v2) == ("fail", "not in record (active, 1 mapped code)")
    assert _one(_rule("diabetes"), codes, v2) == ("fail", "not in record (active, 2 mapped codes)")


def test_t2d_patient_meets_diabetes_through_the_hierarchy(v2):
    assert _one(_rule("type 2 diabetes"), ["44054006"], v2) == ("pass", "found 44054006 (active)")
    assert _one(_rule("diabetes"), ["44054006"], v2) == (
        "pass", "found 44054006 (active), a kind of 73211009 (44054006 > 73211009)")
