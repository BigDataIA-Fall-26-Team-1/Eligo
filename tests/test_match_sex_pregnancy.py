"""Tests for #145 in src/eligo/match.py: sex rules from subgroup lines become unknown, and a pregnancy rule
passes a male patient in its two pass directions and is never failed for him. Constructed rules and patients only
(not real trials), plus the loader on small constructed Parquet files.
"""

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.match import (PREGNANCY_MAN_FAIL_REASON, PREGNANCY_UNKNOWN_REASON, SUBGROUP_REASON, SUBGROUP_RE,  # noqa: E402
                         evaluate, load_rules, match)

REF = date(2026, 12, 1)
MAN = {"Id": "m", "BIRTHDATE": "1970-01-01", "DEATHDATE": "", "GENDER": "M"}
WOMAN = {"Id": "f", "BIRTHDATE": "1970-01-01", "DEATHDATE": "", "GENDER": "F"}
NO_SEX = {"Id": "x", "BIRTHDATE": "1970-01-01", "DEATHDATE": "", "GENDER": ""}


def rule(field, section, op, value_text=None, line_text=None, source_span="span"):
    r = {"nct_id": "NCT00000001", "line_no": 3, "rule_index": 0, "field": field, "section": section, "op": op,
         "value_text": value_text, "value_number": None, "unit": None, "source_span": source_span,
         "line_category": "rule"}
    if line_text is not None:
        r["line_text"] = line_text
    return r


def outcome(r, patient):
    return evaluate(r, patient, {}, {}, REF)


# ---------- Fix 1: sex rules from subgroup lines

@pytest.mark.parametrize("section", ["inclusion", "exclusion"])
@pytest.mark.parametrize("patient", [MAN, WOMAN])
@pytest.mark.parametrize("text", ["Females who are pregnant or breastfeeding",
                                  "Women of childbearing potential must use contraception",
                                  "Postmenopausal women", "Lactating women", "Nursing mothers"])
def test_subgroup_line_makes_sex_unknown(section, patient, text):
    assert outcome(rule("sex", section, "eq", "female", text), patient) == ("unknown", SUBGROUP_REASON)


def test_keyword_only_in_the_line_not_in_the_span_still_counts():
    r = rule("sex", "exclusion", "eq", "female", "Females who are pregnant", source_span="Females")
    assert not SUBGROUP_RE.search(r["source_span"])
    assert outcome(r, WOMAN)[0] == "unknown"


@pytest.mark.parametrize("section,patient,expected", [
    ("inclusion", WOMAN, "pass"), ("inclusion", MAN, "fail"),
    ("exclusion", WOMAN, "fail"), ("exclusion", MAN, "pass")])
def test_whole_sex_line_is_still_decided(section, patient, expected):
    assert outcome(rule("sex", section, "eq", "female", "Female participants only"), patient)[0] == expected


def test_rule_without_line_text_keeps_the_old_result():
    assert outcome(rule("sex", "exclusion", "eq", "female"), WOMAN)[0] == "fail"


# ---------- Fix 2: pregnancy passed for a man, never failed

@pytest.mark.parametrize("section,op", [("inclusion", "absent"), ("exclusion", "present")])
def test_pregnancy_passes_a_man(section, op):
    assert outcome(rule("pregnancy", section, op), MAN) == ("pass", "GENDER M, not pregnant")


@pytest.mark.parametrize("section,op", [("inclusion", "present"), ("exclusion", "absent")])
def test_pregnancy_never_fails_a_man(section, op):
    # 58 of 133 such rules on the wide sample were encoded wrong, so these stay unknown for review
    assert outcome(rule("pregnancy", section, op), MAN) == ("unknown", PREGNANCY_MAN_FAIL_REASON)


@pytest.mark.parametrize("patient", [WOMAN, NO_SEX])
@pytest.mark.parametrize("section", ["inclusion", "exclusion"])
@pytest.mark.parametrize("op", ["present", "absent"])
def test_pregnancy_stays_unknown_for_a_woman_or_missing_sex(patient, section, op):
    assert outcome(rule("pregnancy", section, op), patient) == ("unknown", PREGNANCY_UNKNOWN_REASON)


def test_rollup_of_a_man_with_only_a_pregnancy_exclusion_is_possible_match():
    _, summary = match([MAN], [], [rule("pregnancy", "exclusion", "present")], {}, [], REF)
    assert summary[0]["rollup"] == "possible_match"


# ---------- the loader

def _parquets(tmp_path, rule_lines, criteria_lines):
    import duckdb
    rp, cp = tmp_path / "rules.parquet", tmp_path / "criteria_lines.parquet"
    con = duckdb.connect()
    con.execute("CREATE TABLE r AS SELECT * FROM (VALUES " + ", ".join(
        f"('NCT00000001', {n}, 0, 'sex', 'rule')" for n in rule_lines)
        + ") t(nct_id, line_no, rule_index, field, line_category)")
    con.execute("CREATE TABLE c AS SELECT * FROM (VALUES " + ", ".join(
        f"('NCT00000001', {n}, 'line {n} text')" for n in criteria_lines) + ") t(nct_id, line_no, clean_text)")
    con.execute(f"COPY r TO '{rp.as_posix()}' (FORMAT parquet)")
    con.execute(f"COPY c TO '{cp.as_posix()}' (FORMAT parquet)")
    return rp, cp


def test_load_rules_attaches_line_text(tmp_path):
    rules = load_rules(*_parquets(tmp_path, [3, 5], [3, 4, 5]))
    assert sorted((r["line_no"], r["line_text"]) for r in rules) == [(3, "line 3 text"), (5, "line 5 text")]
    assert all("has_line" not in r for r in rules)


def test_load_rules_fails_loudly_when_a_rule_has_no_criteria_line(tmp_path):
    with pytest.raises(ValueError, match="1 rule.*no criteria line"):
        load_rules(*_parquets(tmp_path, [3, 9], [3, 4]))
