"""Tests for the agent on the real MCP layer (src/eligo/agent_tools.py, agent.py), fixture data only.

The agent talks to the real MCP server in memory (InProcessMCP), so every call passes the Part 6 gate and
writes a row to a temporary MCP ledger. The model is either the scripted fake or the record/replay
client with a fake API (recorded into a temporary cache, then replayed with no API). No real API call,
no key, no DVC data.
"""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import anyio
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent_fakes import ScriptedModel, draft  # noqa: E402
from eligo import agent_checks as checks  # noqa: E402
from eligo.agent import Agent, agent_ledger_path, arun  # noqa: E402
from eligo.agent_llm import TOOL_NAME, AgentLLM  # noqa: E402
from eligo.agent_tools import CLIENT_NAME, InProcessMCP, StdioMCP  # noqa: E402
from eligo.config import load_params  # noqa: E402
from eligo.mcp_data import EligoData  # noqa: E402
from eligo.mcp_ledger import Ledger, read_rows  # noqa: E402
from eligo.mcp_tools import EligoTools  # noqa: E402

PATIENT = "08917fa9-c6ca-7569-27d5-b655cb688998"   # 29, female
TRIAL = "NCT00052104"                                # the fixture demo pair: excluded (age)
QUESTION = "Why was this patient excluded from NCT00052104?"


