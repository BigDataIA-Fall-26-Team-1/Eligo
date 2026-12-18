"""Tests for src/eligo/ontology_match_diff.py (Part 3 step 10.3).

Matching runs on constructed patients and rules with the committed mappings (mappings/conditions_v1.csv and
mappings/conditions_v2_expanded.csv), so no DVC data and no licensed files are needed. Each check that must stop
the script is shown failing on a constructed case.
"""

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import match as m  # noqa: E402
from eligo import ontology_match_diff as d  # noqa: E402

V1 = m.load_mapping(ROOT / "mappings" / "conditions_v1.csv")
V2 = m.load_mapping(ROOT / "mappings" / "conditions_v2_expanded.csv")
REF = date(2026, 12, 1)


def _rule(term, line_no=1, section="inclusion", field="condition_present", nct="NCT_C"):
    return {"nct_id": nct, "line_no": line_no, "rule_index": 0, "section": section, "field": field,
            "op": "present", "value_number": None, "unit": None, "value_text": term,
            "source_span": f"span {line_no}", "line_category": "rule"}


def _age_rule(line_no):
    return {**_rule(None, line_no=line_no, field="age"), "op": "gte", "value_number": 18.0, "unit": "years"}


def _patient(pid):
    return {"Id": pid, "BIRTHDATE": "1960-01-01", "DEATHDATE": "", "GENDER": "M"}


def _cond(pid, code):
    return {"START": "2020-01-01", "STOP": "", "PATIENT": pid, "CODE": code, "DESCRIPTION": "x"}


def _run(rules, patients, conds, before=V1, after=V2):
    b_res, b_sum = m.match(patients, conds, rules, before, [], REF)
    a_res, a_sum = m.match(patients, conds, rules, after, [], REF)
    return d.compare(rules, b_res, a_res, b_sum, a_sum, before, after)


def test_touched_terms_in_the_committed_mappings():
    touched = set(d.touched_terms(V1, V2))
    # of the v1 terms only heart failure is widened; every other touched term is new in v2 (wide rows included)
    assert sorted(touched & set(V1)) == ["heart failure"]
    assert touched - set(V1) == set(V2) - set(V1)
    assert {"diabetes", "heart disease", "malignant disease", "secondary forms of diabetes"} <= touched


def test_newly_mapped_term_changes_unknown_to_pass_with_the_path():
    rules = [_rule("heart disease"), _age_rule(2)]
    rows, s = _run(rules, [_patient("P1")], [_cond("P1", "49436004")])     # atrial fibrillation
    assert [(r["rule_term"], r["outcome_before"], r["outcome_after"]) for r in rows] == \
        [("heart disease", "unknown", "pass")]
    assert rows[0]["reason_before"] == "term 'heart disease' not mapped"
    assert rows[0]["reason_after"] == \
        "found 49436004 (active), a kind of 56265001 (49436004 > 17366009 > 870575001 > 56265001)"
    assert s["rollup_transitions"] == {"possible_needs_info -> possible_match": 1}
    assert s["changes_by_term"] == {"heart disease": {"unknown -> pass": 1}}
    assert s["checks"]["type_2_diabetes_terms_changes"] == 0


def test_widened_term_changes_fail_to_pass_and_reason_only():
    rules = [_rule("heart failure")]
    patients = [_patient("P1"), _patient("P2")]
    rows, s = _run(rules, patients, [_cond("P1", "84114007")])   # P1: heart failure; P2: no code
    got = {r["patient_id"]: (r["outcome_before"], r["outcome_after"], r["reason_after"]) for r in rows}
    assert got == {"P1": ("fail", "pass", "found 84114007 (active)"),
                   "P2": ("fail", "fail", "not in record (active, 2 mapped codes)")}
    assert (s["rule_outcomes_changed"], s["reasons_changed_same_outcome"]) == (1, 1)
    assert s["changes_by_term"] == {"heart failure": {"fail -> pass": 1, "reason only": 1}}


def test_t2d_and_unchanged_terms_do_not_change():
    rules = [_rule("type 2 diabetes"), _rule("stroke", line_no=2)]
    rows, s = _run(rules, [_patient("P1")], [_cond("P1", "44054006"), _cond("P1", "90781000119102")])
    assert rows == [] and s["rollups_changed"] == 0


def test_a_t2d_change_stops():
    after = {**V2, "type 2 diabetes": {"codes": {"44054006", "90781000119102"}, "match_on": "active", "paths": {}}}
    with pytest.raises(d.DiffError, match="type 2 diabetes"):
        _run([_rule("type 2 diabetes")], [_patient("P1")], [_cond("P1", "90781000119102")], after=after)


def test_an_outcome_becoming_unknown_stops():
    after = {k: v for k, v in V2.items() if k != "stroke"}
    with pytest.raises(d.DiffError, match="became unknown"):
        _run([_rule("stroke")], [_patient("P1")], [], after=after)


def test_a_change_outside_condition_rules_stops():
    rules = [_age_rule(1)]
    b_res, b_sum = m.match([_patient("P1")], [], rules, V1, [], REF)
    a_res = [{**b_res[0], "outcome": "fail", "reason": "constructed"}]
    with pytest.raises(d.DiffError, match="only condition rules may change"):
        d.compare(rules, b_res, a_res, b_sum, b_sum, V1, V2)


def test_a_change_in_an_untouched_term_stops():
    rules = [_rule("stroke")]
    b_res, b_sum = m.match([_patient("P1")], [], rules, V1, [], REF)
    a_res = [{**b_res[0], "outcome": "pass", "reason": "constructed"}]
    with pytest.raises(d.DiffError, match="does not touch it"):
        d.compare(rules, b_res, a_res, b_sum, b_sum, V1, V2)


def test_different_rule_outcomes_stop():
    rules = [_rule("stroke")]
    b_res, b_sum = m.match([_patient("P1")], [], rules, V1, [], REF)
    with pytest.raises(d.DiffError, match="different rule outcomes"):
        d.compare(rules, b_res, [], b_sum, b_sum, V1, V2)


def test_unknowns_from_unmapped_terms_are_counted_before_and_after():
    rules = [_rule("heart disease"), _rule("nafld", line_no=2)]      # heart disease is mapped only after
    _, s = _run(rules, [_patient("P1")], [_cond("P1", "49436004")])     # atrial fibrillation
    assert s["unknown_term_not_mapped"] == {"before": 2, "after": 1}


def test_terms_mapped_counts_only_condition_terms_in_the_rules():
    _, s = _run([_rule("heart disease"), _age_rule(2)], [_patient("P1")], [])
    assert s["terms_mapped"] == {"before": 0, "after": 1}           # only "heart disease" is in these rules
    assert s["mapping_terms"] == {"before": len(V1), "after": len(V2)}
    assert s["terms_touched_by_mapping"] == ["heart disease"]
    assert s["mapping_terms_touched"] == len(d.touched_terms(V1, V2))


def test_terms_mapped_ignores_lines_that_are_not_matched():
    rules = [_rule("heart disease"), {**_rule("epilepsy", line_no=2), "line_category": "low_confidence"}]
    _, s = _run(rules, [_patient("P1")], [])
    assert s["terms_mapped"] == {"before": 0, "after": 1}           # epilepsy is mapped, but its line is not matched


def test_unknowns_from_unmapped_terms_leave_out_lab_items():
    rows = [{"outcome": "unknown", "field": "condition_present", "reason": "term 'nafld' not mapped"},
            {"outcome": "unknown", "field": "lab_range", "reason": "lab item 'egfr' not mapped"}]
    assert d.not_mapped_unknowns(rows) == 1                          # the lab item is not a condition term
