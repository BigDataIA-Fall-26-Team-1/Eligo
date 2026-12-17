"""Part 6: the Eligo MCP server. Six read-only tools; a ledger row for every call and every refusal.

Built with the mcp library (pinned mcp==1.30.0, FastMCP). FastMCP's own @tool registration is not used,
because the library would then check arguments and reject unknown tool names before our code runs, and
those calls would never reach the ledger. Instead the server installs its own two handlers:

    list tools   the six tools, each with the JSON schema of its input model (mcp_contracts.TOOLS)
    call tool    every call, known or not, valid or not, goes to EligoTools.call() (the gate in
                 mcp_tools.py), which refuses, runs or reports an error, and writes one ledger row

A result is returned as JSON text and as structured content. Refusals and errors are marked isError, so
the calling agent sees them as failed calls; their structured content says why.

Usage (from the repo root):
    python src/eligo/mcp_server.py                       # stdio (what Claude Desktop and most clients use)
    python src/eligo/mcp_server.py --transport http      # HTTP on mcp.http_host:mcp.http_port, path /mcp
    python src/eligo/mcp_server.py --fixture             # the committed fixture instead of the real data
    python src/eligo/mcp_server.py --check               # load everything, list the six tools, exit
Nothing is printed to stdout except the protocol itself (stdio uses stdout); messages go to stderr.
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import anyio  # noqa: E402
from mcp import types  # noqa: E402
from mcp.server.fastmcp import FastMCP  # noqa: E402

from eligo import mcp_contracts as c  # noqa: E402
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.mcp_data import EligoData  # noqa: E402
from eligo.mcp_ledger import Ledger  # noqa: E402
from eligo.mcp_tools import EligoTools  # noqa: E402

INSTRUCTIONS = (
    "Eligo pre-screens synthetic patients for clinical trials. These six tools only read data. "
    "match_patient runs deterministic code; its results are not eligibility decisions: a coordinator "
    "reviews every result. Quote the criterion (source_span) behind any claim you make about a rule.")

DESCRIPTIONS = {
    "get_trial": "Registry facts for one trial: title, status, age and sex limits, conditions, MeSH terms, "
                 "number of sites, and whether its criteria were extracted.",
    "get_criteria": "The trial's eligibility criteria, one line each, with what extraction did with each line "
                    "(rule, declined, triaged, ...) and the trial's coverage counts. Paged with limit and offset.",
    "get_rules": "The typed rules extracted from one trial's criteria, each with the verbatim quote it came from. "
                 "line_category 'rule' is what matching uses; 'low_confidence' is held for human review.",
    "get_patient_summary": "Age, sex and the mapped conditions of one synthetic patient. Nothing else about the "
                           "patient is returned.",
    "match_patient": "Check one patient (by id, or described inline) against the rules of every extracted trial "
                     "or one trial. Deterministic code, no LLM. Each rule gives pass, fail or unknown with a "
                     "reason; each trial gets a rollup. Not an eligibility decision.",
    "search_criteria": "Keyword search (every word must appear) in the criteria lines of the extracted trials.",
}
assert tuple(DESCRIPTIONS) == c.TOOL_NAMES

READ_ONLY = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True,
                                  openWorldHint=False)


def tool_list():
    """The six tools as MCP sees them: name, description, input JSON schema, read-only annotation."""
    return [types.Tool(name=name, description=DESCRIPTIONS[name],
                       inputSchema=c.TOOLS[name][0].model_json_schema(), annotations=READ_ONLY)
            for name in c.TOOL_NAMES]


def to_result(result):
    """An output model, Refusal or ToolError -> an MCP tool result (JSON text plus structured content)."""
    text = result.model_dump_json()
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)],
                                structuredContent=json.loads(text),
                                isError=isinstance(result, (c.Refusal, c.ToolError)))


def _caller(low):
    """The client's name from the MCP handshake, if the client sent one."""
    try:
        return low.request_context.session.client_params.clientInfo.name
    except Exception:
        return None


def build_server(tools, params):
    mcp = params["mcp"]
    server = FastMCP(mcp["server_name"], instructions=INSTRUCTIONS, host=mcp["http_host"],
                     port=int(mcp["http_port"]), log_level="WARNING")   # no per-request log lines
    low = server._mcp_server   # the library's low-level server; FastMCP's own handlers are replaced below

    @low.list_tools()
    async def _list_tools():
        return tool_list()

    @low.call_tool(validate_input=False)   # our gate validates, so every call reaches the ledger
    async def _call_tool(name, arguments):
        caller = _caller(low)
        result = await anyio.to_thread.run_sync(lambda: tools.call(name, arguments, caller))
        return to_result(result)

    return server


def main():
    args = parse_args(lambda ap: (
        ap.add_argument("--transport", choices=["stdio", "http"], default=None,
                        help="default: params.yaml mcp.transport"),
        ap.add_argument("--check", action="store_true", help="load the data, list the six tools, and exit"),
        ap.add_argument("--host", default=None,
                        help="HTTP address to listen on (default: params.yaml mcp.http_host; 0.0.0.0 in a container)")))
    params = load_params(fixture=args.fixture)
    if args.host:
        params["mcp"]["http_host"] = args.host
    data = EligoData(params)
    ledger = Ledger.from_params(params, data.snapshot_id)
    server = build_server(EligoTools(data, ledger), params)
    mcp = params["mcp"]
    transport = args.transport or mcp["transport"]
    print(f"Eligo MCP server: snapshot {data.snapshot_id}, {len(data.extracted)} extracted trials, "
          f"{len(data.rules)} rules, {len(data.patients)} patient records; ledger {ledger.path}", file=sys.stderr)
    if args.check:
        print("tools: " + ", ".join(t.name for t in tool_list()), file=sys.stderr)
        return
    try:
        if transport == "http":
            print(f"HTTP on http://{mcp['http_host']}:{mcp['http_port']}/mcp (Ctrl+C to stop)", file=sys.stderr)
            server.run(transport="streamable-http")
        else:
            server.run(transport="stdio")
    except KeyboardInterrupt:   # Ctrl+C: stop with one line instead of a traceback
        print("Eligo MCP server stopped", file=sys.stderr)


if __name__ == "__main__":
    main()
