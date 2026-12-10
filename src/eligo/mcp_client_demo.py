"""Part 6: a small MCP client that tries the Eligo MCP server the way an agent would.

It connects over stdio (it starts src/eligo/mcp_server.py itself) or over HTTP (to a server you started),
lists the tools, calls each of the six once plus three calls that must be refused, and then reads the
ledger rows of exactly those calls (matched by call_id). It writes nothing; only the server writes, to
the ledger.

Usage (from the repo root):
    python src/eligo/mcp_client_demo.py --fixture                    # stdio, fixture data
    python src/eligo/mcp_client_demo.py                              # stdio, real data
    python src/eligo/mcp_server.py --transport http                  # (in a second window) start the server
    python src/eligo/mcp_client_demo.py --transport http             # HTTP, real data
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import anyio  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamablehttp_client  # noqa: E402

from eligo.config import load_params, parse_args  # noqa: E402
from eligo.mcp_ledger import ledger_path, read_rows  # noqa: E402

# A trial and a living patient that exist in each data set (the real pair is demo pair 3 of Parts 4 and 5).
EXAMPLES = {
    False: {"nct_id": "NCT07083336", "patient_id": "75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8"},
    True: {"nct_id": "NCT00052104", "patient_id": "08917fa9-c6ca-7569-27d5-b655cb688998"},
}


def demo_calls(nct_id, patient_id):
    return [
        ("get_trial", {"nct_id": nct_id}),
        ("get_criteria", {"nct_id": nct_id, "limit": 3}),
        ("get_rules", {"nct_id": nct_id}),
        ("get_patient_summary", {"patient_id": patient_id}),
        ("match_patient", {"patient_id": patient_id, "nct_id": nct_id}),
        ("search_criteria", {"query": "years", "limit": 3}),
        ("get_trial", {"nct_id": "NCT99999999"}),                       # must be refused: not_found
        ("get_criteria", {"nct_id": nct_id, "limit": 9999}),            # must be refused: invalid_input
        ("delete_everything", {}),                                      # must be refused: unknown_tool
    ]


def summary_line(name, result):
    s = result.structuredContent or {}
    if result.isError:
        return f"{name:20} REFUSED/ERROR {s.get('code') or s.get('error_type')}: {s.get('message', '')[:70]}"
    if name == "match_patient" and s.get("trials"):
        t = s["trials"][0]
        return f"{name:20} ok  {t['nct_id']} {t['rollup']} | {t['evidence']}"
    return f"{name:20} ok  {len(result.content[0].text)} chars"


async def run(session, calls):
    await session.initialize()
    tools = (await session.list_tools()).tools
    print("tools listed:", ", ".join(t.name for t in tools))
    call_ids = []
    for name, args in calls:
        r = await session.call_tool(name, args)
        call_ids.append((r.structuredContent or {}).get("call_id"))
        print(summary_line(name, r))
    return call_ids


async def main_async(args, params):
    calls = demo_calls(**EXAMPLES[params["data"]["use_fixture"]])
    if args.transport == "http":
        mcp = params["mcp"]
        url = f"http://{mcp['http_host']}:{mcp['http_port']}/mcp"
        print("connecting over HTTP to", url)
        async with streamablehttp_client(url) as (read, write, _):
            async with ClientSession(read, write) as session:
                return await run(session, calls)
    server_args = [str(REPO_ROOT / "src" / "eligo" / "mcp_server.py")] + (["--fixture"] if args.fixture else [])
    print("starting the server over stdio:", Path(sys.executable).name, *[Path(a).name for a in server_args])
    server = StdioServerParameters(command=sys.executable, args=server_args, cwd=str(REPO_ROOT))
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            return await run(session, calls)


def main():
    args = parse_args(lambda ap: ap.add_argument("--transport", choices=["stdio", "http"], default="stdio"))
    params = load_params(fixture=args.fixture)
    call_ids = anyio.run(main_async, args, params)
    path = ledger_path(params)
    mine = {row.call_id: row for row in read_rows(path)}
    rows = [mine[i] for i in call_ids if i in mine]
    print(f"\nledger {path}: {len(rows)} of {len(call_ids)} calls found by call_id")
    for row in rows:
        print(f"  {row.tool:20} {row.outcome:8} {str(row.refusal_code or ''):14} chars={row.response_chars:6} "
              f"ms={row.latency_ms:5} caller={row.caller}")
    if len(rows) != len(call_ids):
        sys.exit("some calls are missing from the ledger")


if __name__ == "__main__":
    main()
