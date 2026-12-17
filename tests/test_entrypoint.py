"""Part 9: docker/entrypoint.sh copies every new ledger row to the container's output.

The run test needs a POSIX shell with tail and sed, so it runs on Linux (CI and inside the images) and is skipped on
Windows. The file checks run everywhere.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "docker" / "entrypoint.sh"


def test_script_has_unix_line_endings_and_a_shebang():
    raw = SCRIPT.read_bytes()
    assert raw.startswith(b"#!/bin/sh\n"), "the first line must be #!/bin/sh"
    assert b"\r\n" not in raw, "Windows line endings stop the script from running in a Linux container"


def test_script_hands_over_to_the_server_with_exec():
    assert 'exec "$@"' in SCRIPT.read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform == "win32" or not all(shutil.which(t) for t in ("sh", "tail", "sed")),
                    reason="needs a POSIX shell with tail and sed (Linux)")
def test_new_ledger_and_decision_rows_reach_stdout_with_their_file_name(tmp_path):
    ledger_dir = tmp_path / "ledger"
    writer = ("import time, pathlib; d = pathlib.Path(r'%s'); time.sleep(0.5); "
              "open(d / 'mcp_ledger.jsonl', 'a').write('{\"call_id\": \"c1\"}\\n'); "
              "open(d / 'agent_ledger.jsonl', 'a').write('{\"run_id\": \"r1\"}\\n'); "
              "open(d / 'decisions.jsonl', 'a').write('{\"decision_id\": \"d1\"}\\n'); time.sleep(1.0)") % ledger_dir
    env = dict(os.environ, ELIGO_LEDGER_DIR=str(ledger_dir))
    proc = subprocess.Popen(["sh", str(SCRIPT), sys.executable, "-c", writer], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, env=env, start_new_session=True)
    try:
        assert proc.wait(timeout=20) == 0
        time.sleep(0.3)
    finally:
        os.killpg(proc.pid, signal.SIGTERM)  # stop the background tail and sed processes
    out = proc.stdout.read().decode()
    assert '[mcp_ledger] {"call_id": "c1"}' in out
    assert '[agent_ledger] {"run_id": "r1"}' in out
    assert '[decisions] {"decision_id": "d1"}' in out
    assert (ledger_dir / "mcp_ledger.jsonl").read_text() == '{"call_id": "c1"}\n'  # the file itself is unchanged
