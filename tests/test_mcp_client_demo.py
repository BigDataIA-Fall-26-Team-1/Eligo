"""Test for src/eligo/mcp_client_demo.py: the demo client starts the real server over stdio on the fixture.

This is the end-to-end check: two separate processes talking MCP, and every call found in the ledger.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_demo_client_over_stdio_on_the_fixture():
    for stage in ("flatten", "extract"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT,
                           capture_output=True, text=True)
        assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"
    p = subprocess.run([sys.executable, "src/eligo/mcp_client_demo.py", "--fixture"], cwd=ROOT,
                       capture_output=True, text=True, timeout=180)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    out = p.stdout
    assert "tools listed: get_trial, get_criteria, get_rules, get_patient_summary, match_patient, search_criteria" in out
    assert "9 of 9 calls found by call_id" in out
    assert out.count(" ok ") >= 6
    for code in ("not_found", "invalid_input", "unknown_tool"):
        assert code in out
