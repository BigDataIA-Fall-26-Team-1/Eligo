"""Validation test for mappings/conditions_v2.csv (Part 3 step 7). Runs on committed files only.

Every row, whoever added it, must follow the Part 3 rules:
    the 14 conditions_v1.csv rows are kept unchanged, with expand = self;
    columns, expand and match_on values are fixed; every row records who checked it, when, and against what;
    expand = self rows use a code Synthea can generate (mappings/synthea_condition_codes.csv);
    type 2 diabetes terms map to 44054006 only, with expand = self, and 44054006 never has expand = children;
    prediabetes 714628002 is never mapped;
    history of myocardial infarction 399211009 is never mapped;
    no duplicate (rule_term, snomed_code).
The check that every expand = children row reaches at least one Synthea code needs the ancestors table,
which is local; it runs on the committed expanded mapping in step 8.
"""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "mappings" / "conditions_v1.csv"
V2 = ROOT / "mappings" / "conditions_v2.csv"
SYNTHEA = ROOT / "mappings" / "synthea_condition_codes.csv"

V1_COLUMNS = ["rule_term", "snomed_code", "description", "match_on", "source", "checked_by", "note"]
COLUMNS = V1_COLUMNS + ["expand", "checked_on", "compared_against"]
T2D, PREDIABETES = "44054006", "714628002"
HISTORY_MI = "399211009"
T2D_TERMS = {"type 2 diabetes", "type 2 diabetes mellitus", "t2d", "pregestational type 2 diabetes"}


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _header(path):
    with open(path, newline="", encoding="utf-8") as f:
        return next(csv.reader(f))


V2_ROWS = _read(V2)


def test_columns():
    assert _header(V2) == COLUMNS


def test_lf_line_endings():
    assert b"\r\n" not in V2.read_bytes()


def test_v1_rows_are_kept_unchanged_with_expand_self():
    v2 = [{k: r[k] for k in V1_COLUMNS} for r in V2_ROWS]
    for row in _read(V1):
        assert row in v2, f"v1 row changed or missing: {row['rule_term']} {row['snomed_code']}"
        match = [r for r in V2_ROWS if r["rule_term"] == row["rule_term"] and r["snomed_code"] == row["snomed_code"]]
        assert match[0]["expand"] == "self"


def test_allowed_values_and_checks_recorded():
    for r in V2_ROWS:
        assert r["expand"] in {"self", "children"}, r
        assert r["match_on"] in {"active", "ever"}, r
        assert r["rule_term"] == r["rule_term"].strip().lower() and r["rule_term"], r
        assert r["checked_by"].strip() and r["compared_against"].strip(), r
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["checked_on"]), r


def test_self_rows_use_codes_synthea_can_generate():
    synthea = {r["snomed_code"] for r in _read(SYNTHEA)}
    for r in V2_ROWS:
        if r["expand"] == "self":
            assert r["snomed_code"] in synthea, r


def test_type_2_diabetes_guard():
    for r in V2_ROWS:
        if r["rule_term"] in T2D_TERMS:
            assert (r["snomed_code"], r["expand"]) == (T2D, "self"), r
        if r["snomed_code"] == T2D:
            assert r["expand"] == "self", r
    assert all(r["snomed_code"] != PREDIABETES for r in V2_ROWS)


def test_history_of_mi_is_never_mapped():
    assert all(r["snomed_code"] != HISTORY_MI for r in V2_ROWS)


def test_no_duplicate_rows():
    keys = [(r["rule_term"], r["snomed_code"]) for r in V2_ROWS]
    assert len(keys) == len(set(keys))