@pytest.fixture(scope="module")
def data():
    for stage in ("flatten", "extract", "match"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"
    return EligoData(fixture=True)


@pytest.fixture
def mcp_ledger(data, tmp_path):
    return Ledger(tmp_path / "mcp_ledger.jsonl", server_name="eligo", server_version="test",
                  snapshot_id=data.snapshot_id)


def client(data, ledger):
    return InProcessMCP(params=load_params(fixture=True), tools=EligoTools(data, ledger))


def fixture_draft(data, patient=PATIENT, trial=TRIAL):
    """A draft that quotes the criteria line of the first failed rule, word for word (built from the data)."""
    out = data.match(data.patient(patient), [c for c in data.conditions if c["PATIENT"] == patient], trial, True)
    rule = next(r for r in out["trials"][0]["rule_results"] if r["outcome"] == "fail")
    line = next(ln for ln in data.criteria(trial, limit=500)["lines"] if ln["line_no"] == rule["line_no"])
    return draft(f'Line {rule["line_no"]} failed: "{rule["source_span"]}".',
                 [(trial, rule["line_no"], line["text"])]), out


def run_agent(data, mcp_ledger, model, tmp_path, patient=PATIENT, nct_id=TRIAL, question=QUESTION):
    async def go():
        async with client(data, mcp_ledger) as mcp:
            return await Agent(mcp, model, load_params(fixture=True)["agent"],
                               tmp_path / "agent_ledger.jsonl").arun(patient, nct_id, question)
    return anyio.run(go)


# ---------------------------------------------------------------- the agent over real MCP

def test_answer_over_real_mcp_and_both_ledgers_join(data, mcp_ledger, tmp_path):
    good, match = fixture_draft(data)
    result = run_agent(data, mcp_ledger, ScriptedModel(good), tmp_path)
    a = result.answer
    assert not a.declined, a
    assert a.outcome_summary == checks.outcome_summary(match) and a.outcome_summary.startswith(f"{TRIAL}: excluded")
    assert a.citations[0].nct_id == TRIAL
    rows = read_rows(mcp_ledger.path)
    assert [r.tool for r in rows] == ["get_patient_summary", "get_trial", "get_criteria", "match_patient"]
    assert {r.caller for r in rows} == {CLIENT_NAME} and {r.outcome for r in rows} == {"ok"}
    assert [r.call_id for r in rows] == [c["call_id"] for c in result.mcp_calls]
    agent_rows = [json.loads(x) for x in (tmp_path / "agent_ledger.jsonl").read_text().splitlines()]
    assert agent_rows == result.llm_calls and len(agent_rows) == 1
    assert agent_rows[0]["mcp_call_ids"] == [r.call_id for r in rows]   # tokens join the MCP ledger


def test_refusals_from_the_real_gate_decline(data, mcp_ledger, tmp_path):
    for patient, nct_id, code in [("constructed-deceased", TRIAL, "tool_refused:patient_deceased"),
                                  (PATIENT, "NCT99999999", "tool_refused:not_found"),
                                  ({"age_years": 40, "sex": "female", "current_conditions": ["Not a label"]}, TRIAL,
                                   "tool_refused:invalid_input")]:
        model = ScriptedModel()
        a = run_agent(data, mcp_ledger, model, tmp_path, patient=patient, nct_id=nct_id).answer
        assert a.declined and a.decline_reason == code and model.requests == []
    assert {r.outcome for r in read_rows(mcp_ledger.path)} == {"ok", "refused"}


def test_every_extracted_trial(data, mcp_ledger, tmp_path):
    model = ScriptedModel(draft("The screening results are in the outcome summary."))
    result = run_agent(data, mcp_ledger, model, tmp_path, nct_id=None, question="Which rules are unknown?")
    assert not result.answer.declined
    assert len(result.answer.outcome_summary.splitlines()) == len(data.extracted)
    detail = result.state["detail_trials"]
    assert [a["nct_id"] for t, a in ((c["tool"], c["arguments"]) for c in result.mcp_calls)
            if t == "get_criteria"] == detail


# ---------------------------------------------------------------- record, then replay with no API

class FakeAPI:
    def __init__(self, *drafts):
        self.drafts = list(drafts)
        self.requests = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        d = self.drafts.pop(0)
        return SimpleNamespace(
            id="msg", model="claude-haiku-5-5", stop_reason="tool_use",
            content=[SimpleNamespace(type="tool_use", id=f"toolu_{len(self.requests)}", name=TOOL_NAME, input=d)],
            usage=SimpleNamespace(input_tokens=2000, output_tokens=80, cache_creation_input_tokens=0,
                                  cache_read_input_tokens=0))


def test_record_then_replay_gives_the_same_run(data, mcp_ledger, tmp_path):
    good, _ = fixture_draft(data)
    bad = draft('Line 1 says "not in the criteria".', [(TRIAL, 1, "not in the criteria")])
    agent = {**load_params(fixture=True)["agent"], "cache_dir": str(tmp_path / "cache"), "request_delay_s": 0}
    api = FakeAPI(bad, good)
    rec = run_agent(data, mcp_ledger, AgentLLM(agent, mode="record", api=api), tmp_path)
    assert not rec.answer.declined and len(api.requests) == 2          # explain, repair
    assert api.requests[1]["messages"][2]["content"][0]["tool_use_id"] == "toolu_1"
    rep = run_agent(data, mcp_ledger, AgentLLM(agent), tmp_path)         # replay: no api
    assert rep.trace == rec.trace
    assert [r["cache_key"] for r in rep.llm_calls] == [r["cache_key"] for r in rec.llm_calls]
    assert [r["from_cache"] for r in rep.llm_calls] == [True, True]
    assert rep.answer.model_dump(exclude={"run_id"}) == rec.answer.model_dump(exclude={"run_id"})
    assert {c["call_id"] for c in rep.mcp_calls}.isdisjoint({c["call_id"] for c in rec.mcp_calls})
    assert len(list((tmp_path / "cache").glob("*.json"))) == 2


# ---------------------------------------------------------------- the public function and the CLI

def test_eligibility_question_starts_no_server_and_no_model():
    model = ScriptedModel()
    result = anyio.run(lambda: arun(PATIENT, TRIAL, "Is this patient eligible?", fixture=True, model=model,
                                    ledger_path=None))
    assert result.answer.decline_reason == "eligibility_question"
    assert result.mcp_calls == [] and model.requests == []


def test_agent_ledger_path():
    assert agent_ledger_path(load_params(fixture=True)) == ROOT / "tests/fixtures/out/ledger/agent_ledger.jsonl"
    assert agent_ledger_path(load_params()) == ROOT / "outputs/ledger/agent_ledger.jsonl"


def test_stdio_client_reaches_the_same_server(data):
    async def go():
        async with StdioMCP(fixture=True) as mcp:
            return await mcp.call("get_trial", {"nct_id": TRIAL}), await mcp.call("get_trial", {"nct_id": "NCT9"})
    ok, refused = anyio.run(go)
    assert ok["nct_id"] == TRIAL and ok["call_id"]
    assert refused["refused"] is True and refused["code"] == "invalid_input"


def test_cli_declines_an_eligibility_question_and_reports_a_replay_miss(data):
    p = subprocess.run([sys.executable, "src/eligo/agent.py", "--fixture", "--json", "--question",
                        "Should I enrol this patient?"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["decline_reason"] == "eligibility_question"
    p = subprocess.run([sys.executable, "src/eligo/agent.py", "--fixture", "--question", "Why only this rule?"],
                       cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 1 and "replay: no cached agent response" in p.stderr
