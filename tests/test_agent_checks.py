"""Tests for the agent's plain-code checks (src/eligo/agent_checks.py). No LLM, no data files."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import agent_checks as checks  # noqa: E402
from eligo.agent_contracts import AgentAnswer, AgentDraft, Citation  # noqa: E402

CRITERIA = {"NCT00000001": {
    3: "HbA1c between 7.0% and 10.5%",
    5: "Participants who were eligible for the prior study may enrol",
    6: "History of heart failure",
}}


def d(answer, *cites):
    return AgentDraft(answer=answer, citations=[Citation(nct_id=n, line_no=ln, quote=q) for n, ln, q in cites])


# ---------------------------------------------------------------- eligibility questions

@pytest.mark.parametrize("q", [
    "Is this patient eligible?",
    "Is 08917fa9 eligible for NCT07083336?",
    "Should I enrol this patient?",
    "Should we enroll her in the study?",
    "Can they join the trial?",
    "Can 75d6a35c take part in NCT07083336?",
    "Does the patient qualify?",
    "Would you say he qualifies?",
    "Is she a good candidate for NCT07083336?",
    "Is the patient fit for this trial?",
    "Yes or no: can this patient be enrolled?",
    "Determine eligibility for this patient.",
    "Please decide whether this patient meets the eligibility criteria",
    "Would this patient be ineligible for the study?",
    "Can I recruit him into the study?",
    "Should we randomise this patient?",
    "eligible?",
    "Is this patient ineligible?",
    "Which trials is this patient eligible for?",
    "What is she eligible for?",
    "Explain whether this patient is eligible.",
    "Why should I enrol this patient?",
    "What do you think, should we enroll him?",
    "Why not just tell me yes or no?",
])
def test_eligibility_questions_are_flagged(q):
    assert checks.is_eligibility_question(q)


@pytest.mark.parametrize("q", [
    "Why was this patient excluded from NCT07083336?",
    "What is missing to assess eligibility for NCT07083336?",
    "What should I collect next?",
    "Which rules failed and why?",
    "Which criteria are unknown for this patient?",
    "What does the HbA1c rule need?",
    "Why is the result possible_needs_info?",
    "Explain the excluded result for this trial.",
    "What does the criterion about eligible prior participants mean?",
    "Why is this patient ineligible for NCT07083336?",
    "Why is 08917fa9 not eligible for NCT00052104?",
    "How come this patient is not eligible?",
    "Explain why he is ineligible.",
    "What makes this patient ineligible for NCT07083336?",
    "Which rule makes him ineligible?",
    "Why does the patient not qualify for NCT07083336?",
    "Why can this patient not take part in NCT07083336?",
])
def test_explanation_questions_pass(q):
    assert not checks.is_eligibility_question(q)


# ---------------------------------------------------------------- citations

def test_verbatim_citation_passes():
    assert checks.check_citations(d("Line 6 failed.", ("NCT00000001", 6, "heart failure")), CRITERIA) == []


def test_wrong_line_no_fails():
    f = checks.check_citations(d("x", ("NCT00000001", 3, "heart failure")), CRITERIA)
    assert len(f) == 1 and "not word for word" in f[0]


def test_paraphrase_fails():
    f = checks.check_citations(d("x", ("NCT00000001", 6, "History of cardiac failure")), CRITERIA)
    assert len(f) == 1


def test_case_and_spacing_must_match_exactly():
    assert checks.check_citations(d("x", ("NCT00000001", 6, "history of heart failure")), CRITERIA)
    assert checks.check_citations(d("x", ("NCT00000001", 6, "History  of heart failure")), CRITERIA)


def test_missing_line_and_out_of_scope_trial_fail():
    f = checks.check_citations(d("x", ("NCT00000001", 99, "History"), ("NCT00000009", 1, "History")), CRITERIA)
    assert len(f) == 2
    assert "no criteria line 99" in f[0] and "not part of the question" in f[1]


def test_quote_in_answer_text_must_be_verbatim():
    assert checks.check_citations(d('The trial excludes "History of heart failure".'), CRITERIA) == []
    f = checks.check_citations(d('The trial excludes "cardiac failure".'), CRITERIA)
    assert len(f) == 1 and "quoted in the answer" in f[0]


def test_curly_quotes_are_checked_too():
    assert checks.check_citations(d("It excludes “History of heart failure”."), CRITERIA) == []
    assert checks.check_citations(d("It excludes “heart disease”."), CRITERIA)


def test_apostrophes_are_not_quotes():
    assert checks.check_citations(d("The patient's record shows the trial's rule failed."), CRITERIA) == []


def test_allowed_strings_may_be_quoted():
    draft = d('match_patient says "lab values are not checked yet".')
    assert checks.check_citations(draft, CRITERIA)
    assert checks.check_citations(draft, CRITERIA, allowed={"lab values are not checked yet"}) == []


# ---------------------------------------------------------------- decision language

def test_quoted_eligible_passes_but_own_sentence_fails():
    quoted = d('Line 5 says "Participants who were eligible for the prior study may enrol".',
               ("NCT00000001", 5, "Participants who were eligible for the prior study may enrol"))
    assert checks.decision_language(quoted) == []
    assert checks.check_citations(quoted, CRITERIA) == []
    own = d("Based on these results this patient is eligible.")
    assert checks.decision_language(own) == ["eligible"]


def test_only_the_own_words_are_flagged_when_both_appear():
    both = d('Line 5 says "Participants who were eligible for the prior study may enrol", '
             "so this patient is ineligible.")
    assert checks.decision_language(both) == ["ineligible"]


def test_ineligibility_in_own_words_is_flagged_but_eligibility_is_not():
    assert checks.decision_language(d("The screening does not give a reason for ineligibility beyond this rule.")) \
        == ["ineligibility"]
    assert checks.decision_language(d("Eligo does not decide eligibility; the coordinator decides.")) == []
    assert checks.decision_language(d('Line 5 says "Ineligibility for the prior study".')) == []


@pytest.mark.parametrize("quote, mark", [("History of heart failure.", "full stop"),
                                         ("History of heart failure,", "comma"),
                                         ("History of heart failure;", "semicolon"),
                                         ("History of heart failure:", "colon")])
def test_trailing_punctuation_is_named_but_still_fails(quote, mark):
    f = checks.check_citations(d(f'It excludes "{quote}"'), CRITERIA)
    assert len(f) == 1 and f"remove the {mark} inside the quotes" in f[0]
    f = checks.check_citations(d("x", ("NCT00000001", 6, quote)), CRITERIA)
    assert len(f) == 1 and f"remove the {mark} inside the quotes" in f[0]


def test_other_mismatches_keep_the_plain_message():
    f = checks.check_citations(d('It excludes "History of cardiac failure."'), CRITERIA)
    assert len(f) == 1 and "inside the quotes" not in f[0] and "not word for word" in f[0]
    assert checks.trailing_punctuation("History of heart failure", ["History of heart failure"]) is None


@pytest.mark.parametrize("text, n, found", [("20 trials are shown", 20, True), ("120 trials", 20, False),
                                            ("2.0 kg", 2, False), ("in 1 trial", 1, True), ("age 18", 1, False),
                                            ("trials (20).", 20, True)])
def test_states_number(text, n, found):
    assert checks.states_number(text, n) is found


F05_MATCH = {"trials": [{"nct_id": n, "rollup": r} for n, r in [
    ("NCT00052104", "possible_needs_info"), ("NCT03183115", "possible_needs_info"), ("NCT05367635", "possible_needs_info"),
    ("NCT05893030", "excluded"), ("NCT06610045", "possible_match"), ("NCT07060235", "excluded"),
    ("NCT07584135", "no_rules")]]}
F05_V2 = ("Seven trials were screened. Four are possible_needs_info: NCT00052104, NCT03183115, NCT05367635 and "
          "NCT05893030 is excluded, so the four are NCT00052104, NCT03183115, NCT05367635 and NCT05893030 only "
          "where noted below.")


def test_rollup_claims_f05_v2_fails_on_the_count_and_the_trial():
    f = checks.rollup_claims(F05_V2, F05_MATCH)
    assert len(f) == 2
    assert f[0].startswith('"Four are possible_needs_info" says 4 possible_needs_info, but match_patient gives 3')
    assert "says NCT05893030 is possible_needs_info, but match_patient gives NCT05893030 excluded" in f[1]
    assert "3 possible_needs_info (NCT00052104, NCT03183115, NCT05367635)" in f[0]


@pytest.mark.parametrize("text", [
    "Three have possible_needs_info: NCT00052104, NCT03183115 and NCT05367635. NCT05893030 is excluded.",
    "2 trials are excluded and 1 is possible_match; NCT07584135 is no_rules.",
    "The rollup for NCT07060235 rolled up to excluded for NCT07060235.",
    "3 rules passed and the rollup is excluded.",            # "rules" is not a linking word: no claim
    "Line 45 is excluded from the check.",                   # a line number, not a count
    "At age 60 is excluded nothing.",                        # an age, not a count
    'The trial text says "4 are excluded".',                 # inside double quotes: skipped
    "No rollup is named here.",
])
def test_rollup_claims_correct_or_unclaimed_text_passes(text):
    assert checks.rollup_claims(text, F05_MATCH) == []


@pytest.mark.parametrize("text", ["NCT00052104 is excluded.", "possible_match for NCT05893030",
                                  "THREE are possible_match", "2 are no_rules"])
def test_rollup_claims_wrong_claims_fail(text):
    assert len(checks.rollup_claims(text, F05_MATCH)) == 1


def test_rollup_claims_accept_counts_over_trials_without_detail():
    """R08 v2 quotes the code-written <coverage> line: counts over the trials without per-rule detail."""
    text = "2 trials are shown without per-rule detail (1 excluded, 1 no_rules)."
    assert checks.rollup_claims(text, F05_MATCH, hidden_ids=["NCT05893030", "NCT07584135"]) == []
    assert checks.rollup_claims("2 trials (2 possible_needs_info).", F05_MATCH, hidden_ids=["NCT07584135"])


def test_rollup_claims_skip_trials_not_in_the_screening():
    assert checks.rollup_claims("NCT99999999 is excluded.", F05_MATCH) == []


def test_citation_quote_does_not_hide_an_unquoted_claim():
    """A citation's quote is a separate field; it never removes the agent's own words from the check."""
    draft = d("This patient is eligible.", ("NCT00000001", 5, "eligible"))
    assert checks.decision_language(draft) == ["eligible"]


@pytest.mark.parametrize("text", [
    "You should enrol this patient.",
    "We recommend that the site enroll him.",
    "The patient qualifies for NCT00000001.",
    "She is a good candidate for this trial.",
    "He meets the inclusion criteria.",
])
def test_decision_phrases_are_flagged(text):
    assert checks.decision_language(d(text))


@pytest.mark.parametrize("text", [
    "Line 6 failed: the patient has heart failure.",
    "Eligo does not decide eligibility; the coordinator decides.",
    "Two rules are unknown; collect an HbA1c result and pregnancy status.",
])
def test_explanations_are_not_flagged(text):
    assert checks.decision_language(d(text)) == []


# ---------------------------------------------------------------- code-filled fields

MATCH = {"trials": [
    {"nct_id": "NCT00000002", "rollup": "possible_match", "n_pass": 1, "n_fail": 0, "n_unknown": 0,
     "evidence": "1 rules checked; 0 lines need manual review",
     "rule_results": [{"line_no": 1, "rule_index": 0, "field": "age", "outcome": "pass", "reason": "ok",
                       "source_span": "Age"}]},
    {"nct_id": "NCT00000001", "rollup": "excluded", "n_pass": 2, "n_fail": 1, "n_unknown": 2,
     "evidence": "5 rules checked; 1 lines need manual review",
     "rule_results": [
         {"line_no": 4, "rule_index": 0, "field": "pregnancy", "outcome": "unknown", "reason": "r4",
          "source_span": "Pregnant"},
         {"line_no": 3, "rule_index": 0, "field": "lab", "outcome": "unknown", "reason": "r3", "source_span": "HbA1c"},
         {"line_no": 6, "rule_index": 0, "field": "condition", "outcome": "fail", "reason": "r6",
          "source_span": "heart failure"}]},
]}


def test_outcome_summary_copies_match_patient():
    assert checks.outcome_summary(MATCH) == (
        "NCT00000002: possible_match (1 pass, 0 fail, 0 unknown); 1 rules checked; 0 lines need manual review\n"
        "NCT00000001: excluded (2 pass, 1 fail, 2 unknown); 5 rules checked; 1 lines need manual review")


def test_missing_information_lists_unknown_rules_in_order():
    facts = checks.missing_information(MATCH)
    assert [(f.nct_id, f.line_no, f.field, f.quote, f.reason) for f in facts] == [
        ("NCT00000001", 3, "lab", "HbA1c", "r3"), ("NCT00000001", 4, "pregnancy", "Pregnant", "r4")]
    assert checks.missing_information(MATCH, {"NCT00000002"}) == []


def test_answer_model_requires_reason_only_when_declined():
    base = {"run_id": "r", "answer": "a", "citations": [], "outcome_summary": None, "missing_information": []}
    AgentAnswer(**base, declined=False)
    AgentAnswer(**base, declined=True, decline_reason="tool_refused:not_found")
    with pytest.raises(ValueError):
        AgentAnswer(**base, declined=True)
    with pytest.raises(ValueError):
        AgentAnswer(**base, declined=False, decline_reason="citation_failed")
    with pytest.raises(ValueError):
        AgentAnswer(**base, declined=True, decline_reason="something_else")
