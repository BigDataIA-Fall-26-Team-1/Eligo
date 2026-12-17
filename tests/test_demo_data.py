"""Tests for src/eligo/demo_data.py: made-up data, plus one check against the real reports when present."""

import csv
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import demo_data as dd  # noqa: E402
from eligo import match as m  # noqa: E402

REF = date(2026, 12, 1)
RULES = [
    {"nct_id": "NCT1", "line_no": 3, "rule_index": 0, "section": "inclusion", "field": "age", "op": "gte",
     "value_number": 18.0, "value_text": None, "unit": "years", "item": None, "window": None,
     "source_span": "aged 18 or older", "line_category": "rule"},
    {"nct_id": "NCT1", "line_no": 4, "rule_index": 0, "section": "inclusion", "field": "condition_present",
     "op": "present", "value_number": None, "value_text": "type 2 diabetes", "unit": None, "item": None,
     "window": None, "source_span": "type 2 diabetes", "line_category": "rule"},
    {"nct_id": "NCT1", "line_no": 5, "rule_index": 0, "section": "inclusion", "field": "lab_range", "op": "lte",
     "value_number": 10.5, "value_text": None, "unit": "%", "item": "HbA1c", "window": None,
     "source_span": "HbA1c <= 10.5%", "line_category": "rule"},
    {"nct_id": "NCT2", "line_no": 2, "rule_index": 0, "section": "exclusion", "field": "condition_present",
     "op": "present", "value_number": None, "value_text": "stroke", "unit": None, "item": None, "window": None,
     "source_span": "history of stroke", "line_category": "rule"},
]
MAPPING_ROWS = [
    {"rule_term": "type 2 diabetes", "snomed_code": "44054006", "description": "Diabetes mellitus type 2 (disorder)",
     "match_on": "active"},
    {"rule_term": "stroke", "snomed_code": "230690007", "description": "Cerebrovascular accident (disorder)",
     "match_on": "ever"},
]
COVERAGE = [{"nct_id": "NCT1", "line_no": str(i), "category": c} for i, c in
            [(1, "not_a_criterion"), (2, "not_a_criterion"), (3, "rule"), (4, "rule"), (5, "rule"),
             (6, "decline:subjective")]] + [{"nct_id": "NCT2", "line_no": "2", "category": "rule"}]


def _mapping(tmp):
    p = tmp / "map.csv"
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(MAPPING_ROWS[0]), lineterminator="\n")
        w.writeheader(); w.writerows(MAPPING_ROWS)
    return m.load_mapping(p)


def test_form_patient_has_exact_completed_age_and_resolved_past_conditions():
    opts = dd.condition_options(MAPPING_ROWS)
    p, conds = dd.form_patient(60, "male", ["Diabetes mellitus type 2 (disorder)"],
                               ["Cerebrovascular accident (disorder)"], opts, REF)
    assert m.completed_units(date.fromisoformat(p["BIRTHDATE"]), REF, "years") == 60
    assert p["GENDER"] == "M" and p["DEATHDATE"] == ""
    assert {c["CODE"]: bool(c["STOP"]) for c in conds} == {"44054006": False, "230690007": True}


def test_live_screen_uses_pipeline_matching_and_changes_with_input(tmp_path):
    mp, opts = _mapping(tmp_path), dd.condition_options(MAPPING_ROWS)
    p, conds = dd.form_patient(60, "female", ["Diabetes mellitus type 2 (disorder)"], [], opts, REF)
    res, summ = dd.screen(p, conds, RULES, mp, COVERAGE, REF)
    s = summ.set_index("nct_id")
    assert s.loc["NCT1", "rollup"] == "possible_needs_info"  # age and T2D pass, lab unknown
    assert s.loc["NCT2", "rollup"] == "possible_match"       # no stroke on record
    assert s.loc["NCT1", "manual_review"] == 6 - 3 - 2
    p2, conds2 = dd.form_patient(15, "female", [], ["Cerebrovascular accident (disorder)"], opts, REF)
    s2 = dd.screen(p2, conds2, RULES, mp, COVERAGE, REF)[1].set_index("nct_id")
    assert s2.loc["NCT1", "rollup"] == "excluded"  # age 15 fails, no T2D
    assert s2.loc["NCT2", "rollup"] == "excluded"  # history of stroke counts (match_on ever)
    assert "eligible" not in " ".join(dd.ROLLUP_LABELS.values()).lower()


