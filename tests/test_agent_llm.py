"""Tests for the agent's record/replay LLM client (src/eligo/agent_llm.py), with a fake API.

Nothing here calls the real API or needs a key: record mode uses a fake messages.create, and every
cache is a temporary folder.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.agent_contracts import AgentDraft  # noqa: E402
from eligo.agent_llm import TOOL_NAME, AgentLLM, CacheMissError, PromptChangedError  # noqa: E402
from eligo.config import load_params  # noqa: E402

DRAFT = {"answer": "Line 6 failed.", "citations": [{"nct_id": "NCT00000001", "line_no": 6, "quote": "heart failure"}],
         "declined": False, "decline_reason": None}
MESSAGES = [{"role": "user", "content": "<question>\nWhy?\n</question>"}]


def response(draft=DRAFT, stop_reason="tool_use"):
    content = [SimpleNamespace(type="tool_use", id="toolu_1", name=TOOL_NAME, input=draft)] if draft else \
        [SimpleNamespace(type="text", text="cut off")]
    usage = SimpleNamespace(input_tokens=1234, output_tokens=56, cache_creation_input_tokens=0,
                            cache_read_input_tokens=0)
    return SimpleNamespace(id="msg_1", model="claude-haiku-5-5", content=content, stop_reason=stop_reason, usage=usage)


class FakeAPI:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def settings(tmp_path, **over):
    return {**load_params()["agent"], "cache_dir": str(tmp_path / "cache"), "request_delay_s": 0, **over}


def test_record_then_replay_without_an_api(tmp_path):
    api = FakeAPI(response())
    rec = AgentLLM(settings(tmp_path), mode="record", api=api)
    r1 = rec.complete(MESSAGES)
    assert not r1.from_cache and json.loads(r1.raw_json) == DRAFT
    assert r1.usage == {"input_tokens": 1234, "output_tokens": 56, "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0}
    assert r1.content == [{"type": "tool_use", "id": "toolu_1", "name": TOOL_NAME, "input": DRAFT}]
    r2 = AgentLLM(settings(tmp_path)).complete(MESSAGES)   # replay, no api at all
    assert r2.from_cache and (r2.raw_json, r2.content, r2.usage, r2.key) == (r1.raw_json, r1.content, r1.usage, r1.key)
    assert r2.stop_reason == "tool_use" and r2.model_id == "claude-haiku-5-5"
    assert len(api.requests) == 1


def test_the_request_is_forced_and_has_no_sampling_parameters(tmp_path):
    api = FakeAPI(response())
    AgentLLM(settings(tmp_path), mode="record", api=api).complete(MESSAGES)
    req = api.requests[0]
    assert set(req) == {"model", "max_tokens", "system", "tools", "tool_choice", "output_config", "messages"}
    assert req["model"] == "claude-haiku-5-5" and req["output_config"] == {"effort": "low"}
    assert req["tool_choice"] == {"type": "tool", "name": TOOL_NAME, "disable_parallel_tool_use": True}
    assert req["tools"][0]["input_schema"] == AgentDraft.model_json_schema(mode="validation")
    version = load_params()["agent"]["prompt_version"]
    assert req["system"] == (ROOT / "prompts" / f"agent_{version}.md").read_text(encoding="utf-8")
    assert req["messages"] == MESSAGES


def test_replay_miss_raises_and_calls_nothing(tmp_path):
    api = FakeAPI()
    with pytest.raises(CacheMissError, match="--record"):
        AgentLLM(settings(tmp_path), api=api).complete(MESSAGES)
    assert api.requests == [] and not (tmp_path / "cache").exists()


def test_record_never_calls_twice_or_overwrites(tmp_path):
    api = FakeAPI(response(), response({**DRAFT, "answer": "different"}))
    llm = AgentLLM(settings(tmp_path), mode="record", api=api)
    first = llm.complete(MESSAGES)
    second = llm.complete(MESSAGES)
    assert second.from_cache and second.raw_json == first.raw_json and len(api.requests) == 1
    assert len(list((tmp_path / "cache").glob("*.json"))) == 1


def test_key_depends_on_version_messages_and_prompt(tmp_path):
    llm = AgentLLM(settings(tmp_path))
    k = llm.key_for(llm.request(MESSAGES))
    assert k == AgentLLM(settings(tmp_path)).key_for(llm.request(MESSAGES))
    assert k != llm.key_for(llm.request([{"role": "user", "content": "other"}]))
    other = AgentLLM(settings(tmp_path))
    other.prompt_text += " changed"
    assert k != other.key_for(other.request(MESSAGES))
    with pytest.raises(FileNotFoundError):   # a new version needs its own prompt file
        AgentLLM(settings(tmp_path, prompt_version="v999"))


def test_an_edited_entry_is_refused(tmp_path):
    rec = AgentLLM(settings(tmp_path), mode="record", api=FakeAPI(response()))
    key = rec.complete(MESSAGES).key
    path = tmp_path / "cache" / f"{key}.json"
    entry = json.loads(path.read_text())
    entry["request"]["messages"][0]["content"] = "edited"
    path.chmod(0o644)
    path.write_text(json.dumps(entry))
    with pytest.raises(PromptChangedError):
        AgentLLM(settings(tmp_path)).complete(MESSAGES)


def test_a_cut_off_answer_has_no_raw_json(tmp_path):
    r = AgentLLM(settings(tmp_path), mode="record", api=FakeAPI(response(None, "max_tokens"))).complete(MESSAGES)
    assert r.raw_json is None and r.stop_reason == "max_tokens"
    assert r.content == [{"type": "text", "text": "cut off"}]


def test_bad_settings_are_refused(tmp_path):
    with pytest.raises(ValueError):
        AgentLLM(settings(tmp_path, provider="other"))
    with pytest.raises(ValueError):
        AgentLLM(settings(tmp_path), mode="live")
