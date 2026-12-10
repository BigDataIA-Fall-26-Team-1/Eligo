"""Tests for the MCP ledger (src/eligo/mcp_ledger.py). Every test writes to a temporary folder."""

import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.config import load_params  # noqa: E402
from eligo.mcp_ledger import OMITTED, Ledger, ledger_path, read_rows  # noqa: E402

PATIENT = {"age_years": 60, "sex": "male", "current_conditions": ["Diabetes mellitus type 2 (disorder)"],
           "past_conditions": []}


def _ledger(tmp_path, store_inline_patient=True):
    return Ledger(tmp_path / "ledger" / "mcp_ledger.jsonl", server_name="eligo", server_version="0.1.0",
                  snapshot_id="FIXTURE", store_inline_patient=store_inline_patient)


def _ok(ledger, tool="get_trial", arguments=None, response_json='{"a": 1}'):
    return ledger.record(call_id=ledger.new_call_id(), tool=tool, arguments=arguments or {"nct_id": "NCT07083336"},
                         outcome="ok", response_json=response_json, latency_ms=3, n_items=1)


def test_one_call_adds_exactly_one_row_and_creates_the_folder(tmp_path):
    led = _ledger(tmp_path)
    assert not led.path.parent.exists()
    row = _ok(led)
    rows = read_rows(led.path)
    assert len(rows) == 1 and rows[0] == row
    assert rows[0].snapshot_id == "FIXTURE" and rows[0].server_name == "eligo"


def test_earlier_rows_never_change(tmp_path):
    led = _ledger(tmp_path)
    _ok(led)
    first = led.path.read_bytes()
    _ok(led, tool="get_rules")
    led.record(call_id=led.new_call_id(), tool="get_trial", arguments={"nct_id": "NCT00000000"},
               outcome="refused", refusal_code="not_found", response_json="{}", latency_ms=1)
    after = led.path.read_bytes()
    assert after.startswith(first)
    assert len(read_rows(led.path)) == 3


def test_response_chars_is_the_exact_length(tmp_path):
    led = _ledger(tmp_path)
    body = json.dumps({"text": "Age ≥ 18 years"}, ensure_ascii=False)
    assert _ok(led, response_json=body).response_chars == len(body)


def test_call_ids_are_unique(tmp_path):
    led = _ledger(tmp_path)
    ids = {_ok(led).call_id for _ in range(50)}
    assert len(ids) == 50


def test_inline_patient_stored_when_setting_is_true(tmp_path):
    row = _ok(_ledger(tmp_path, True), "match_patient", {"patient": PATIENT, "nct_id": "NCT07083336"})
    assert json.loads(row.arguments_json)["patient"] == PATIENT
    assert row.inline_patient_omitted is False


def test_inline_patient_omitted_when_setting_is_false(tmp_path):
    led = _ledger(tmp_path, False)
    row = _ok(led, "match_patient", {"patient": PATIENT, "nct_id": "NCT07083336"})
    args = json.loads(row.arguments_json)
    assert args["patient"] == OMITTED and args["nct_id"] == "NCT07083336"
    assert row.inline_patient_omitted is True
    assert "Diabetes" not in led.path.read_text(encoding="utf-8")
    by_id = _ok(led, "match_patient", {"patient_id": "75d6a35c", "patient": None})
    assert by_id.inline_patient_omitted is False and json.loads(by_id.arguments_json)["patient_id"] == "75d6a35c"


def test_refusal_and_error_rows(tmp_path):
    led = _ledger(tmp_path)
    r = led.record(call_id=led.new_call_id(), tool="delete_everything", arguments={}, outcome="refused",
                   refusal_code="unknown_tool", response_json="{}", latency_ms=0)
    e = led.record(call_id=led.new_call_id(), tool="get_trial", arguments={}, outcome="error",
                   error_type="FileNotFoundError", response_json="{}", latency_ms=0)
    assert (r.outcome, r.refusal_code, r.tool) == ("refused", "unknown_tool", "delete_everything")
    assert (e.outcome, e.error_type) == ("error", "FileNotFoundError")
    with pytest.raises(ValueError):
        led.record(call_id="x", tool="get_trial", arguments={}, outcome="ok", refusal_code="not_found",
                   response_json="{}", latency_ms=0)
    with pytest.raises(ValueError):
        led.record(call_id="x", tool="get_trial", arguments={}, outcome="refused", response_json="{}", latency_ms=0)


def test_simultaneous_calls_give_whole_rows(tmp_path):
    led = _ledger(tmp_path)
    threads = [threading.Thread(target=_ok, args=(led,)) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(read_rows(led.path)) == 20


def test_ledger_paths_for_normal_and_fixture_mode():
    normal = ledger_path(load_params(fixture=False))
    fixture = ledger_path(load_params(fixture=True))
    assert normal == ROOT / load_params()["mcp"]["ledger_path"]
    assert (ROOT / "tests" / "fixtures" / "out") in fixture.parents


def test_git_ignores_both_ledger_paths():
    for p in (ledger_path(load_params(fixture=False)), ledger_path(load_params(fixture=True))):
        rel = p.relative_to(ROOT).as_posix()
        done = subprocess.run(["git", "check-ignore", "-q", rel], cwd=ROOT)
        assert done.returncode == 0, f"{rel} is not ignored by .gitignore"
