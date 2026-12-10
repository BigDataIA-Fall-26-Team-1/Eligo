"""Tests for the MCP server (src/eligo/mcp_server.py): a real MCP client talks to the server in memory.

The client goes through the mcp library exactly as an agent would (list tools, call tools), so these
tests also prove that calls the library would normally reject (unknown tool, bad arguments) still
reach our gate and the ledger. Fixture data only; the ledger goes to a temporary folder.
"""

import subprocess
import sys
from pathlib import Path

import anyio
import pytest
from mcp.shared.memory import create_connected_server_and_client_session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import mcp_contracts as c  # noqa: E402
from eligo.config import load_params  # noqa: E402
from eligo.mcp_data import EligoData  # noqa: E402
from eligo.mcp_ledger import Ledger, read_rows  # noqa: E402
from eligo.mcp_server import build_server  # noqa: E402
from eligo.mcp_tools import EligoTools  # noqa: E402

TRIAL = "NCT07584135"


@pytest.fixture(scope="module")
def data():
    for stage in ("flatten", "extract", "match"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"
    return EligoData(fixture=True)


@pytest.fixture
def server(data, tmp_path):
    led = Ledger(tmp_path / "mcp_ledger.jsonl", server_name="eligo", server_version="test",
                 snapshot_id=data.snapshot_id)
    return build_server(EligoTools(data, led), load_params(fixture=True)), led


def _session(server, work):
    """Open an in-memory MCP client session to the server, run work(session), return its result."""
    async def run():
        async with create_connected_server_and_client_session(server._mcp_server) as session:
            return await work(session)
    return anyio.run(run)


def _call(server, name, arguments):
    return _session(server, lambda s: s.call_tool(name, arguments))


def test_the_server_lists_exactly_six_read_only_tools(server):
    srv, _ = server
    tools = _session(srv, lambda s: s.list_tools()).tools
    assert [t.name for t in tools] == list(c.TOOL_NAMES)
    for t in tools:
        assert t.inputSchema["type"] == "object" and t.description
        assert t.annotations.readOnlyHint is True and t.annotations.destructiveHint is False


def test_every_tool_can_be_called_through_mcp(server, data):
    srv, led = server
    pid = sorted(p for p, r in data.patients.items() if not r["DEATHDATE"])[0]
    calls = [("get_trial", {"nct_id": TRIAL}), ("get_criteria", {"nct_id": TRIAL, "limit": 2}),
             ("get_rules", {"nct_id": TRIAL, "line_category": "all"}),
             ("get_patient_summary", {"patient_id": pid}), ("match_patient", {"patient_id": pid}),
             ("search_criteria", {"query": "age"})]
    for name, args in calls:
        r = _call(srv, name, args)
        assert r.isError is False, (name, r.content[0].text)
        assert r.structuredContent["call_id"] and r.structuredContent["snapshot_id"] == "FIXTURE"
        c.TOOLS[name][1].model_validate(r.structuredContent)
    rows = read_rows(led.path)
    assert [row.tool for row in rows] == [n for n, _ in calls] and {row.outcome for row in rows} == {"ok"}


def test_an_unknown_tool_reaches_the_gate_and_the_ledger(server):
    srv, led = server
    r = _call(srv, "delete_everything", {"x": 1})
    assert r.isError is True and r.structuredContent["code"] == "unknown_tool"
    row = read_rows(led.path)[-1]
    assert (row.tool, row.outcome, row.refusal_code) == ("delete_everything", "refused", "unknown_tool")
    assert row.call_id == r.structuredContent["call_id"]


@pytest.mark.parametrize("args", [{"nct_id": "NCT123"}, {}, {"nct_id": TRIAL, "extra": 1}, {"nct_id": 5}])
def test_bad_arguments_reach_the_gate_and_the_ledger(server, args):
    srv, led = server
    r = _call(srv, "get_trial", args)
    assert r.isError is True and r.structuredContent["code"] == "invalid_input"
    assert read_rows(led.path)[-1].refusal_code == "invalid_input"


def test_a_refusal_is_marked_as_an_error_for_the_agent(server):
    srv, _ = server
    r = _call(srv, "get_trial", {"nct_id": "NCT99999999"})
    assert r.isError is True
    assert r.structuredContent["refused"] is True and r.structuredContent["code"] == "not_found"


def test_the_client_name_is_recorded_as_caller(server):
    srv, led = server
    _call(srv, "get_trial", {"nct_id": TRIAL})
    assert read_rows(led.path)[-1].caller   # the mcp client sends its name in the handshake


def test_check_flag_loads_everything_and_lists_the_tools():
    p = subprocess.run([sys.executable, "src/eligo/mcp_server.py", "--fixture", "--check"], cwd=ROOT,
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-2000:]
    assert p.stdout == ""   # stdout is reserved for the stdio protocol
    assert "tools: " + ", ".join(c.TOOL_NAMES) in p.stderr
