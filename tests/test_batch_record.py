"""Tests for src/eligo/batch_record.py with a fake API: no network, no key."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eligo.batch_record import (build_request, entry_from_message, estimate_usd,  # noqa: E402
                                find_missing, spend)
from eligo.llm_client import TOOL_NAME, LLMClient  # noqa: E402

TOOL_INPUT = {"rules": []}


def make_client(tmp_path, cache="cache", mode="replay", api=None):
    (tmp_path / "prompts").mkdir(exist_ok=True)
    (tmp_path / "prompts" / "extract_vT.md").write_text("You extract rules.", encoding="utf-8")
    llm = {"provider": "anthropic", "mode": mode, "prompt_version": "vT", "model": "test-model",
           "effort": "low", "cache_dir": cache, "max_tokens": 512, "max_retries": 0, "request_delay_s": 0}
    return LLMClient(llm, api=api, repo_root=tmp_path)


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        block = SimpleNamespace(type="tool_use", name=TOOL_NAME, input=TOOL_INPUT)
        return SimpleNamespace(content=[block], stop_reason="tool_use",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=10))


def batch_message():
    return {"content": [{"type": "tool_use", "name": TOOL_NAME, "input": TOOL_INPUT}],
            "stop_reason": "tool_use",
            "usage": {"input_tokens": 5, "output_tokens": 10, "cache_creation_input_tokens": 0,
                      "cache_read_input_tokens": 95}}


def test_batch_request_is_the_same_call_as_record_mode(tmp_path):
    api = FakeAPI()
    rec = make_client(tmp_path, cache="rec", mode="record", api=api)
    rec.extract("Age 18 or older", "Inclusion parent")
    sent = api.calls[0]
    params = build_request(rec, "k", "Age 18 or older", "Inclusion parent")["params"]
    assert params["system"][0]["text"] == sent["system"]
    for name in ("model", "max_tokens", "tools", "tool_choice", "output_config", "messages"):
        assert params[name] == sent[name], name


def test_batch_entry_replays_like_a_recorded_one(tmp_path):
    api = FakeAPI()
    rec = make_client(tmp_path, cache="rec", mode="record", api=api)
    recorded = rec.extract("Age 18 or older")
    rep = make_client(tmp_path, cache="wide")
    key = rep.key_for("Age 18 or older")
    entry = entry_from_message(rep, key, "Age 18 or older", None, batch_message(), "msgbatch_test")
    rep.cache_dir.mkdir(parents=True)
    (rep.cache_dir / f"{key}.json").write_text(json.dumps(entry), encoding="utf-8")
    replayed = rep.extract("Age 18 or older")          # raises PromptChangedError if anything differs
    assert replayed.from_cache and replayed.raw_json == recorded.raw_json
    for k in ("key", "prompt_sha256", "schema_sha256", "model_id", "effort", "input", "raw_response"):
        assert entry[k] == recorded.entry[k], k


def test_find_missing_dedupes_and_copies_from_main_cache(tmp_path):
    client = make_client(tmp_path, cache="wide")
    main = tmp_path / "main"
    main.mkdir()
    (main / f"{client.key_for('Known line')}.json").write_text("{}", encoding="utf-8")
    base = {"section": "inclusion", "section_qualifier": None, "kind": "star", "depth": 0, "parent_line_no": None}
    lines = [dict(base, nct_id="NCT1", line_no=1, clean_text="Age 18 or older"),
             dict(base, nct_id="NCT2", line_no=1, clean_text="Age 18 or older"),   # same text: one request
             dict(base, nct_id="NCT3", line_no=1, clean_text="Known line"),        # already paid for
             dict(base, nct_id="NCT4", line_no=1, clean_text="Inclusion", kind="heading")]
    missing, copied = find_missing(lines, client, 0.7, main)
    assert list(missing) == [client.key_for("Age 18 or older")]
    assert copied == 1 and (client.cache_dir / f"{client.key_for('Known line')}.json").exists()


def test_cost_arithmetic():
    price = {"input": 0.05, "output": 0.25, "cache_write_multiplier": 2.0, "cache_read_multiplier": 0.1}
    assert round(estimate_usd(1000, 4000, 130, price), 4) == round(1000 * (4000 * 0.05 + 130 * 0.25) / 1e6, 4)
    tok, usd = spend([{"usage": batch_message()["usage"]}], price)
    assert tok["cache_read_input_tokens"] == 95
    assert usd == round((5 * 0.05 + 95 * 0.05 * 0.1 + 10 * 0.25) / 1e6, 4)
