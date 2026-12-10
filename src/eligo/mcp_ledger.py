"""Part 6, the ledger: one JSON line per MCP call, refusal and error.

The ledger is the only thing the MCP server writes ("read-only on data"). It is append-only: a row is
added at the end of the file and earlier rows are never changed. Each row is an mcp_contracts.LedgerRow.

    call_id                 also returned in the tool's answer, so the agent's token counts can be
                            joined to this row later (the server calls no LLM and counts no tokens)
    response_chars          exact length of the JSON the tool returned
    inline_patient_omitted  true when mcp.ledger_store_inline_patient is false and the call carried an
                            inline patient: the patient is then not written to the ledger

Where it is written:
    normal      params.yaml mcp.ledger_path (default outputs/ledger/mcp_ledger.jsonl, ignored by Git)
    --fixture   <data.fixture_dir>/out/ledger/mcp_ledger.jsonl (tests/fixtures/out/ is ignored by Git)
"""

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from eligo.config import REPO_ROOT
from eligo.mcp_contracts import LedgerRow

OMITTED = "[omitted: mcp.ledger_store_inline_patient is false]"


def ledger_path(params):
    """The ledger file for this run (normal or fixture), as an absolute Path."""
    if params["data"]["use_fixture"]:
        return REPO_ROOT / params["data"]["fixture_dir"] / "out" / "ledger" / "mcp_ledger.jsonl"
    return REPO_ROOT / params["mcp"]["ledger_path"]


def read_rows(path):
    """Every row of a ledger file, as LedgerRow models (for tests and inspection)."""
    path = Path(path)
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [LedgerRow.model_validate_json(line) for line in f if line.strip()]


class Ledger:
    def __init__(self, path, *, server_name, server_version, snapshot_id, store_inline_patient=True):
        self.path = Path(path)
        self.server_name, self.server_version = server_name, server_version
        self.snapshot_id = snapshot_id
        self.store_inline_patient = bool(store_inline_patient)
        self._lock = threading.Lock()

    @classmethod
    def from_params(cls, params, snapshot_id):
        mcp = params["mcp"]
        return cls(ledger_path(params), server_name=mcp["server_name"], server_version=str(mcp["server_version"]),
                   snapshot_id=snapshot_id, store_inline_patient=mcp["ledger_store_inline_patient"])

    @staticmethod
    def new_call_id():
        return uuid.uuid4().hex

    def _arguments(self, arguments):
        """(arguments_json, inline_patient_omitted). Only the inline patient is ever left out."""
        args = dict(arguments or {})
        omitted = False
        if not self.store_inline_patient and args.get("patient") is not None:
            args["patient"] = OMITTED
            omitted = True
        return json.dumps(args, sort_keys=True, default=str, ensure_ascii=False), omitted

    def record(self, *, call_id, tool, arguments, outcome, response_json, latency_ms, caller=None,
               refusal_code=None, error_type=None, n_items=None):
        """Validate one row and append it to the file. Returns the LedgerRow written."""
        if (outcome == "refused") != (refusal_code is not None):
            raise ValueError("refusal_code is required for outcome 'refused' and only for it")
        if (outcome == "error") != (error_type is not None):
            raise ValueError("error_type is required for outcome 'error' and only for it")
        arguments_json, omitted = self._arguments(arguments)
        row = LedgerRow(
            call_id=call_id, ts_utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            tool=tool, caller=caller, arguments_json=arguments_json, inline_patient_omitted=omitted,
            outcome=outcome, refusal_code=refusal_code, error_type=error_type, n_items=n_items,
            response_chars=len(response_json), latency_ms=int(latency_ms), snapshot_id=self.snapshot_id,
            server_name=self.server_name, server_version=self.server_version)
        line = row.model_dump_json() + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8", newline="\n") as f:   # "a": append only
                f.write(line)
                f.flush()
        return row
