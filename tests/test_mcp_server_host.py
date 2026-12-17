"""Part 9: mcp_server.py --host lets the server listen on 0.0.0.0 inside a container.

params.yaml keeps mcp.http_host 127.0.0.1 for laptops; the flag overrides it for one run. The test starts the server
over HTTP on the fixture with --host 0.0.0.0 and sends an MCP initialize request carrying another container's host
name, as the API or a client container would.
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_help_lists_the_host_flag():
    p = subprocess.run([sys.executable, "src/eligo/mcp_server.py", "--help"], cwd=ROOT, capture_output=True,
                       text=True, timeout=60)
    assert p.returncode == 0 and "--host" in p.stdout


def _port_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


@pytest.fixture(scope="module")
def fixture_tables():
    for stage in ("flatten", "extract", "match"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT, capture_output=True,
                           text=True, timeout=300)
        assert p.returncode == 0, p.stderr


def test_http_server_on_all_addresses_answers_another_host_name(fixture_tables):
    import yaml
    port = int(yaml.safe_load((ROOT / "params.yaml").read_text())["mcp"]["http_port"])
    if not _port_free(port):
        pytest.skip(f"port {port} is in use (an MCP server is already running)")
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    proc = subprocess.Popen([sys.executable, "src/eligo/mcp_server.py", "--fixture", "--transport", "http",
                             "--host", "0.0.0.0"], cwd=ROOT, stderr=subprocess.PIPE, text=True, env=env)
    try:
        line = ""
        deadline = time.time() + 60
        while time.time() < deadline and "HTTP on" not in line:
            line = proc.stderr.readline()
        assert f"HTTP on http://0.0.0.0:{port}/mcp" in line
        body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "host-test", "version": "0"}}}
        headers = {"Accept": "application/json, text/event-stream", "Host": f"eligo-mcp:{port}"}
        r = None
        for _ in range(30):
            try:
                r = httpx.post(f"http://127.0.0.1:{port}/mcp", json=body, headers=headers, timeout=5)
                break
            except httpx.TransportError:
                time.sleep(0.5)
        assert r is not None and r.status_code == 200, (r.status_code if r else None, r.text if r else None)
        assert '"serverInfo"' in r.text and '"eligo"' in r.text
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
