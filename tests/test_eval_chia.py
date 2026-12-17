"""Tests for src/eligo/eval_chia.py (Part 10 Chia comparison) on a constructed brat fixture only.

tests/fixtures/chia/ holds made-up NCT9xxxxxxx trials and short invented lines in Chia's brat format; no text from
the Chia corpus. No API key, no AWS, no Chia download.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_chia as ec  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "chia"
BRAT = FIX / "brat" / "without_scope"


@pytest.fixture(scope="module")
def fixture_run():
    return ec.run(ec.fixture_paths())


def fields_of(ann):
    ents, rels, _, _ = ec.parse_ann(ann)
    return {ents[e]["text"]: f for e, f in ec.entity_fields(ents, rels).items()}


# ---------- offsets and lines

def test_offsets_map_to_lines_with_lf():
    doc = ec.load_doc(BRAT / "NCT90000011_inc.txt")
    lines = {e["text"]: e["line"] for e in doc["ents"].values()}
    assert lines == {"Age": 0, "18 years or older": 0, "Women": 1, "men": 1, "Type diabetes": 2, "HbA1c": 3,
                     "between 7% and 10%": 3}
    assert doc["mismatch"] == 0 and doc["disc"] == 1   # "Type diabetes" is a discontinuous span


def test_offsets_count_the_cr_of_crlf_files():
    assert b"\r\n" in (BRAT / "NCT90000011_exc.txt").read_bytes()
    doc = ec.load_doc(BRAT / "NCT90000011_exc.txt")
    assert doc["lines"][1] == "Pregnant women"          # the CR is dropped from the line text
    lines = {e["text"]: e["line"] for e in doc["ents"].values()}
    assert lines["Aspirin"] == 4 and lines["Surgery"] == 3 and doc["mismatch"] == 0


def test_split_lines_starts():
    assert ec.split_lines("ab\r\ncd\nef") == [(0, "ab"), (4, "cd"), (7, "ef")]


def test_parse_ann_counts_line_types_and_empty_file():
    ents, rels, kinds, stars = ec.parse_ann("T1\tCondition 0 4\tasth\nR1\tAND Arg1:T1 Arg2:T1\t\n*\tOR T1 T1\n"
                                            "A1\tOptional T1\n")
    assert kinds == {"T": 1, "R": 1, "*": 1, "A": 1} and stars == {"OR": 1} and rels == [("AND", "T1", "T1")]
    assert ec.parse_ann("")[2] == {}


# ---------- each field rule

def test_age_is_person_with_value():
    assert fields_of("T1\tPerson 0 3\tAge\nT2\tValue 4 10\tover 18\nR1\tHas_value Arg1:T1 Arg2:T2\t\n") == \
        {"Age": {"age"}}
    assert fields_of("T1\tPerson 0 3\tAge\n") == {}


def test_relation_direction_is_checked():
    # Value as Arg1 and Measurement as Arg2 is the wrong way round: no lab_range
    assert fields_of("T1\tMeasurement 0 5\tHbA1c\nT2\tValue 6 9\t> 7\nR1\tHas_value Arg1:T2 Arg2:T1\t\n") == {}


def test_sex_is_a_person_with_a_sex_word():
    f = fields_of("T1\tPerson 0 5\tWomen\nT2\tPerson 6 12\tadults\nT3\tPerson 13 20\tWomenfolk\n")
    assert f == {"Women": {"sex"}}


def test_condition_present_and_absent_by_negation():
    f = fields_of("T1\tCondition 0 6\tstroke\nT2\tNegation 7 9\tNo\nT3\tCondition 10 16\tasthma\n"
                  "R1\tHas_negation Arg1:T1 Arg2:T2\t\n")
    assert f == {"stroke": {"condition_absent"}, "asthma": {"condition_present"}}


def test_pregnancy_only_not_also_a_condition():
    f = fields_of("T1\tCondition 0 8\tPregnant\nT2\tObservation 9 20\tbecome pregnant\nT3\tObservation 21 27\t"
                  "smoker\n")
    assert f == {"Pregnant": {"pregnancy"}, "become pregnant": {"pregnancy"}}


def test_lab_medication_and_procedure_need_their_relation():
    f = fields_of("T1\tMeasurement 0 5\tHbA1c\nT2\tValue 6 9\t> 7\nT3\tDrug 10 17\tInsulin\nT4\tTemporal 18 30\t"
                  "within 3 mo\nT5\tProcedure 31 38\tSurgery\nT6\tTemporal 39 50\tpast 6 mo\nT7\tDrug 51 58\tAspirin\n"
                  "R1\tHas_value Arg1:T1 Arg2:T2\t\nR2\tHas_temporal Arg1:T3 Arg2:T4\t\n"
                  "R3\tHas_temporal Arg1:T5 Arg2:T6\t\n")
    assert f == {"HbA1c": {"lab_range"}, "Insulin": {"medication_within"}, "Surgery": {"procedure_within"}}


# ---------- alignment and sections

def test_exact_alignment_after_case_and_space_only():
    chia = [("inc", 0, "Age 18 years or older"), ("inc", 2, "Type 2 diabetes."), ("inc", 3, "   ")]
    ours = [(2, "inclusion", "age 18  years or OLDER"), (4, "inclusion", "Type 2 diabetes")]
    aligned, loose = ec.align_trial(chia, ours)
    assert aligned == [("inc", 0, 2, "inclusion")]
    assert loose == 1      # "Type 2 diabetes." would match only with the trailing "." ignored (diagnostic)


def test_alignment_prefers_an_unused_line_of_the_same_section():
    ours = [(3, "inclusion", "Insulin"), (7, "exclusion", "Insulin")]
    aligned, _ = ec.align_trial([("exc", 0, "insulin"), ("inc", 0, "insulin")], ours)
    assert aligned == [("exc", 0, 7, "exclusion"), ("inc", 0, 3, "inclusion")]


def test_fixture_alignment_counts_and_section_mismatch(fixture_run):
    res, md = fixture_run
    assert (len(res["chia_ids"]), len(res["in_snap"]), len(res["in_sample"]), len(res["aligned"])) == (4, 3, 2, 10)
    assert res["loose"] == 1 and res["diag"] == 12
    assert res["mismatches"] == [("NCT90000011", 9, "exc", "inclusion")]
    assert "| NCT90000011 | 9 | exc | inclusion |" in md
    assert "inc on inclusion or exc on exclusion: 9. Mismatch: 1." in md


# ---------- metrics

def test_fixture_metrics_hand_computed(fixture_run):
    res, md = fixture_run
    m = ec.metrics(res["rows"])
    assert m["sex"] == (0, 0, 2)                   # Chia sex spans, Eligo writes no sex rule
    assert m["condition_present"] == (1, 2, 1)     # Eligo's "Aspirin allergy" rule; Chia has only a Drug
    assert m["procedure_within"] == (0, 0, 1)      # Eligo's rule there is low_confidence, not counted
    assert m["pooled"] == (6, 7, 9)
    assert "| pooled | 9 | 7 | 6 | 6 of 7 = 0.857 (95% Wilson interval 0.487 to 0.974) | 6 of 9 = 0.667" in md
    assert "| sex | 2 | 0 | 0 | 0 of 0 (not defined) | 0 of 2 (count only, fewer than 10) |" in md
    assert "Constructed fixture" in md and chr(0x2014) not in md


def test_fixture_rule_lines_breakdown(fixture_run):
    """Hand-computed: 7 of 10 aligned lines are category rule (NCT90000011 line 3 decline:ambiguous and line 9
    low_confidence, NCT90000012 line 2 decline:out_of_catalog drop out)."""
    res, md = fixture_run
    rule_rows = [r for r in res["rows"] if r[4] == "rule"]
    m = ec.metrics(rule_rows)
    assert len(rule_rows) == 7
    assert m["sex"] == (0, 0, 1) and m["procedure_within"] == (0, 0, 0) and m["pooled"] == (6, 7, 7)
    head = "### On aligned lines Eligo encoded as rules (breakdown, no target)"
    assert head in md
    assert "7 of 10 aligned lines have Eligo category `rule`" in md
    assert "The all-lines table above is the main result" in md
    part = md[md.index(head):]
    assert "| sex | 1 | 0 | 0 | 0 of 0 (not defined) | 0 of 1 (count only, fewer than 10) |" in part
    assert "| procedure_within | 0 | 0 | 0 | 0 of 0 (not defined) | 0 of 0 (not defined) |" in part
    assert ("| pooled | 7 | 7 | 6 | 6 of 7 = 0.857 (95% Wilson interval 0.487 to 0.974) | "
            "6 of 7 = 0.857 (95% Wilson interval 0.487 to 0.974) |") in part
    assert md.index("| pooled | 9 | 7 | 6 |") < md.index(head)    # the all-lines table stays first
    assert "Eligo and Both equal the all-lines table" in part


def test_under_200_stops_with_no_metrics():
    res, md = ec.run(ec.fixture_paths(), min_aligned=ec.MIN_ALIGNED)
    assert "fallback" in res and "rows" not in res
    assert "## Result: stopped (fewer than 200 aligned lines)" in md and "## Metrics" not in md
    assert "1 Chia trials in the snapshot but not in the wide sample, with 2 criteria lines" in md
    assert "Fallback cost: at most 0.00 USD (estimate" in md


# ---------- missing data and the CLI

def test_missing_chia_exits_2(tmp_path, capsys):
    shutil.copytree(FIX, tmp_path / "chia", ignore=shutil.ignore_patterns("out"))
    shutil.rmtree(tmp_path / "chia" / "brat")
    assert ec.run_cli(ec.fixture_paths(tmp_path / "chia")) == 2
    err = capsys.readouterr().err
    assert err.startswith("Chia not found: ") and "chia_without_scope.zip" in err and "Traceback" not in err
    assert not (tmp_path / "chia" / "out").exists()


def test_cli_on_the_fixture_writes_the_report():
    r = subprocess.run([sys.executable, "src/eligo/eval_chia.py", "--fixture"], cwd=ROOT, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr
    md = (FIX / "out" / "eval_chia.md").read_text()
    assert "## Metrics (field presence only, no target)" in md and "Threshold used: 3 aligned lines." in md
