"""Tests for the sex disagreement causes and the hand-check sheet (src/eligo/sex_disagreement.py).

Constructed input only (not real trials). No data pull; the only files written are in pytest's tmp_path.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.sex_disagreement import (allocate, cell, classify, classify_all, cohort_kinds,  # noqa: E402
                                    first_keyword, group, judged_rows, keyword_table, render_check,
                                    write_check)


def rule(section, value, text, line_no=3):
    return {"section": section, "value_text": value, "clean_text": text, "line_no": line_no}


def test_classify_order_and_polarity():
    # inclusion female + exclusion female imply FEMALE and MALE: cohort, whatever the registry says
    assert classify("ALL", [rule("inclusion", "female", "Women aged 18-50"),
                            rule("exclusion", "female", "Women older than 50", 9)]) == "cohort"
    assert classify("ALL", [rule("exclusion", "female", "Females who are pregnant")]) == "all_sub"
    assert classify("ALL", [rule("exclusion", "female", "Females")]) == "all_whole"
    assert classify("ALL", [rule("inclusion", "female", "If female, not breast-feeding")]) == "all_sub"
    # registry FEMALE, exclusion "female" reads as MALE
    assert classify("FEMALE", [rule("exclusion", "female", "Women with untreated hyperparathyroidism.")]) == "other"


def test_allocate_floor_proportion_and_total():
    assert allocate({"cohort": 34, "all_whole": 32, "all_sub": 246, "other": 15}) == \
        {"cohort": 3, "all_whole": 3, "all_sub": 11, "other": 3}
    alloc = allocate({"a": 1, "b": 1, "c": 98})
    assert sum(alloc.values()) == 20 and min(alloc.values()) >= 2


def test_cohort_kinds():
    both = {"rules": [rule("inclusion", "male", "For men: 13.8"), rule("inclusion", "female", "For women: 12.1")]}
    one = {"rules": [rule("inclusion", "female", "Women 18-50"), rule("exclusion", "female", "Women over 50")]}
    assert cohort_kinds([both, one, one]) == (1, 2)


def test_render_check_rows_order_and_empty_judgment():
    dis = [{"nct_id": f"NCT0000000{i}", "registry_value": "ALL", "llm_bound": "MALE"} for i in range(1, 4)]
    rules = {d["nct_id"]: [rule("exclusion", "female", "Females | pregnant")] for d in dis}
    by = group(classify_all(dis, rules))
    assert [r["key"] for r in by["all_sub"]] == sorted(r["key"] for r in by["all_sub"])
    rows = [line for line in render_check(by).splitlines() if line.startswith("| ") and "NCT" in line]
    assert len(rows) == 3
    assert all(line.endswith("| | |") for line in rows)    # the person fills these
    assert "Females \\| pregnant" in rows[0]                # a pipe in line text is escaped
    assert cell("a|b\nc") == "a\\|b c"


def test_keyword_list_is_the_one_matching_uses():
    from eligo import match, sex_disagreement
    assert sex_disagreement.SUBGROUP_RE is match.SUBGROUP_RE
    assert sex_disagreement.SUBGROUP_TEXT is match.SUBGROUP_TEXT


def test_first_keyword_family():
    assert first_keyword("Females who are breast-feeding or pregnant") == "breastfeed"
    assert first_keyword("Women of child bearing potential") == "childbearing"
    assert first_keyword("women of child-bearing potential") == "childbearing"
    assert first_keyword("Postmenopausal women") == "menopaus"
    assert first_keyword("Female participants only") is None


def test_keyword_table_counts_registry_agreement_after_polarity():
    rows = [{"keyword": "menopaus", "section": "inclusion", "value_text": "female", "registry": "FEMALE"},
            {"keyword": "menopaus", "section": "inclusion", "value_text": "female", "registry": "ALL"},
            # exclusion "female" reads as MALE, so a FEMALE registry does not agree
            {"keyword": "pregnan", "section": "exclusion", "value_text": "female", "registry": "FEMALE"}]
    assert keyword_table(rows) == {("menopaus", "inclusion"): [2, 1], ("pregnan", "exclusion"): [1, 0]}


def _sheet():
    """A constructed check sheet with 3 empty rows; the LLM column holds an escaped bar, as real sheets do."""
    dis = [{"nct_id": f"NCT0000000{i}", "registry_value": "ALL", "llm_bound": "MALE"} for i in range(1, 4)]
    rules = {d["nct_id"]: [rule("exclusion", "female", "Females | pregnant")] for d in dis}
    return render_check(group(classify_all(dis, rules)))


def test_empty_or_missing_sheet_is_written(tmp_path):
    new = _sheet()
    assert judged_rows(new) == 0
    path = tmp_path / "sex_disagreement_check.md"
    assert write_check(path, new) is None and path.read_text(encoding="utf-8") == new        # missing: written
    path.write_text("old empty sheet\n| 1 | x | NCT00000001 | ALL | FEMALE \\| MALE | s | t | | |\n", encoding="utf-8")
    assert write_check(path, new) is None and path.read_text(encoding="utf-8") == new        # empty: overwritten


def test_filled_sheet_is_kept_byte_for_byte(tmp_path):
    lines = _sheet().splitlines(keepends=True)
    rows = [i for i, line in enumerate(lines) if line.startswith("| ") and "NCT" in line]
    lines[rows[0]] = lines[rows[0]].rstrip("\n")[:-len("| | |")] + "| registry | |\n"     # who is right filled
    lines[rows[2]] = lines[rows[2]].rstrip("\n")[:-len("| | |")] + "| | a note |\n"       # note filled
    filled = "".join(lines)
    assert judged_rows(filled) == 2
    path = tmp_path / "sex_disagreement_check.md"
    path.write_bytes(filled.encode("utf-8"))
    msg = write_check(path, _sheet())
    assert msg == ("kept sex_disagreement_check.md: 2 row(s) already judged (who is right / note filled); "
                   "delete it to regenerate")
    assert path.read_bytes() == filled.encode("utf-8")


def test_committed_sheet_counts_as_judged():
    """reports/sex_disagreement_check.md holds Pradyumna's 20 judgments (#146), so a rerun keeps it."""
    assert judged_rows((ROOT / "reports" / "sex_disagreement_check.md").read_text(encoding="utf-8")) == 20
