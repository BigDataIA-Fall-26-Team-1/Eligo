"""Tests for the matcher (src/eligo/match.py).

Real cases use tests/fixtures/patients, copied from the real run:
    patients.csv    3 real Synthea patients (Id, BIRTHDATE, DEATHDATE, GENDER only) plus one
                    constructed deceased record
    conditions.csv  only the rows those patients have for the codes the two trials' rules ask
                    about (44054006, 26929004), plus one constructed row for the deceased record
    rules.csv       every rule row of NCT07083336 and NCT07467460 from data/rules (rule and
                    low_confidence), so the 'rule only' filter is exercised
    coverage.csv    the two trials' rows of reports/coverage.csv (nct_id, line_no, category)
and the real mapping, mappings/conditions_v1.csv. Constructed cases are labelled.
"""

import csv
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.match import completed_units, load_mapping, match, patient_codes, rollup  # noqa: E402

FX = ROOT / "tests" / "fixtures" / "patients"
MAPPING = ROOT / "mappings" / "conditions_v1.csv"
REF = date(2026, 12, 1)   # patients.reference_date in params.yaml
P_ALZ = "144c2edf-4222-3b90-4b5a-7e2af50b8930"
P_NO_T2D = "08917fa9-c6ca-7569-27d5-b655cb688998"
P_T2D = "75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8"
T2D_TERMS = ("type 2 diabetes", "type 2 diabetes mellitus", "t2d", "pregestational type 2 diabetes")


