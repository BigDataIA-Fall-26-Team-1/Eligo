"""Tests for src/eligo/eval_golden.py (Part 10 B1 and B1-P scoring) on constructed inputs only.

The fixture in tests/fixtures/golden/ is made up (NCT9xxxxxxx ids); its numbers are not measurements.
No API key, no AWS, no DVC data.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_golden as eg  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "golden"


def rule(field, op, value=None, unit="", item="", window=None):
    return {"field": field, "op": op, "value": value, "unit": unit, "item": item, "window": window}


def row(sid="G001", rules="", dec="", note=""):
    return {"sheet_id": sid, "nct_id": "NCT90000001", "line_no": "3", "rules": rules, "decline_reason": dec,
            "note": note}


# ---------- parsing

def test_parse_six_parts_and_several_rules():
    rules, errs = eg.parse_rules("age | gte | 18 | years | | ; age | lte | 65 | years | |")
    assert errs == []
    assert rules == [rule("age", "gte", 18.0, "years"), rule("age", "lte", 65.0, "years")]


def test_parse_pads_missing_trailing_parts():
    # the appendix's own example has 5 parts
    rules, errs = eg.parse_rules("pregnancy | present | | | |")
    assert errs == [] and rules == [rule("pregnancy", "present")]
    assert eg.parse_rules("condition_present | present | stroke")[0] == [rule("condition_present", "present", "stroke")]


def test_parse_reads_escaped_pipes_and_window():
    rules, errs = eg.parse_rules(r"medication_within \| present \| insulin \| days \| \| 90")
    assert errs == [] and rules == [rule("medication_within", "present", "insulin", "days", window=90.0)]


def test_parse_lab_rule():
    rules, errs = eg.parse_rules("lab_range | gte | 7.5 | % | HbA1c |")
    assert errs == [] and rules == [rule("lab_range", "gte", 7.5, "%", "HbA1c")]


# ---------- validation errors, one per message

@pytest.mark.parametrize("text,message", [
    ("weight | gte | 50 | kg | |", "unknown field 'weight'"),
    ("age | present | 18 | years | |", "op 'present' is not allowed for age"),
    ("age | gte | eighteen | years | |", "age needs a numeric value"),
    ("age | gte | -1 | years | |", "age value must not be negative"),
    ("age | gte | 18 | | |", "unit '' is not allowed for age"),
    ("age | gte | 18 | decades | |", "unit 'decades' is not allowed for age"),
    ("condition_present | present | | | |", "condition_present needs a text value"),
    ("sex | eq | women | | |", "sex value must be male or female"),
    ("pregnancy | present | yes | | |", "pregnancy takes no value"),
    ("condition_present | present | asthma | years | |", "condition_present takes no unit"),
    ("lab_range | gte | 7 | | HbA1c |", "lab_range needs a unit"),
    ("lab_range | gte | 7 | % | |", "lab_range needs an item"),
    ("condition_present | present | asthma | | lung |", "condition_present takes no item"),
    ("medication_within | present | insulin | days | |", "medication_within needs a positive number as window"),
    ("medication_within | present | insulin | days | | 0", "medication_within needs a positive number as window"),
    ("condition_present | present | asthma | | | 30", "condition_present takes no window"),
    ("age | gte | 18 | years | | | extra", "7 parts, at most 6"),
    ("age | gte | 18 | years ; ; age | lte | 65 | years", "empty rule between semicolons"),
])
def test_each_rule_error_is_reported(text, message):
    rules, errs = eg.parse_rules(text)
    assert any(message in e for e in errs), errs


@pytest.mark.parametrize("r,message", [
    (row(rules="age | gte | 18 | years", dec="ambiguous"), "both rules and decline_reason are filled"),
    (row(), "neither rules nor decline_reason is filled"),
    (row(dec="unclear"), "decline_reason 'unclear' is not one of"),
    (row(note="NO_AGREEMENT"), "NO_AGREEMENT is only allowed in golden_labels.csv"),
])
def test_each_line_error_is_reported(r, message):
    lab = eg.validate_line(r)
    assert lab.kind == "invalid" and any(message in e for e in lab.errors), lab.errors


def test_no_agreement_in_the_reconciled_file():
    assert eg.validate_line(row(note="NO_AGREEMENT"), reconciled=True).kind == "no_agreement"
    lab = eg.validate_line(row(rules="age | gte | 18 | years", note="NO_AGREEMENT"), reconciled=True)
    assert lab.kind == "invalid" and "must leave rules and decline_reason empty" in lab.errors[0]


def test_file_level_errors():
    sheet = {"G001": {"nct_id": "NCT90000001", "line_no": "3"}, "G002": {"nct_id": "NCT90000001", "line_no": "5"}}
    rows = [row("G001", dec="subjective"), row("G001", dec="subjective"), row("G009", dec="subjective"),
            {**row("G002", dec="subjective"), "line_no": "6"}]
    _, errors = eg.check_label_file(rows, sheet, {"G001", "G002"}, "f.csv")
    msgs = [(s, m) for _, s, m in errors]
    assert ("G001", "duplicate sheet_id") in msgs
    assert ("G009", "sheet_id is not in golden_sheet.csv") in msgs
    assert any(s == "G002" and "differ from the sheet" in m for s, m in msgs)
    _, errors = eg.check_label_file([row("G001", dec="subjective")], sheet, {"G001", "G002"}, "f.csv")
    assert ("f.csv", "G002", "missing row") in errors
    _, errors = eg.check_label_file([row("G002", dec="subjective")], sheet, {"G001"}, "f.csv")
    assert any("not expected" in m for *_, m in errors)


# ---------- equivalence

def cmp(a, g, decisions=None, sid="G001"):
    return eg.compare(a, g, sid, decisions or {})


def test_numbers_equal_as_numbers():
    assert cmp(rule("lab_range", "gt", 7.0, "%", "HbA1c"), rule("lab_range", "gt", 7, "%", "HbA1c")) == "match"


@pytest.mark.parametrize("ai,gold", [((12, "months"), (1, "years")), ((6, "months"), (0.5, "years")),
                                     ((780, "months"), (65, "years"))])
def test_age_in_years_with_tolerance(ai, gold):
    assert cmp(rule("age", "gte", ai[0], ai[1]), rule("age", "gte", gold[0], gold[1])) == "match"


def test_age_values_that_differ_do_not_match():
    assert cmp(rule("age", "gte", 18, "years"), rule("age", "gte", 18, "months")) == "no"


@pytest.mark.parametrize("ai,gold,same", [((4, "weeks"), (28, "days"), True), ((1, "months"), (30, "days"), True),
                                          ((1, "years"), (365, "days"), True), ((3, "months"), (13, "weeks"), False)])
def test_window_in_days(ai, gold, same):
    a = rule("medication_within", "present", "insulin", ai[1], window=ai[0])
    g = rule("medication_within", "present", "insulin", gold[1], window=gold[0])
    assert (cmp(a, g) == "match") == same


def test_lab_unit_ignores_case_and_space_but_never_converts():
    g = rule("lab_range", "gte", 7, "mg/dL", "glucose")
    assert cmp(rule("lab_range", "gte", 7, "MG / dl", "glucose"), g) == "match"
    assert cmp(rule("lab_range", "gte", 53, "mmol/mol", "HbA1c"), rule("lab_range", "gte", 53, "%", "HbA1c")) == "no"


def test_op_must_be_identical():
    assert cmp(rule("age", "gt", 18, "years"), rule("age", "gte", 18, "years")) == "no"


def test_text_terms_normalise_case_spacing_and_plural():
    g = rule("condition_present", "present", "heart failure")
    assert cmp(rule("condition_present", "present", "Heart  Failures"), g) == "match"
    assert cmp(rule("condition_present", "present", "allergies"), rule("condition_present", "present", "allergy")) == "match"
    assert eg.norm_term("glass") == "glass"


def test_equivalence_file_decides_yes_and_no():
    a, g = rule("condition_present", "present", "T2DM"), rule("condition_present", "present", "type 2 diabetes")
    assert cmp(a, g, {("G001", "t2dm", "type 2 diabete"): "yes"}) == "match"
    assert cmp(a, g, {("G001", "t2dm", "type 2 diabete"): "no"}) == "no"
    assert cmp(a, g, {("G002", "t2dm", "type 2 diabete"): "yes"}) == ("unresolved", "T2DM", "type 2 diabetes")


def test_unresolved_pair_goes_to_needs_decision_and_does_not_match():
    ai_ok, gold_ok, pending = eg.score_line("G004", [rule("condition_present", "present", "chronic obstructive pulmonary disease")],
                                            [rule("condition_present", "present", "COPD")], {})
    assert ai_ok == [False] and gold_ok == [False]
    assert pending == [("G004", "chronic obstructive pulmonary disease", "COPD")]


def test_no_needs_decision_when_the_rule_is_already_paired():
    ai = [rule("condition_present", "present", "stroke")]
    gold = [rule("condition_present", "present", "stroke"), rule("condition_present", "present", "CVA")]
    assert eg.score_line("G001", ai, gold, {})[2] == []


# ---------- pairing

def test_pairing_is_one_to_one():
    ai = [rule("condition_present", "present", "stroke")] * 2
    ai_ok, gold_ok, _ = eg.score_line("G001", ai, [rule("condition_present", "present", "stroke")], {})
    assert ai_ok == [True, False] and gold_ok == [True]


def test_pairing_is_maximal_where_greedy_would_fail():
    # AI 0 fits gold 0 and 1, AI 1 fits only gold 0: greedy would pair AI 0 with gold 0 and leave AI 1 alone
    ok = {(0, 0), (0, 1), (1, 0)}
    assert eg.pair(2, 2, lambda i, j: (i, j) in ok) == {0: 1, 1: 0}


# ---------- declines, gold standard and the whole fixture

@pytest.fixture(scope="module")
def fixture_run():
    md, pending = eg.run(eg.fixture_paths())
    return md, pending


def test_gold_decline_with_ai_rules_counts_against_precision():
    sheet = {"G007": {"nct_id": "N", "line_no": "8", "sample": "wide"}}
    gold = {"G007": eg.Label("G007", "decline", decline_reason="subjective")}
    ai = {("N", 8): [{**rule("condition_present", "present", "x"), "line_category": "rule", "rule_index": 0}]}
    out = eg.score_b1(sheet, gold, ai, ("rule",), {})
    assert out["ai"] == [("G007", "wide", "condition_present", False)] and out["gold"] == []


def test_ai_decline_on_gold_rules_line_counts_against_recall():
    sheet = {"G008": {"nct_id": "N", "line_no": "10", "sample": "wide"}}
    gold = {"G008": eg.Label("G008", "rules", rules=[rule("condition_present", "present", "ckd")])}
    out = eg.score_b1(sheet, gold, {}, ("rule",), {})
    assert out["ai"] == [] and out["gold"] == [("G008", "wide", "condition_present", False)]


def test_overlap_lines_use_the_reconciled_label(fixture_run):
    md, _ = fixture_run
    # G001: Preksha wrote gt/lt, the reconciled label gte/lte matches the AI rules (780 months = 65 years)
    assert "Scored: 7 (4 from Preksha outside the overlap, 3 reconciled overlap lines)" in md
    assert "Left out: 1 with no agreement (NO_AGREEMENT), 0 invalid, 0 missing" in md
    assert "| diabetes30 | 5 of 6 = 0.833" in md


def test_fixture_report_numbers(fixture_run):
    md, pending = fixture_run
    assert "**Recall:** 7 of 9 = 0.778 (95% Wilson interval 0.453 to 0.937). **target met**" in md
    assert "Precision with low_confidence rules added: 7 of 10" in md
    assert "Lenient precision (field and op only): 8 of 9" in md
    assert "Line decision, rules or decline: 5 of 7" in md
    assert "AI rules on gold-decline lines (they count against precision): 1 on 1 line(s)" in md
    assert "decline:out_of_catalog 1" in md
    assert "PARTIAL 1; NO_AGREEMENT lines 1" in md
    assert {(p["sheet_id"], p["ai_term"], p["gold_term"]) for p in pending} == {
        ("G004", "chronic obstructive pulmonary disease", "COPD"), ("G004", "cardiac failure", "COPD")}
    assert "## B2: inter-labeller agreement (placeholder; segment 2 fills this)" in md
    assert "Constructed fixture" in md
    assert chr(0x2014) not in md   # no em dashes in the report


# ---------- Wilson interval

def test_wilson_interval():
    lo, hi = eg.wilson(0, 10)
    assert lo == 0 and hi == pytest.approx(0.2775, abs=1e-4)
    lo, hi = eg.wilson(10, 10)
    assert lo == pytest.approx(0.7225, abs=1e-4) and hi == pytest.approx(1)
    lo, hi = eg.wilson(71, 78)
    assert lo == pytest.approx(0.8264, abs=1e-3) and hi == pytest.approx(0.9557, abs=1e-3)
    assert eg.wilson(0, 0) is None and eg.fmt(0, 0) == "0 of 0 (not defined)"
    assert eg.fmt(3, 5, small_ok=True) == "3 of 5 (count only, fewer than 10)"


# ---------- missing label file

def test_missing_label_file_message(tmp_path, capsys):
    for f in FIX.glob("*.csv"):
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / "golden_labels_pranav.csv").unlink()
    assert eg.run_cli(eg.fixture_paths(tmp_path)) == 2
    err = capsys.readouterr().err
    assert err.strip() == "labels not committed yet: " + str(tmp_path / "golden_labels_pranav.csv")
    assert "Traceback" not in err
    assert not (tmp_path / "out").exists()


# ---------- B1-P

def prow(sid, correct, field="age", section="inclusion", note=""):
    return {"sheet_id": sid, "correct": correct, "field": field, "section": section, "note": note, "value": "",
            "item": ""}


def test_b1p_target_met_and_missed():
    met = eg.b1p_summary(eg.score_b1p([prow(f"P{i}", "yes") for i in range(71)] +
                                      [prow(f"Q{i}", "no") for i in range(7)], {}))
    assert (met["k"], met["n"], met["verdict"]) == (71, 78, "target met")
    missed = eg.b1p_summary(eg.score_b1p([prow(f"P{i}", "yes") for i in range(70)] +
                                         [prow(f"Q{i}", "No") for i in range(8)], {}))
    assert (missed["k"], missed["n"], missed["verdict"]) == (70, 78, "target missed")


def test_b1p_unjudged_rows_are_reported_not_dropped():
    s = eg.score_b1p([prow("P1", "yes"), prow("P2", ""), prow("P3", "maybe")], {})
    assert [r["status"] for r in s] == ["yes", "unjudged", "invalid"]
    summ = eg.b1p_summary(s)
    assert (summ["k"], summ["n"], summ["unjudged"]) == (1, 1, 2)
    assert "provisional, 2 of 3 rows not judged; can still change" in summ["verdict"]


def test_b1p_equivalence_question_stays_open_until_decided():
    q = prow("P11", "yes", note="Is A1C the same item as HbA1c?")
    assert eg.score_b1p([q], {})[0]["status"] == "open_question"
    assert eg.score_b1p([q], {"P11": ["yes"]})[0]["status"] == "yes"
    assert eg.score_b1p([q], {"P11": ["no"]})[0]["status"] == "no"
    # a judged "no" stays no whatever the term decision
    assert eg.score_b1p([{**q, "correct": "no"}], {"P11": ["yes"]})[0]["status"] == "no"
    # a note without a question mark is not an equivalence question
    assert eg.score_b1p([prow("P12", "yes", note="span is short")], {})[0]["status"] == "yes"


def test_b1p_open_question_is_in_needs_decision(tmp_path):
    for f in FIX.glob("*.csv"):
        shutil.copy(f, tmp_path / f.name)
    eq = tmp_path / "golden_equivalence.csv"
    eq.write_text("\n".join(eq.read_text().splitlines()[:2]) + "\n")   # drop the P011 decision
    md, pending = eg.run(eg.fixture_paths(tmp_path))
    assert ("P011", "A1C") in {(p["sheet_id"], p["ai_term"]) for p in pending}
    assert "| P011 | A1C | B1-P judge note: Is A1C the same item as HbA1c? |" in md
    assert "provisional, 1 of 11 rows not judged" in md


def test_cli_on_the_fixture_writes_the_report():
    r = subprocess.run([sys.executable, "src/eligo/eval_golden.py", "--fixture"], cwd=ROOT, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr
    md = (FIX / "out" / "eval_golden.md").read_text()
    assert "## B1-P: precision sample" in md and "10 of 11 = 0.909" in md and "**target met**" in md