def test_why_and_next_questions(tmp_path):
    mp, opts = _mapping(tmp_path), dd.condition_options(MAPPING_ROWS)
    p, conds = dd.form_patient(60, "female", ["Diabetes mellitus type 2 (disorder)"], [], opts, REF)
    res, summ = dd.screen(p, conds, RULES, mp, COVERAGE, REF)
    w = dd.why(res, RULES, "NCT1")
    assert list(w["line"]) == [3, 4, 5]
    assert list(w["rule"]) == ["age >= 18 years", "condition_present present type 2 diabetes", "lab HbA1c <= 10.5 %"]
    assert list(w["outcome"]) == ["Meets", "Meets", "Needs information"]
    q = dd.next_questions(res, summ, RULES)
    assert q.to_dict("records") == [{"information to collect": "Lab result: HbA1c", "trials it would resolve": 1}]


def test_trial_lines_explains_every_line():
    crit = pd.DataFrame({"nct_id": ["NCT1"] * 3, "line_no": [1, 3, 6], "section": ["inclusion"] * 3,
                         "clean_text": ["", "aged 18 or older", "good general health"], "raw_text": ["", "x", "y"]})
    t = dd.trial_lines(crit, COVERAGE, RULES, "NCT1")
    assert list(t["what happened"]) == ["Not a criterion (heading or blank)", "Rule: used in matching",
                                        "Declined by the model: subjective"]
    assert t.loc[1, "rules extracted"] == "age >= 18 years"


def test_living_patients_keeps_only_safe_fields():
    rows = [{"Id": "abcdef1234", "BIRTHDATE": "1996-12-02", "DEATHDATE": "", "GENDER": "M", "SSN": "999"},
            {"Id": "zzzzzz9999", "BIRTHDATE": "1950-01-01", "DEATHDATE": "2020-01-01", "GENDER": "F", "SSN": "9"}]
    p = dd.living_patients(rows, REF)
    assert p == [{"Id": "abcdef1234", "short_id": "abcdef12", "age": 29, "sex": "male"}]
    assert dd.resolve_prefix(p, "abcdef12") == "abcdef1234" and dd.resolve_prefix(p, "nope") is None


def test_live_screen_matches_committed_reports_for_real_patients():
    """When the real data is pulled: live screening must reproduce reports/match_summary.csv exactly."""
    rules_pq = ROOT / "data/rules/20261201T0531Z/rules.parquet"
    pdir = ROOT / "data/patients/csv"
    if not (rules_pq.exists() and (pdir / "patients.csv").exists()):
        pytest.skip("real rules or patients not pulled")
    rules = dd.load_rules(rules_pq)
    mapping = m.load_mapping(ROOT / "mappings/conditions_v2_expanded.csv")   # = params patients.match_mapping
    coverage = dd.read_csv_dicts(ROOT / "reports/coverage.csv")
    patients = dd.read_csv_dicts(pdir / "patients.csv")
    conditions = dd.read_csv_dicts(pdir / "conditions.csv")
    expected = pd.read_csv(ROOT / "reports/match_summary.csv", dtype=str)
    labs = m.load_labs(ROOT / "mappings/labs_v1.csv", pdir / "observations.csv", REF, 365)   # = params patients
    for p in [x for x in patients if not x.get("DEATHDATE")][:5]:
        mine = [c for c in conditions if c["PATIENT"] == p["Id"]]
        _, summ = dd.screen(p, mine, rules, mapping, coverage, REF, labs)
        got = dict(zip(summ["nct_id"], summ["rollup"]))
        want = expected[expected["patient_id"] == p["Id"]]
        assert got == dict(zip(want["nct_id"], want["rollup"]))
