"""Part 7: the agent's MCP clients. The agent reads data only through the six MCP tools (Part 6).

Both clients speak the real MCP protocol to the real server (mcp_server.build_server), so every call
passes the gate in mcp_tools.EligoTools and writes one row to the MCP ledger. Each is an async context
manager with one method, call(tool, arguments) -> dict: the tool's structured content (the output model,
a Refusal or a ToolError, as mcp_contracts defines them).

    InProcessMCP   the server runs in this process, connected by in-memory streams
                   (mcp.shared.memory); what explain() uses, and what the tests use
    StdioMCP       the server runs as a subprocess (python src/eligo/mcp_server.py) over stdio,
                   the way an outside MCP client would connect

The client introduces itself to the server as "eligo-agent", so the MCP ledger's caller column tells
agent calls apart from other clients.
"""

import json
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from eligo.config import load_params
from eligo.mcp_server import build_server
from eligo.mcp_tools import EligoTools

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIENT_NAME = "eligo-agent"


def _structured(result):
    """A CallToolResult -> the structured content dict (the JSON text if a server sent none)."""
    if result.structuredContent is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


class _Client:
    def __init__(self):
        self._stack = None
        self.session = None

    async def call(self, tool, arguments):
        return _structured(await self.session.call_tool(tool, arguments))

    async def __aexit__(self, *exc):
        await self._stack.aclose()
        self.session = None


class InProcessMCP(_Client):
    def __init__(self, fixture=False, params=None, tools=None):
        """tools: an EligoTools (tests pass one with a temporary ledger); default EligoTools.from_params."""
        super().__init__()
        self.params = params or load_params(fixture=fixture)
        self.tools = tools or EligoTools.from_params(fixture=self.params["data"]["use_fixture"])

    async def __aenter__(self):
        server = build_server(self.tools, self.params)
        self._stack = AsyncExitStack()
        self.session = await self._stack.enter_async_context(create_connected_server_and_client_session(
            server._mcp_server, client_info=types.Implementation(name=CLIENT_NAME, version="1")))
        return self


class StdioMCP(_Client):
    def __init__(self, fixture=False):
        super().__init__()
        self.fixture = fixture

    async def __aenter__(self):
        args = [str(REPO_ROOT / "src" / "eligo" / "mcp_server.py")] + (["--fixture"] if self.fixture else [])
        self._stack = AsyncExitStack()
        read, write = await self._stack.enter_async_context(
            stdio_client(StdioServerParameters(command=sys.executable, args=args, cwd=str(REPO_ROOT))))
        self.session = await self._stack.enter_async_context(
            ClientSession(read, write, client_info=types.Implementation(name=CLIENT_NAME, version="1")))
        await self.session.initialize()
        return self
