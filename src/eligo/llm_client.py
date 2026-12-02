"""Part 4, step 2: the record/replay LLM client for rule extraction.

One call turns one criteria line into the JSON that contract.validate_output checks.
Every response is stored once in outputs/cache/<key>.json (committed to Git) and
replayed from there afterwards, so extraction is reproducible with no API key.

    key = SHA-256 of [prompt_version, model_id, effort, clean_text, parent_text]

Modes:
    replay (default)  never calls the API and needs no key; a cache miss raises CacheMissError.
    record            calls the API only on a cache miss and never overwrites an entry.

A cached entry is replayed only if the prompt file, the tool schema (from
contract.LineOutput) and the user message are byte-identical to what was recorded;
otherwise PromptChangedError says to bump prompt_version. The model sees the line's
clean_text and, for nested lines, the parent line's clean_text. It never sees the
section: polarity is applied later, from the line's section.

Usage (the extraction step will wrap this):
    client = LLMClient(load_params()["llm"])              # replay
    result = client.extract(clean_text, parent_text)
    outcome = validate_output(result.raw_json, clean_text)
"""

import hashlib
import json
import os
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from eligo.contract import LineOutput

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_NAME = "record_line_output"
TOOL_DESCRIPTION = ("Record the typed rules for one eligibility-criteria line, or one decline. "
                    "Call exactly once.")
MODES = ("replay", "record")


class CacheMissError(LookupError):
    """Replay mode found no cached response for this input."""


class PromptChangedError(RuntimeError):
    """A cached entry was recorded with a different prompt, schema or user message."""


@dataclass(frozen=True)
class Result:
    key: str
    raw_json: str | None   # the tool input as JSON; None if the model refused or was cut off
    entry: dict
    from_cache: bool


def _sha256(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def _write_new(path, text):
    """Atomic and never-overwrite: write a temp file in the same directory, then hard-link it to
    `path`. os.link fails with FileExistsError if `path` exists (os.replace would overwrite), so a
    reader never sees a half-written entry and an existing entry is never replaced. A crash leaves
    at most a .tmp-*.part file, which replay ignores and .gitignore hides."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)


def cache_key(prompt_version, model_id, effort, clean_text, parent_text):
    """A JSON list keeps None and "" distinct and cannot collide on a delimiter."""
    payload = json.dumps([prompt_version, model_id, effort, clean_text, parent_text],
                         ensure_ascii=False, separators=(",", ":"))
    return _sha256(payload)


def build_user_message(clean_text, parent_text=None):
    parts = []
    if parent_text is not None:
        parts.append(f"<parent_line>{parent_text}</parent_line>")
    parts.append(f"<line>{clean_text}</line>")
    return "\n".join(parts)


def tool_definition():
    return {"name": TOOL_NAME, "description": TOOL_DESCRIPTION,
            "input_schema": LineOutput.model_json_schema(mode="validation")}


def schema_sha256():
    return _sha256(json.dumps(tool_definition(), sort_keys=True, separators=(",", ":")))


class LLMClient:
    def __init__(self, llm, mode=None, api=None, repo_root=REPO_ROOT):
        """llm: the `llm` block of params.yaml. mode overrides llm["mode"] (the --record flag).
        api: an object with messages.create(...); tests inject a fake. When None, record mode
        builds the real Anthropic client on first use."""
        if llm["provider"] != "anthropic":
            raise ValueError(f"unsupported LLM provider {llm['provider']!r}")
        self.mode = mode or llm["mode"]
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, not {self.mode!r}")
        self.llm = llm
        self.repo_root = Path(repo_root)
        self.prompt_version = llm["prompt_version"]
        self.model_id = llm["model"]
        self.effort = llm["effort"]
        self.cache_dir = self.repo_root / llm["cache_dir"]
        prompt_bytes = (self.repo_root / "prompts" / f"extract_{self.prompt_version}.md").read_bytes()
        self.prompt_text = prompt_bytes.decode("utf-8")
        self.prompt_sha256 = _sha256(prompt_bytes)
        self.schema_sha256 = schema_sha256()
        self._api = api

    def key_for(self, clean_text, parent_text=None):
        return cache_key(self.prompt_version, self.model_id, self.effort, clean_text, parent_text)

    def extract(self, clean_text, parent_text=None):
        user_message = build_user_message(clean_text, parent_text)
        key = self.key_for(clean_text, parent_text)
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            entry = json.loads(path.read_text(encoding="utf-8"))
            self._check(entry, key, user_message)
            return Result(key, entry["raw_response"], entry, from_cache=True)
        if self.mode == "replay":
            raise CacheMissError(f"no cached response for key {key} (clean_text {clean_text!r}, "
                                 f"parent_text {parent_text!r}); record it with --record")
        entry = self._record(key, clean_text, parent_text, user_message)
        _write_new(path, json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
        return Result(key, entry["raw_response"], entry, from_cache=False)

    def _check(self, entry, key, user_message):
        checks = [
            ("key", entry.get("key"), key),
            ("prompt_sha256", entry.get("prompt_sha256"), self.prompt_sha256),
            ("schema_sha256", entry.get("schema_sha256"), self.schema_sha256),
            ("user_message", (entry.get("input") or {}).get("user_message"), user_message),
        ]
        for name, recorded, current in checks:
            if recorded != current:
                raise PromptChangedError(
                    f"cache entry {key} was recorded with a different {name} "
                    f"(recorded {recorded!r}, now {current!r}): the prompt, tool schema or message "
                    f"format changed without a version bump; bump llm.prompt_version")

    def _record(self, key, clean_text, parent_text, user_message):
        api = self._api or self._real_api()
        t0 = time.perf_counter()
        resp = api.messages.create(
            model=self.model_id,
            max_tokens=int(self.llm["max_tokens"]),
            system=self.prompt_text,
            tools=[tool_definition()],
            tool_choice={"type": "tool", "name": TOOL_NAME, "disable_parallel_tool_use": True},
            output_config={"effort": self.effort},
            messages=[{"role": "user", "content": user_message}],
        )
        latency_ms = round((time.perf_counter() - t0) * 1000)
        block = next((b for b in resp.content if b.type == "tool_use" and b.name == TOOL_NAME), None)
        raw = (json.dumps(block.input, ensure_ascii=False)
               if block is not None and resp.stop_reason == "tool_use" else None)
        entry = {
            "key": key,
            "prompt_version": self.prompt_version,
            "prompt_sha256": self.prompt_sha256,
            "schema_sha256": self.schema_sha256,
            "model_id": self.model_id,
            "effort": self.effort,
            "input": {"clean_text": clean_text, "parent_text": parent_text, "user_message": user_message},
            "raw_response": raw,
            "stop_reason": resp.stop_reason,
            "usage": {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens},
            "latency_ms": latency_ms,
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        time.sleep(float(self.llm["request_delay_s"]))
        return entry

    def _real_api(self):
        """Only record mode gets here. Reads ANTHROPIC_API_KEY from .env; the SDK retries
        408, 409, 429, 5xx and connection errors with exponential backoff."""
        import anthropic
        from dotenv import load_dotenv
        load_dotenv(self.repo_root / ".env")
        self._api = anthropic.Anthropic(max_retries=int(self.llm["max_retries"]))
        return self._api
