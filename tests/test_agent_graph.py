"""Tests for the agent graph (src/eligo/agent.py) on fake MCP tools and a scripted model.

The fake tools return real mcp_contracts output models (tests/agent_fakes.py); the scripted model returns
fixed AgentDraft JSON. No LLM, no API key, no data files.
"""

import json
import sys
from pathlib import Path

import anyio
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent_fakes import (ALIVE, BAD_CITATION, DECEASED, GOOD, SETTINGS, T1, T2, T_NOT_EXTRACTED,  # noqa: E402
                         FakeTools, ScriptedModel, draft)
from eligo.agent import Agent, explain  # noqa: E402
from eligo.agent_contracts import DECLINE_MESSAGES, ELIGIBILITY_DECLINE_MESSAGE  # noqa: E402

T1_SUMMARY = "NCT00000001: excluded (2 pass, 1 fail, 2 unknown); 5 rules checked; 1 lines need manual review"
T2_SUMMARY = "NCT00000002: possible_match (1 pass, 0 fail, 0 unknown); 1 rules checked; 0 lines need manual review"


def run(*replies, patient=ALIVE, nct_id=T1, question="Why was this patient excluded?", settings=None,
        tools=None, ledger_path=None):
    tools = tools or FakeTools()
    model = ScriptedModel(*replies)
    agent = Agent(tools, model, settings or SETTINGS, ledger_path)
    result = anyio.run(lambda: agent.arun(patient, nct_id, question))
    return result, tools, model


def nodes(trace):
    return [e.split(":")[0] for e in trace]


# ---------------------------------------------------------------- the decline before any call

def test_eligibility_question_declines_with_no_tool_or_model_call():
    result, tools, model = run(question="Is this patient eligible for NCT00000001?")
    a = result.answer
    assert a.declined and a.decline_reason == "eligibility_question"
    assert a.answer == ELIGIBILITY_DECLINE_MESSAGE
    assert a.outcome_summary is None and a.missing_information == [] and a.citations == []
    assert tools.calls == [] and model.requests == []
    assert result.trace == ["guard: eligibility question", "decline: eligibility_question"]


# ---------------------------------------------------------------- the main route

def test_single_trial_route_and_answer():
    result, tools, model = run(GOOD)
    a = result.answer
    assert not a.declined and a.decline_reason is None
    assert a.answer == GOOD["answer"]
    assert [(c.nct_id, c.line_no, c.quote) for c in a.citations] == [
        (T1, 6, "History of heart failure"), (T1, 3, "HbA1c between 7.0% and 10.5%")]
    assert a.outcome_summary == T1_SUMMARY
    assert [(m.line_no, m.field, m.quote) for m in a.missing_information] == [
        (3, "lab", "HbA1c between 7.0% and 10.5%"), (4, "pregnancy", "Pregnant or breastfeeding women")]
    assert nodes(result.trace) == ["guard", "load_context", "load_context", "load_context", "screen",
                                   "ask_coordinator", "explain", "check_citations", "respond"]
    assert [t for t, _, _ in tools.calls] == ["get_patient_summary", "get_trial", "get_criteria", "match_patient"]
    assert tools.calls[3][1] == {"patient_id": ALIVE, "nct_id": T1, "include_reasons": True}
    assert len(model.requests) == 1


def test_no_unknown_rule_skips_ask_coordinator():
    good = draft('Line 1 passed: "Age 18 years or older".', [(T2, 1, "Age 18 years or older")])
    result, _, _ = run(good, nct_id=T2)
    assert "ask_coordinator" not in nodes(result.trace)
    assert result.answer.missing_information == []
    assert result.answer.outcome_summary == T2_SUMMARY


def test_llm_context_has_no_call_ids_and_holds_the_tool_outputs():
    result, tools, model = run(GOOD)
    text = model.requests[0][0]["content"]
    for _, _, call_id in tools.calls:
        assert call_id not in text
    assert '"call_id"' not in text
    for tag in ("question", "patient", "trial", "screening", "criteria", "missing_information"):
        assert f"<{tag}>" in text
    assert "History of heart failure" in text and "lab values are not checked yet" in text