def _csv(name):
    with open(FX / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _typed_rules():
    rows = _csv("rules.csv")
    for r in rows:
        r["line_no"], r["rule_index"] = int(r["line_no"]), int(r["rule_index"])
        r["value_number"] = float(r["value_number"]) if r["value_number"] else None
        for k in ("unit", "value_text"):
            r[k] = r[k] or None
    return rows


@pytest.fixture(scope="module")
def real():
    results, summary = match(_csv("patients.csv"), _csv("conditions.csv"), _typed_rules(),
                             load_mapping(MAPPING), _csv("coverage.csv"), REF)
    by_pair = {}
    for r in results:
        by_pair.setdefault((r["patient_id"], r["nct_id"]), []).append(
            (r["line_no"], r["rule_index"], r["field"], r["outcome"], r["reason"]))
    return {(s["patient_id"], s["nct_id"]): s for s in summary}, by_pair


# ---------- the three approved real pairs ----------

def test_real_possible_match(real):
    summary, rows = real
    s = summary[(P_ALZ, "NCT07467460")]
    assert s["rollup"] == "possible_match" and (s["n_pass"], s["n_fail"], s["n_unknown"]) == (1, 0, 0)
    assert rows[(P_ALZ, "NCT07467460")] == [(12, 0, "condition_present", "pass", "found 26929004 (active)")]
    # "based on 1 rule": 18 lines in, 8 declined
    assert (s["rules_evaluated"], s["lines_in"], s["rule_lines"], s["declined_lines"]) == (1, 18, 1, 8)
    assert (s["low_confidence_lines"], s["triaged_lines"], s["refused_lines"]) == (0, 0, 0)


NCT07083336_UNKNOWN = [
    (3, 1, "condition_present", "unknown", "term 'nafld' not mapped"),
    (5, 0, "lab_range", "unknown", "lab_range not matched in prototype"),
    (39, 0, "condition_present", "unknown", "term 'uncontrolled thyroid dysfunction' not mapped"),
    (45, 0, "pregnancy", "unknown", "pregnancy not matched in prototype"),
]


def test_real_excluded_by_not_in_record(real):
    summary, rows = real
    s = summary[(P_NO_T2D, "NCT07083336")]
    assert s["rollup"] == "excluded" and (s["n_pass"], s["n_fail"], s["n_unknown"]) == (2, 1, 4)
    got = rows[(P_NO_T2D, "NCT07083336")]
    assert (3, 0, "condition_present", "fail", "not in record (active, 1 mapped code)") in got
    assert (4, 0, "age", "pass", "age 29 years, allowed >= 18 years") in got
    assert (4, 1, "age", "pass", "age 29 years, allowed <= 75 years") in got
    assert all(u in got for u in NCT07083336_UNKNOWN) and len(got) == 7


def test_real_possible_needs_info(real):
    summary, rows = real
    s = summary[(P_T2D, "NCT07083336")]
    # 75d6a35c is male: the line 45 pregnancy exclusion passes (#145), the other 3 rules stay unknown
    assert s["rollup"] == "possible_needs_info" and (s["n_pass"], s["n_fail"], s["n_unknown"]) == (4, 0, 3)
    got = rows[(P_T2D, "NCT07083336")]
    assert (3, 0, "condition_present", "pass", "found 44054006 (active)") in got
    assert (4, 0, "age", "pass", "age 60 years, allowed >= 18 years") in got
    assert (4, 1, "age", "pass", "age 60 years, allowed <= 75 years") in got
    assert (45, 0, "pregnancy", "pass", "GENDER M, not pregnant") in got
    assert all(u in got for u in NCT07083336_UNKNOWN if u[2] != "pregnancy")


def test_real_low_confidence_rules_are_not_evaluated(real):
    # NCT07083336 has 23 rule rows; 16 are low_confidence (one is 'stroke', a mapped term).
    summary, rows = real
    s = summary[(P_T2D, "NCT07083336")]
    assert s["rules_evaluated"] == 7 and len(_typed_rules()) == 23
    assert (s["lines_in"], s["rule_lines"], s["low_confidence_lines"]) == (46, 5, 6)
    assert (s["declined_lines"], s["triaged_lines"], s["refused_lines"]) == (25, 0, 5)
    assert {line for line, *_ in rows[(P_T2D, "NCT07083336")]} == {3, 4, 5, 39, 45}


def test_deceased_record_is_left_out(real):
    # Constructed: the deceased record has active 26929004, so alive it would match NCT07467460.
    summary, rows = real
    assert {p for p, _ in summary} == {P_ALZ, P_NO_T2D, P_T2D}
    assert not any(p == "constructed-deceased" for p, _ in rows)


# ---------- the mapping ----------

def test_t2d_terms_map_to_44054006_only():
    m = load_mapping(MAPPING)
    assert all(m[t]["codes"] == {"44054006"} and m[t]["match_on"] == "active" for t in T2D_TERMS)
    assert not any("714628002" in v["codes"] for v in m.values())   # prediabetes is never diabetes


def test_t2d_complication_code_alone_is_not_t2d():
    # Constructed, from the data-quality finding: a kidney "due to type 2 diabetes" code plus
    # active prediabetes, and no 44054006 record.
    rules = [_rule("inclusion", "condition_present", value_text="type 2 diabetes")]
    conds = [_cond("P1", "90781000119102"), _cond("P1", "714628002")]
    rows = _results(rules, conds, load_mapping(MAPPING))
    assert rows[0][:2] == ("fail", "not in record (active, 1 mapped code)")


# ---------- constructed cases ----------

def _rule(section, field, op="present", value=None, unit=None, value_text=None, nct="NCT_C", line_no=1):
    return {"nct_id": nct, "line_no": line_no, "rule_index": 0, "section": section, "field": field,
            "op": op, "value_number": value, "unit": unit, "value_text": value_text,
            "source_span": f"span {line_no}", "line_category": "rule"}


def _cond(patient, code, stop=""):
    return {"START": "2020-01-01", "STOP": stop, "PATIENT": patient, "CODE": code, "DESCRIPTION": "x"}


def _patient(pid="P1", birth="1980-01-01", gender="F", death=""):
    return {"Id": pid, "BIRTHDATE": birth, "DEATHDATE": death, "GENDER": gender}


MAP = {"term a": {"codes": {"111"}, "match_on": "active"}, "term e": {"codes": {"111"}, "match_on": "ever"}}


def _results(rules, conds=(), mapping=MAP, patients=None, coverage=()):
    results, _ = match(patients or [_patient()], list(conds), rules, mapping, list(coverage), REF)
    return [(r["outcome"], r["reason"], r["line_no"]) for r in results]


def test_inactive_condition_active_versus_ever():
    conds = [_cond("P1", "111", stop="2024-05-01")]
    active = _results([_rule("inclusion", "condition_present", value_text="term a")], conds)
    ever = _results([_rule("inclusion", "condition_present", value_text="term e")], conds)
    assert active[0][:2] == ("fail", "not in record (active, 1 mapped code)")
    assert ever[0][:2] == ("pass", "found 111 (on record)")


def test_unmapped_term_is_unknown():
    assert _results([_rule("inclusion", "condition_present", value_text="Gout")])[0][:2] == \
        ("unknown", "term 'gout' not mapped")


@pytest.mark.parametrize("section,field,has_it,outcome", [
    ("inclusion", "condition_present", True, "pass"),
    ("inclusion", "condition_present", False, "fail"),
    ("exclusion", "condition_present", True, "fail"),
    ("exclusion", "condition_present", False, "pass"),
    ("inclusion", "condition_absent", True, "fail"),
    ("inclusion", "condition_absent", False, "pass"),
    ("exclusion", "condition_absent", True, "pass"),
    ("exclusion", "condition_absent", False, "fail"),
])
def test_condition_exclusion_flip_and_absent(section, field, has_it, outcome):
    conds = [_cond("P1", "111")] if has_it else []
    assert _results([_rule(section, field, value_text="term a")], conds)[0][0] == outcome


@pytest.mark.parametrize("section,op,value,birth,outcome", [
    ("inclusion", "gte", 18, "2008-12-01", "pass"),    # 18th birthday on the reference date
    ("inclusion", "gte", 18, "2008-12-02", "fail"),    # one day short: 17 completed years
    ("inclusion", "gt", 75, "1951-12-01", "fail"),     # exactly 75 is not over 75
    ("inclusion", "gt", 75, "1951-11-30", "fail"),     # still 75 completed years
    ("inclusion", "lte", 65, "1961-06-01", "pass"),    # 65 years and 6 months counts as 65
    ("exclusion", "lt", 18, "2008-12-02", "fail"),     # exclusion "under 18" flips to a lower bound
    ("exclusion", "lt", 18, "2008-12-01", "pass"),
    ("exclusion", "gt", 80, "1946-01-01", "pass"),     # 80: not over 80
])
def test_age_in_completed_years(section, op, value, birth, outcome):
    rule = _rule(section, "age", op=op, value=float(value), unit="years")
    assert _results([rule], patients=[_patient(birth=birth)])[0][0] == outcome


def test_age_reason_months_and_eq():
    assert completed_units(date(2026, 5, 2), REF, "months") == 6
    assert completed_units(date(2026, 5, 1), REF, "months") == 7
    six_months = _rule("inclusion", "age", op="gte", value=6.0, unit="months")
    assert _results([six_months], patients=[_patient(birth="2026-05-02")])[0][:2] == \
        ("pass", "age 6 months, allowed >= 6 months")
    assert _results([_rule("inclusion", "age", op="eq", value=30.0, unit="years")])[0][0] == "unknown"


@pytest.mark.parametrize("section,want,gender,outcome", [
    ("inclusion", "female", "F", "pass"), ("inclusion", "female", "M", "fail"),
    ("exclusion", "female", "F", "fail"), ("exclusion", "female", "M", "pass"),
    ("inclusion", "female", "", "unknown"),
])
def test_sex(section, want, gender, outcome):
    rule = _rule(section, "sex", op="eq", value_text=want)
    assert _results([rule], patients=[_patient(gender=gender)])[0][0] == outcome


def test_trial_without_matchable_rules_is_no_rules():
    coverage = [{"nct_id": "NCT_EMPTY", "line_no": "1", "category": "decline:administrative"}]
    _, summary = match([_patient()], [], [], MAP, coverage, REF)
    assert [(s["nct_id"], s["rollup"], s["rules_evaluated"], s["declined_lines"]) for s in summary] == \
        [("NCT_EMPTY", "no_rules", 0, 1)]


def test_rollup_order():
    assert rollup([]) == "no_rules"
    assert rollup(["pass", "unknown", "fail"]) == "excluded"
    assert rollup(["pass", "unknown"]) == "possible_needs_info"
    assert rollup(["pass", "pass"]) == "possible_match"


def test_only_mapped_codes_are_kept_and_named():
    conds = [_cond("P1", "111"), _cond("P1", "999999")]
    assert patient_codes(conds, {"111"}) == {"P1": {"111": True}}
    reasons = [r[1] for r in _results([_rule("inclusion", "condition_present", value_text="term a")], conds)]
    assert not any("999999" in r for r in reasons)


def test_deceased_patient_gets_no_rows():
    rule = _rule("inclusion", "age", op="gte", value=18.0, unit="years")
    patients = [_patient("ALIVE"), _patient("DEAD", death="2025-01-01")]
    results, summary = match(patients, [], [rule], MAP, [], REF)
    assert {r["patient_id"] for r in results} == {s["patient_id"] for s in summary} == {"ALIVE"}
