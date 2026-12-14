"""Part 7: the record/replay LLM client for the agent (the explain and repair calls).

One call sends the conversation so far and returns the model's AgentDraft through one forced tool call,
record_agent_draft. Every response is stored once in outputs/cache_agent/<key>.json (committed to Git)
and replayed from there afterwards, so the agent is reproducible with no API key.

    key = SHA-256 of [agent.prompt_version, model id, the full messages.create request]

The request is everything sent to the API: model, max_tokens, system prompt (prompts/agent_<version>.md),
the tool and its schema (agent_contracts.AgentDraft), tool_choice, output_config and messages. Tool
outputs reach the messages without call_id (agent.strip_call_ids), so the same question over the same
data gives the same key on every run.

Modes:
    replay (default)  never calls the API and needs no key; a cache miss raises CacheMissError.
    record            calls the API only on a cache miss and never overwrites an entry; reads
                      ANTHROPIC_API_KEY from .env. Only with an explicit --record flag.

A changed prompt, schema or message is a different request, so it is a cache miss, not a stale replay.
A cached entry whose stored request differs from the current one (a hash collision or a hand-edited
file) raises PromptChangedError.

Settings follow extraction (params.yaml agent): claude-haiku-5-5, effort low, no sampling parameters.
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from eligo.agent import ModelReply, canonical
from eligo.agent_contracts import AgentDraft
from eligo.llm_client import CacheMissError, PromptChangedError, _sha256, _write_new

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_NAME = "record_agent_draft"
TOOL_DESCRIPTION = ("Record the explanation for the coordinator, with a citation for every quoted criterion, "
                    "or a decline. Call exactly once.")
MODES = ("replay", "record")
USAGE_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")

__all__ = ["AgentLLM", "CacheMissError", "PromptChangedError", "TOOL_NAME", "tool_definition"]


def tool_definition():
    return {"name": TOOL_NAME, "description": TOOL_DESCRIPTION,
            "input_schema": AgentDraft.model_json_schema(mode="validation")}


def _block(b):
    """One response content block as a plain dict that can be sent back in the repair turn."""
    if b.type == "text":
        return {"type": "text", "text": b.text}
    if b.type == "tool_use":
        return {"type": "tool_use", "id": b.id, "name": b.name, "input": b.input}
    return b.model_dump(mode="json", exclude_none=True)


class AgentLLM:
    def __init__(self, agent, mode=None, api=None, repo_root=REPO_ROOT):
        """agent: the `agent` block of params.yaml. mode overrides agent["mode"] (the --record flag).
        api: an object with messages.create(...); tests inject a fake. When None, record mode builds
        the real Anthropic client on first use."""
        if agent["provider"] != "anthropic":
            raise ValueError(f"unsupported LLM provider {agent['provider']!r}")
        self.mode = mode or agent["mode"]
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, not {self.mode!r}")
        self.agent = agent
        self.repo_root = Path(repo_root)
        self.prompt_version = agent["prompt_version"]
        self.model_id = agent["model"]
        self.cache_dir = self.repo_root / agent["cache_dir"]
        prompt_bytes = (self.repo_root / "prompts" / f"agent_{self.prompt_version}.md").read_bytes()
        self.prompt_text = prompt_bytes.decode("utf-8")
        self.prompt_sha256 = _sha256(prompt_bytes)
        self._api = api

    def request(self, messages):
        """The full messages.create arguments for this conversation."""
        return {"model": self.model_id, "max_tokens": int(self.agent["max_tokens"]), "system": self.prompt_text,
                "tools": [tool_definition()],
                "tool_choice": {"type": "tool", "name": TOOL_NAME, "disable_parallel_tool_use": True},
                "output_config": {"effort": self.agent["effort"]}, "messages": messages}

    def key_for(self, request):
        return _sha256(canonical([self.prompt_version, self.model_id, request]))

    def complete(self, messages):
        request = self.request(messages)
        key = self.key_for(request)
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            entry = json.loads(path.read_text(encoding="utf-8"))
            if canonical(entry.get("request")) != canonical(request):
                raise PromptChangedError(f"cache entry {key} holds a different request than the one sent now; "
                                         f"the file was edited or the key collided")
            return self._reply(entry, from_cache=True)
        if self.mode == "replay":
            raise CacheMissError(f"no cached agent response for key {key}; record it with --record (if "
                                 f"prompts/agent_{self.prompt_version}.md or AgentDraft changed, bump "
                                 f"agent.prompt_version first)")
        entry = self._record(key, request)
        _write_new(path, json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
        return self._reply(entry, from_cache=False)

    @staticmethod
    def _reply(entry, from_cache):
        r = entry["response"]
        return ModelReply(raw_json=entry["raw_response"], content=r["content"], usage=r["usage"], key=entry["key"],
                          from_cache=from_cache, stop_reason=r["stop_reason"], model_id=entry["model_id"])

    def _record(self, key, request):
        api = self._api or self._real_api()
        t0 = time.perf_counter()
        resp = api.messages.create(**request)
        latency_ms = round((time.perf_counter() - t0) * 1000)
        block = next((b for b in resp.content if b.type == "tool_use" and b.name == TOOL_NAME), None)
        raw = (json.dumps(block.input, ensure_ascii=False)
               if block is not None and resp.stop_reason == "tool_use" else None)
        usage = {f: getattr(resp.usage, f, None) for f in USAGE_FIELDS}
        entry = {
            "key": key,
            "prompt_version": self.prompt_version,
            "prompt_sha256": self.prompt_sha256,
            "model_id": self.model_id,
            "request": request,
            "raw_response": raw,
            "response": {"id": getattr(resp, "id", None), "model": getattr(resp, "model", None),
                         "content": [_block(b) for b in resp.content], "stop_reason": resp.stop_reason,
                         "usage": usage},
            "latency_ms": latency_ms,
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        time.sleep(float(self.agent["request_delay_s"]))
        return entry

    def _real_api(self):
        """Only record mode gets here. Reads ANTHROPIC_API_KEY from .env; the SDK retries 408, 409, 429,
        5xx and connection errors with exponential backoff."""
        import anthropic
        from dotenv import load_dotenv
        load_dotenv(self.repo_root / ".env")
        self._api = anthropic.Anthropic(max_retries=int(self.agent["max_retries"]))
        return self._api
