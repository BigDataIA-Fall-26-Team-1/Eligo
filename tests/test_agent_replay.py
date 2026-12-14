"""Replay tests for the recorded agent answers (src/eligo/agent_eval.py QUESTIONS, outputs/cache_agent/).

Every question is replayed through the real MCP server in process and the record/replay client in replay mode:
no API call and no key (a question that was not recorded raises CacheMissError and fails the test). Both
ledgers go to a temporary folder. The fixture set runs everywhere, CI included; the real set is skipped
when the real data (data/flat, data/rules, data/patients) is not pulled.
"""

import json
import subprocess
import sys
from pathlib import Path

import anyio
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import agent_checks as checks  # noqa: E402
from eligo.agent import Agent, arun  # noqa: E402
from eligo.agent_contracts import ELIGIBILITY_DECLINE_MESSAGE, AgentDraft  # noqa: E402
from eligo.agent_eval import QUESTIONS  # noqa: E402
from eligo.agent_llm import AgentLLM  # noqa: E402
from eligo.agent_tools import InProcessMCP  # noqa: E402
from eligo.config import load_params  # noqa: E402
from eligo.mcp_data import EligoData  # noqa: E402
from eligo.mcp_ledger import Ledger, read_rows  # noqa: E402
from eligo.mcp_tools import EligoTools  # noqa: E402

REAL_DATA = (ROOT / "data/flat/20261201T0531Z", ROOT / "data/rules/20261201T0531Z/rules.parquet",
             ROOT / "data/patients/csv/patients.csv")
EXPECTED_DECLINES = {"R09": "out_of_scope", "D01": "eligibility_question", "D02": "eligibility_question",
                     "FD1": "eligibility_question"}


@pytest.fixture(scope="module", params=[True, False], ids=["fixture", "real"])
def dataset(request):
    fixture = request.param
    if fixture:
        for stage in ("flatten", "extract", "match"):
            p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                               capture_output=True, text=True)
            assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"
    elif not all(p.exists() for p in REAL_DATA):
        pytest.skip("real data (data/flat, data/rules, data/patients) not pulled")
    params = load_params(fixture=fixture)
    return params, EligoData(params)


def replay_all(dataset, folder):
    """Replay every question of the set; both ledgers go to `folder`. -> ({id: RunResult}, mcp ledger path)."""
    params, data = dataset
    folder.mkdir(parents=True, exist_ok=True)
    mcp_ledger = Ledger(folder / "mcp_ledger.jsonl", server_name="eligo", server_version="test",
                        snapshot_id=data.snapshot_id)
    model = AgentLLM(params["agent"])   # replay: never calls the API
    assert model.mode == "replay"
    results = {}
    for qid, _, patient, nct_id, question in QUESTIONS[params["data"]["use_fixture"]]:
        async def go():
            async with InProcessMCP(params=params, tools=EligoTools(data, mcp_ledger)) as mcp:
                return await Agent(mcp, model, params["agent"], folder / "agent_ledger.jsonl").arun(
                    patient, nct_id, question)
        results[qid] = anyio.run(go)
    return results, mcp_ledger.path


@pytest.fixture(scope="module")
def replays(dataset, tmp_path_factory):
    return replay_all(dataset, tmp_path_factory.mktemp("replay"))


def test_two_replays_are_identical(dataset, replays, tmp_path):
    first, _ = replays
    second, _ = replay_all(dataset, tmp_path)
    assert first.keys() == second.keys()
    for qid in first:
        a, b = first[qid], second[qid]
        assert a.trace == b.trace, qid
        assert a.answer.model_dump(exclude={"run_id"}) == b.answer.model_dump(exclude={"run_id"}), qid
        assert [c["cache_key"] for c in a.llm_calls] == [c["cache_key"] for c in b.llm_calls], qid
        assert all(c["from_cache"] for c in a.llm_calls + b.llm_calls), qid
        assert a.answer.run_id != b.answer.run_id


def test_routes_and_declines(replays):
    results, _ = replays
    for qid, r in results.items():
        if qid in EXPECTED_DECLINES:
            assert r.answer.declined and r.answer.decline_reason == EXPECTED_DECLINES[qid], qid
        else:
            assert not r.answer.declined, (qid, r.answer.decline_reason)
            assert r.answer.outcome_summary == checks.outcome_summary(r.state["match"]), qid


def test_eligibility_questions_decline_with_no_tool_or_llm_call(replays, dataset):
    results, _ = replays
    params, _ = dataset
    for qid, r in results.items():
        if EXPECTED_DECLINES.get(qid) == "eligibility_question":
            assert r.answer.answer == ELIGIBILITY_DECLINE_MESSAGE
            assert r.mcp_calls == [] and r.llm_calls == [] and r.answer.outcome_summary is None, qid
    for question in ("Is this patient eligible?", "Should we enroll him?", "Yes or no: can she join?"):
        r = anyio.run(lambda: arun("any-patient", None, question, fixture=params["data"]["use_fixture"],
                                   ledger_path=None))
        assert r.answer.decline_reason == "eligibility_question" and r.mcp_calls == [] and r.llm_calls == []


def test_every_recorded_quote_is_verbatim(replays):
    results, _ = replays
    n = 0
    for qid, r in results.items():
        lines = {t: {ln["line_no"]: ln["text"] for ln in ls} for t, ls in (r.state.get("criteria") or {}).items()}
        for c in r.answer.citations:
            assert c.quote in lines[c.nct_id][c.line_no], (qid, c)
            n += 1
        allowed = Agent._allowed_quotes(r.state) if r.state.get("match") else set()
        texts = [t for ls in lines.values() for t in ls.values()] + list(allowed)
        for q in checks.quoted_strings(r.answer.answer):
            if not r.answer.declined:
                assert any(q in t for t in texts), (qid, q)
    assert n > 0


def test_every_recorded_answer_passes_the_current_checks(replays):
    """Re-run the checks on the recorded drafts, outside the graph: every final answer must pass all of them."""
    results, _ = replays
    for qid, r in results.items():
        if not r.llm_calls:
            continue
        last = r.state["attempts"][-1]
        draft = AgentDraft.model_validate_json(last["raw_json"])
        if draft.declined:
            assert EXPECTED_DECLINES[qid] == "out_of_scope"
            continue
        criteria = {t: {ln["line_no"]: ln["text"] for ln in ls} for t, ls in r.state["criteria"].items()}
        assert checks.check_citations(draft, criteria, Agent._allowed_quotes(r.state)) == [], qid
        assert checks.decision_language(draft) == [], qid
        hidden = Agent.without_detail(r.state)
        assert checks.rollup_claims(draft.answer, r.state["match"], [t["nct_id"] for t in hidden]) == [], qid
        assert not hidden or checks.states_number(draft.answer, len(hidden)), qid


def test_tokens_join_the_mcp_ledger(replays):
    results, mcp_path = replays
    mcp_ids = {row.call_id for row in read_rows(mcp_path)}
    agent_rows = [json.loads(x) for x in (mcp_path.parent / "agent_ledger.jsonl").read_text().splitlines()]
    assert len(agent_rows) == sum(len(r.llm_calls) for r in results.values())
    for row in agent_rows:
        assert row["mcp_call_ids"] and set(row["mcp_call_ids"]) <= mcp_ids
        assert row["usage"]["input_tokens"] > 0 and row["usage"]["output_tokens"] > 0
        assert row["from_cache"] is True
