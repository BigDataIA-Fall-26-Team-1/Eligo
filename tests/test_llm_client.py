"""Tests for the record/replay client (src/eligo/llm_client.py) and prompt v1.

No network and no API key: a fake API object stands in for the Anthropic client,
and every test uses its own temporary cache.
"""

import json
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.contract import Accepted, validate_output  # noqa: E402
from eligo.flatten import extract_study  # noqa: E402
from eligo.llm_client import (TOOL_NAME, CacheMissError, LLMClient, PromptChangedError,  # noqa: E402
                              cache_key)

PROMPT = ROOT / "prompts" / "extract_v1.md"
FIXTURE_PAGE = ROOT / "tests" / "fixtures" / "raw" / "FIXTURE" / "page_0001.json"

# An invented line and a contract-valid answer for it (not a fixture line).
LINE = "Aged 30 to 70 years"
ANSWER = {"rules": [
    {"field": "age", "op": "gte", "value": 30, "unit": "years", "source_span": LINE, "confidence": 0.9},
    {"field": "age", "op": "lte", "value": 70, "unit": "years", "source_span": LINE, "confidence": 0.9}],
    "decline": None}


class FakeAPI:
    """Records every messages.create call and answers with one tool_use block."""

    def __init__(self, answer=ANSWER):
        self.calls = []
        self.messages = self
        self.answer = answer

    def create(self, **kwargs):
        self.calls.append(kwargs)
        block = SimpleNamespace(type="tool_use", name=TOOL_NAME, input=self.answer)
        return SimpleNamespace(content=[block], stop_reason="tool_use",
                               usage=SimpleNamespace(input_tokens=1200, output_tokens=80))


@pytest.fixture
def root(tmp_path):
    """A throwaway repo root holding a copy of the real prompt and an empty cache."""
    (tmp_path / "prompts").mkdir()
    shutil.copy(PROMPT, tmp_path / "prompts" / PROMPT.name)
    return tmp_path


def _llm(**over):
    llm = {"provider": "anthropic", "model": "claude-haiku-5-5", "prompt_version": "v1", "effort": "low",
           "max_tokens": 4096, "max_retries": 5, "request_delay_s": 0, "cache_dir": "cache", "mode": "replay"}
    llm.update(over)
    return llm


def test_cache_hit_calls_the_api_once_and_replays_without_it(root):
    api = FakeAPI()
    rec = LLMClient(_llm(), mode="record", api=api, repo_root=root)
    first = rec.extract(LINE)
    assert not first.from_cache and len(api.calls) == 1
    call = api.calls[0]
    assert call["tool_choice"] == {"type": "tool", "name": TOOL_NAME, "disable_parallel_tool_use": True}
    assert call["output_config"] == {"effort": "low"} and call["model"] == "claude-haiku-5-5"
    assert "temperature" not in call and "<line>Aged 30 to 70 years</line>" in call["messages"][0]["content"]

    path = root / "cache" / f"{first.key}.json"
    before = path.read_bytes()
    second = rec.extract(LINE)
    assert second.from_cache and len(api.calls) == 1

    replay = LLMClient(_llm(), repo_root=root)       # params mode: replay; no API object at all
    third = replay.extract(LINE)
    assert third.from_cache and third.raw_json == first.raw_json
    assert path.read_bytes() == before
    entry = json.loads(before)
    assert entry["usage"] == {"input_tokens": 1200, "output_tokens": 80}
    assert entry["stop_reason"] == "tool_use" and isinstance(entry["latency_ms"], int)


def test_replay_miss_raises_with_key_and_text(root):
    client = LLMClient(_llm(), repo_root=root)
    with pytest.raises(CacheMissError) as exc:
        client.extract(LINE, parent_text="Any of the following:")
    msg = str(exc.value)
    assert client.key_for(LINE, "Any of the following:") in msg and LINE in msg


BASE = ("v1", "claude-haiku-5-5", "low", LINE, None)


@pytest.mark.parametrize("position,changed", [
    (0, "v2"), (1, "claude-sonnet-5-5"), (2, "medium"), (3, "Aged 30 to 71 years"), (4, "Parent line"), (4, "")])
def test_key_changes_when_any_input_changes(position, changed):
    args = list(BASE)
    args[position] = changed
    assert cache_key(*args) != cache_key(*BASE)
    assert cache_key(*BASE) == cache_key(*BASE)


def test_prompt_hash_mismatch_raises(root):
    LLMClient(_llm(), mode="record", api=FakeAPI(), repo_root=root).extract(LINE)
    prompt = root / "prompts" / PROMPT.name
    prompt.write_text(prompt.read_text() + "\nOne more instruction.\n")
    with pytest.raises(PromptChangedError, match="prompt_sha256"):
        LLMClient(_llm(), repo_root=root).extract(LINE)


def test_recorded_response_passes_the_contract(root):
    result = LLMClient(_llm(), mode="record", api=FakeAPI(), repo_root=root).extract(LINE)
    outcome = validate_output(result.raw_json, LINE)
    assert isinstance(outcome, Accepted) and [r.value_years for r in outcome.rules] == [30.0, 70.0]


def test_prompt_examples_pass_the_contract_and_are_not_fixture_lines():
    text = PROMPT.read_text()
    examples = re.findall(r"^Line: (.*)\n^Output: (.*)$", text, re.M)
    assert len(examples) >= 7
    for line, output in examples:
        assert isinstance(validate_output(output, line), Accepted), line
    fixture_lines = set()
    for i, study in enumerate(json.loads(FIXTURE_PAGE.read_text())["studies"]):
        fixture_lines |= {r["clean_text"].lower() for r in extract_study(study, "F", "p", i)[3] if r["clean_text"]}
    for line, _ in examples:
        assert not any(line.lower() in f for f in fixture_lines), f"example copies a fixture line: {line}"


def test_record_leaves_exactly_one_entry_and_no_temp_files(root):
    result = LLMClient(_llm(), mode="record", api=FakeAPI(), repo_root=root).extract(LINE)
    assert sorted(p.name for p in (root / "cache").iterdir()) == [f"{result.key}.json"]


def test_atomic_write_never_overwrites(tmp_path):
    from eligo.llm_client import _write_new
    target = tmp_path / "abc.json"
    _write_new(target, '{"first": true}\n')
    with pytest.raises(FileExistsError):
        _write_new(target, '{"second": true}\n')
    assert target.read_text() == '{"first": true}\n'
    assert [p.name for p in tmp_path.iterdir()] == ["abc.json"]
