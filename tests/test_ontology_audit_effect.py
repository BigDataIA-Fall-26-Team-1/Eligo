"""Tests for the step 10 part of src/eligo/ontology_audit.py: the "Effect on matching" section.

Uses small constructed diff summaries and rows (the shape ontology_match_diff.py writes), so no DVC data and
no licensed files are needed.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology_audit as oa  # noqa: E402


def _summary(t2d_changes=0):
    return {
        "before_mapping": "mappings/conditions_v1.csv", "after_mapping": "mappings/conditions_v2_expanded.csv",
        "terms_mapped": {"before": 11, "after": 15}, "terms_touched_by_mapping": ["diabetes", "heart failure"],
        "rollups": {"before": {"excluded": 1, "possible_needs_info": 2}, "after": {"excluded": 2, "possible_needs_info": 1}},
        "outcomes": {"before": {"pass": 3, "unknown": 2}, "after": {"fail": 1, "pass": 4}},
        "rule_outcomes_compared": 5, "rule_outcomes_changed": 2, "reasons_changed_same_outcome": 1,
        "changes_by_term": {"diabetes": {"unknown -> fail": 1, "unknown -> pass": 1}, "heart failure": {"reason only": 1}},
        "patient_trial_pairs": 3, "rollups_changed": 1, "rollup_transitions": {"possible_needs_info -> excluded": 1},
        "patients_with_a_changed_rollup": 1, "trials_with_a_changed_rollup": ["NCT07911007"],
        "checks": {"same_rule_outcomes_and_pairs": "passed", "only_condition_rules_change": "passed",
                   "only_touched_terms_change": "passed", "type_2_diabetes_terms_changes": t2d_changes,
                   "no_outcome_becomes_unknown": "passed"},
    }


def _row(nct, line, term, before, after):
    return {"patient_id": "P1", "nct_id": nct, "line_no": str(line), "rule_index": "0", "field": "condition_present",
            "rule_term": term, "outcome_before": before, "outcome_after": after, "reason_before": "x", "reason_after": "y"}


ROWS = [_row("NCT07911007", 17, "diabetes", "unknown", "fail"), _row("NCT06180837", 11, "diabetes", "unknown", "pass"),
        _row("NCT05000996", 10, "heart failure", "pass", "pass")]


def test_inline_cohort_trials_are_listed_with_their_changes():
    e = oa.effect_on_matching(_summary(), ROWS)
    assert list(e["inline_cohort_trials_with_changes"]) == ["NCT07911007"]
    assert e["inline_cohort_trials_with_changes"]["NCT07911007"]["changes"] == [
        {"rule_term": "diabetes", "line_no": 17, "change": "unknown -> fail", "rule_outcomes": 1}]
    assert e["changed_rows_in_file"] == 3


def test_reason_only_rows_in_an_inline_cohort_trial_are_not_listed():
    e = oa.effect_on_matching(_summary(), [_row("NCT05651919", 23, "heart failure", "pass", "pass")])
    assert e["inline_cohort_trials_with_changes"] == {}


def test_t2d_changes_stop():
    with pytest.raises(ValueError, match="type 2 diabetes"):
        oa.effect_on_matching(_summary(t2d_changes=1), ROWS)


def test_section_text_shows_before_after_and_the_guard():
    e = oa.effect_on_matching(_summary(), ROWS)
    text = "\n".join(oa._effect_lines(e))
    assert "| Condition terms with a mapping | 11 | 15 | +4 |" in text
    assert "| rollup excluded | 1 | 2 | +1 |" in text and "| rule outcome unknown | 2 | 0 | -2 |" in text
    assert "| diabetes | unknown -> fail | 1 |" in text and "| NCT07911007 |" in text
    assert "type 2 diabetes terms changes: 0" in text


def test_section_without_a_diff_says_not_measured():
    assert "Not measured yet" in "\n".join(oa._effect_lines(None))


def test_section_shows_unknowns_from_unmapped_terms_when_measured():
    s = {**_summary(), "unknown_term_not_mapped": {"before": 2, "after": 0}}
    e = oa.effect_on_matching(s, ROWS)
    assert e["unknown_term_not_mapped"] == {"before": 2, "after": 0}
    text = "\n".join(oa._effect_lines(e))
    assert "| rule outcome unknown because the condition term is not mapped | 2 | 0 | -2 |" in text


def test_section_shows_mapping_file_terms_when_measured():
    s = {**_summary(), "mapping_terms": {"before": 11, "after": 107}, "mapping_terms_touched": 97}
    text = "\n".join(oa._effect_lines(oa.effect_on_matching(s, ROWS)))
    assert "| Condition terms with a mapping | 11 | 15 | +4 |" in text
    assert "| Terms in the mapping file (any sample) | 11 | 107 | +96 |" in text