def test_outcome_summary_is_copied_even_when_the_model_contradicts_it():
    contra = draft("The screening found a possible_match for this trial and every rule passed.")
    result, _, _ = run(contra)
    assert not result.answer.declined
    assert result.answer.outcome_summary == T1_SUMMARY


def test_inline_patient_skips_patient_summary():
    patient = {"age_years": 60, "sex": "male", "current_conditions": ["Heart failure"], "past_conditions": []}
    result, tools, _ = run(GOOD, patient=patient)
    assert not result.answer.declined
    assert [t for t, _, _ in tools.calls] == ["get_trial", "get_criteria", "match_patient"]
    assert tools.calls[-1][1]["patient"] == patient


def test_criteria_are_read_page_by_page():
    result, tools, model = run(GOOD, settings={**SETTINGS, "criteria_page_size": 2})
    pages = [a for t, a, _ in tools.calls if t == "get_criteria"]
    assert [p["offset"] for p in pages] == [0, 2, 4]
    assert not result.answer.declined
    assert "History of heart failure" in model.requests[0][0]["content"]


# ---------------------------------------------------------------- one trial or every trial

CAPPED = {**SETTINGS, "max_trials_in_detail": 1}
STATED = draft('One trial is in detail; 1 trial is shown without per-rule detail. The age rule passed: '
               '"Age 18 years or older".', [(T2, 1, "Age 18 years or older")])


def test_cross_trial_orders_detail_trials_and_caps_them():
    result, tools, model = run(STATED, nct_id=None, settings=CAPPED)
    assert [a["nct_id"] for t, a, _ in tools.calls if t == "get_criteria"] == [T2]   # possible_match first
    assert result.answer.outcome_summary == T1_SUMMARY + "\n" + T2_SUMMARY            # every trial, in match order
    screening = model.requests[0][0]["content"].split("<screening>")[1].split("</screening>")[0]
    t1 = next(t for t in json.loads(screening)["trials"] if t["nct_id"] == T1)
    assert t1["rule_results"] is None                                                 # not in detail
    # a citation to a trial that is not in detail fails, and after one repair the agent declines
    cite_t1 = draft('1 trial has no detail. Line 6: "History of heart failure".', [(T1, 6, "History of heart failure")])
    result, _, model = run(cite_t1, cite_t1, nct_id=None, settings=CAPPED)
    assert result.answer.decline_reason == "citation_failed" and len(model.requests) == 2


def test_missing_information_covers_trials_without_detail():
    """Code fills missing_information from every trial; the LLM's input lists only the trials in detail."""
    result, _, model = run(STATED, nct_id=None, settings=CAPPED)
    assert "ask_coordinator" in nodes(result.trace)                 # T1 (not in detail) has unknown rules
    assert [(m.nct_id, m.line_no) for m in result.answer.missing_information] == [(T1, 3), (T1, 4)]
    context = model.requests[0][0]["content"]
    shown = json.loads(context.split("<missing_information>")[1].split("</missing_information>")[0])
    assert shown == []                                              # T2, the only trial in detail, has none


def test_coverage_line_is_written_by_code_and_the_answer_must_state_it():
    silent = draft('The age rule passed: "Age 18 years or older".', [(T2, 1, "Age 18 years or older")])
    result, _, model = run(silent, STATED, nct_id=None, settings=CAPPED)
    coverage = model.requests[0][0]["content"].split("<coverage>")[1].split("</coverage>")[0].strip()
    assert coverage.startswith("Per-rule results are shown for 1 of the 2 trials. 1 trials are shown without "
                               "per-rule detail (rollup and counts only): 1 excluded.")
    assert result.state["attempts"][0]["failures"][0][0] == "coverage_not_stated"
    assert not result.answer.declined and len(model.requests) == 2      # repaired once, then passed
    result, _, _ = run(silent, silent, nct_id=None, settings=CAPPED)
    assert result.answer.decline_reason == "coverage_not_stated"
    assert len(result.answer.missing_information) == 2                  # still filled on a decline


def test_single_trial_has_no_coverage_line():
    _, _, model = run(GOOD)
    assert "<coverage>" not in model.requests[0][0]["content"]


def test_rollup_mismatch_is_repaired_with_the_correct_counts():
    wrong = draft("2 trials are excluded.")
    right = draft("1 trial is excluded and 1 is possible_match.")
    result, _, model = run(wrong, right, nct_id=None)
    message = model.requests[1][2]["content"][0]["content"]
    assert '"2 trials are excluded" says 2 excluded, but match_patient gives 1 excluded' in message
    assert "1 excluded (NCT00000001); 1 possible_match (NCT00000002)" in message
    assert result.state["attempts"][0]["failures"][0][0] == "rollup_mismatch"
    assert not result.answer.declined


def test_rollup_mismatch_twice_declines():
    wrong = draft("2 trials are excluded.")
    result, _, model = run(wrong, wrong, nct_id=None)
    a = result.answer
    assert a.declined and a.decline_reason == "rollup_mismatch" and len(model.requests) == 2
    assert a.outcome_summary == T1_SUMMARY + "\n" + T2_SUMMARY and len(a.missing_information) == 2


def test_trailing_full_stop_repair_message_then_pass():
    """F04 in v1: a reason quoted with the sentence's full stop inside the quotes. The check stays exact; the
    repair message names the full stop, and a draft that removes it passes."""
    reason = "lab values are not checked yet"
    bad = draft(f'Line 3 is unknown: "{reason}."', [(T1, 3, "HbA1c between 7.0% and 10.5%")])
    fixed = draft(f'Line 3 is unknown: "{reason}".', [(T1, 3, "HbA1c between 7.0% and 10.5%")])
    result, _, model = run(bad, fixed)
    message = model.requests[1][2]["content"][0]["content"]
    assert "remove the full stop inside the quotes" in message
    assert not result.answer.declined and nodes(result.trace)[-2:] == ["check_citations", "respond"]


# ---------------------------------------------------------------- repair and decline

def test_bad_citation_is_repaired_once_then_passes():
    result, _, model = run(BAD_CITATION, GOOD)
    assert not result.answer.declined
    assert nodes(result.trace)[-4:] == ["check_citations", "repair", "check_citations", "respond"]
    second = model.requests[1]
    assert second[1]["role"] == "assistant" and second[1]["content"][0]["type"] == "tool_use"
    tr = second[2]["content"][0]
    assert tr["type"] == "tool_result" and tr["tool_use_id"] == "toolu_1" and tr["is_error"] is True
    assert "a history of cardiac failure" in tr["content"]
    assert second[0] == model.requests[0][0]


def test_bad_citation_twice_gives_one_repair_then_decline():
    result, _, model = run(BAD_CITATION, BAD_CITATION)
    a = result.answer
    assert len(model.requests) == 2
    assert result.trace.count("repair: llm") == 1
    assert a.declined and a.decline_reason == "citation_failed"
    assert a.answer == DECLINE_MESSAGES["citation_failed"] and a.citations == []
    assert a.outcome_summary == T1_SUMMARY and len(a.missing_information) == 2


def test_decision_language_is_repaired_then_declined():
    bad = draft("Based on these rules this patient is eligible.")
    result, _, model = run(bad, bad)
    assert result.answer.decline_reason == "decision_language" and len(model.requests) == 2
    assert '"eligible" states an eligibility decision' in model.requests[1][2]["content"][0]["content"]


def test_quoted_eligible_passes_in_the_graph():
    q = "Participants who were eligible for the prior study may enrol"
    ok = draft(f'Line 5 needs manual review: "{q}".', [(T1, 5, q)])
    result, _, _ = run(ok)
    assert not result.answer.declined


def test_invalid_output_twice_declines():
    result, _, model = run(None, '{"answer": "x", "extra": 1}')
    assert result.answer.decline_reason == "invalid_output" and len(model.requests) == 2
    last = model.requests[1][-1]   # no tool_use to answer, so the repair is a plain user message
    assert last["role"] == "user" and isinstance(last["content"], str) and "cut off" in last["content"]


def test_model_decline_is_out_of_scope():
    result, _, model = run(draft("", declined=True, decline_reason="asks for a dosing recommendation"))
    assert result.answer.decline_reason == "out_of_scope" and len(model.requests) == 1
    assert result.answer.outcome_summary == T1_SUMMARY


# ---------------------------------------------------------------- tool refusals and errors

@pytest.mark.parametrize("patient, nct_id, code, n_calls", [
    (DECEASED, T1, "tool_refused:patient_deceased", 1),
    ("no-such-patient", T1, "tool_refused:not_found", 1),
    (ALIVE, "NCT99999999", "tool_refused:not_found", 2),
    (ALIVE, T_NOT_EXTRACTED, "tool_refused:not_extracted", 4),
    (ALIVE, "NCT123", "tool_refused:invalid_input", 2),
    ({"age_years": 200, "sex": "male"}, T1, "tool_refused:invalid_input", 3),
])
def test_refusals_decline_without_a_model_call(patient, nct_id, code, n_calls):
    result, tools, model = run(patient=patient, nct_id=nct_id)
    a = result.answer
    assert a.declined and a.decline_reason == code
    assert model.requests == [] and len(tools.calls) == n_calls
    assert a.outcome_summary is None and a.missing_information == []
    assert a.answer.startswith("The screening data could not be read for this request: ")


def test_tool_error_declines():
    result, _, model = run(tools=FakeTools(fail_tool="match_patient"))
    assert result.answer.decline_reason == "tool_error:RuntimeError" and model.requests == []


# ---------------------------------------------------------------- ledger, determinism, public API

def test_ledger_rows_join_tool_calls(tmp_path):
    ledger = tmp_path / "agent_ledger.jsonl"
    result, tools, _ = run(BAD_CITATION, GOOD, ledger_path=ledger)
    rows = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert rows == result.llm_calls and [r["node"] for r in rows] == ["explain", "repair"]
    assert {r["run_id"] for r in rows} == {result.answer.run_id}
    assert rows[0]["mcp_call_ids"] == [cid for _, _, cid in tools.calls]
    assert rows[0]["usage"]["input_tokens"] == 1001 and rows[1]["usage"]["input_tokens"] == 1002


def test_two_runs_give_identical_traces_and_requests():
    r1, _, m1 = run(BAD_CITATION, GOOD)
    r2, _, m2 = run(BAD_CITATION, GOOD)
    assert r1.trace == r2.trace
    assert m1.requests == m2.requests
    assert [r["cache_key"] for r in r1.llm_calls] == [r["cache_key"] for r in r2.llm_calls]
    assert r1.answer.run_id != r2.answer.run_id
    assert r1.answer.model_dump(exclude={"run_id"}) == r2.answer.model_dump(exclude={"run_id"})


def test_explain_wrapper_and_bad_requests():
    kw = {"tools": FakeTools(), "settings": SETTINGS, "ledger_path": None}
    a = explain(ALIVE, T1, "Why was this patient excluded?", model=ScriptedModel(GOOD), **kw)
    assert not a.declined and a.outcome_summary == T1_SUMMARY
    with pytest.raises(ValueError):
        explain(ALIVE, T1, "  ", model=ScriptedModel(), **kw)
    with pytest.raises(ValueError):
        explain(42, T1, "Why?", model=ScriptedModel(), **kw)


def test_langsmith_tracing_is_off_by_default():
    """Importing the agent in a clean environment turns tracing off; a value the user set is kept."""
    import os
    import subprocess
    code = "import os, eligo.agent; print(os.environ['LANGSMITH_TRACING'], os.environ['LANGCHAIN_TRACING_V2'])"
    env = {k: v for k, v in os.environ.items() if k not in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2")}
    env["PYTHONPATH"] = str(ROOT / "src")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["false", "false"]
    env["LANGSMITH_TRACING"] = "true"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert out.stdout.split()[0] == "true"
