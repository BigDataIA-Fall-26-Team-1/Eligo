"""Record the wide sample's cache misses through the Message Batches API (half the standard price).

Same requests, same cache-entry format and same keys as LLMClient's record mode, so
`python src/eligo/extract.py --scope wide` replays every answer with no API key afterwards.
Entries go to batch.cache_dir (outputs/cache_wide, tracked with `dvc add`, not committed to Git).
A key already recorded in llm.cache_dir (the type 2 diabetes sample) is copied, not paid for again.

Commands (from the repo root; submit, status and collect need ANTHROPIC_API_KEY in .env):
    python src/eligo/batch_record.py plan                       # what is missing and the estimated cost
    python src/eligo/batch_record.py submit --max-usd 60        # refuses if the estimate is higher
    python src/eligo/batch_record.py submit --max-usd 1 --limit 20   # a small trial run first
    python src/eligo/batch_record.py status
    python src/eligo/batch_record.py collect                    # write finished results into the cache

--scope chia (the Chia fallback, docs/evaluation_plan.md section 6) does the same for the trials in
reports/sample_chia.json, with batch.chia_cache_dir and batch.chia_state_dir; it also copies answers already
recorded in batch.cache_dir. Without --scope every command is the wide sample, as before:
    python src/eligo/batch_record.py plan --scope chia
    python src/eligo/batch_record.py submit --scope chia --max-usd 2.00

Batch state (batch ids and the lines in each) lives in batch.state_dir, ignored by Git. Requests that
errored or expired stay missing, so the next submit sends them again. Collect also writes
reports/batch_spend.json: tokens by type and an estimated cost; the Anthropic Console bill is the authority.
"""

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params  # noqa: E402
from eligo.extract import load_lines, route_line, sample_nct_ids  # noqa: E402
from eligo.llm_client import TOOL_NAME, LLMClient, _write_new, build_user_message, tool_definition  # noqa: E402


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


SCOPES = {"wide": ("cache_dir", "state_dir", "sample_wide.json"),
          "chia": ("chia_cache_dir", "chia_state_dir", "sample_chia.json")}


def scope_paths(params, scope="wide"):
    """-> (cache dir, state dir, sample file, caches to copy recorded answers from) for a scope."""
    b = params["batch"]
    cache_key, state_key, sample = SCOPES[scope]
    sources = [params["llm"]["cache_dir"]] + ([b["cache_dir"]] if scope == "chia" else [])
    return b[cache_key], b[state_key], sample, sources


def copy_recorded(key, sources, cache_dir):
    """Copy an answer already recorded under the same key from the first source that has it.
    -> 'present' (already in cache_dir), 'copied' or 'missing'."""
    dst = Path(cache_dir) / f"{key}.json"
    if dst.exists():
        return "present"
    for src_dir in sources:
        src = Path(src_dir) / f"{key}.json"
        if src.exists():
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            return "copied"
    return "missing"


def find_missing(lines, client, threshold, main_cache_dirs):
    """Route every line in replay. -> (missing {key: (clean_text, parent_text)}, keys copied from the
    main caches). Lines that never reach the model are skipped exactly as extract.py skips them."""
    if isinstance(main_cache_dirs, (str, Path)):
        main_cache_dirs = [main_cache_dirs]
    lines = sorted(lines, key=lambda r: (r["nct_id"], r["line_no"]))
    text_of = {(r["nct_id"], r["line_no"]): r["clean_text"] for r in lines}
    missing, copied = {}, 0
    for line in lines:
        parent = None
        if line["depth"] == 1 and line["parent_line_no"] is not None:
            parent = text_of.get((line["nct_id"], line["parent_line_no"]))
        routed = route_line(line, parent, client, threshold)
        if routed.category != "not_recorded":
            continue
        key = routed.cache_key
        got = copy_recorded(key, main_cache_dirs, client.cache_dir)
        if got == "copied":
            copied += 1
        elif got == "missing":
            missing[key] = (line["clean_text"], parent)
    return missing, copied


def build_request(client, key, clean_text, parent_text):
    """One batch request: the same call LLMClient._record makes, plus prompt caching on the system
    prompt (the cache entry stores the same prompt hash either way)."""
    return {"custom_id": key, "params": {
        "model": client.model_id,
        "max_tokens": int(client.llm["max_tokens"]),
        "system": [{"type": "text", "text": client.prompt_text,
                    "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
        "tools": [tool_definition()],
        "tool_choice": {"type": "tool", "name": TOOL_NAME, "disable_parallel_tool_use": True},
        "output_config": {"effort": client.effort},
        "messages": [{"role": "user", "content": build_user_message(clean_text, parent_text)}],
    }}


def _get(obj, name, default=None):
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def entry_from_message(client, key, clean_text, parent_text, message, batch_id):
    """A succeeded batch result -> a cache entry in LLMClient's format."""
    blocks = _get(message, "content", []) or []
    block = next((b for b in blocks if _get(b, "type") == "tool_use" and _get(b, "name") == TOOL_NAME), None)
    stop = _get(message, "stop_reason")
    raw = json.dumps(_get(block, "input"), ensure_ascii=False) if block is not None and stop == "tool_use" else None
    u = _get(message, "usage")
    usage = {k: int(_get(u, k, 0) or 0) for k in
             ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    return {
        "key": key, "prompt_version": client.prompt_version, "prompt_sha256": client.prompt_sha256,
        "schema_sha256": client.schema_sha256, "model_id": client.model_id, "effort": client.effort,
        "input": {"clean_text": clean_text, "parent_text": parent_text,
                  "user_message": build_user_message(clean_text, parent_text)},
        "raw_response": raw, "stop_reason": stop, "usage": usage, "latency_ms": None,
        "recorded_at": now(), "recorded_via": "batch", "batch_id": batch_id,
    }


def average_usage(cache_dir):
    """Mean input and output tokens per recorded entry, for the cost estimate."""
    n = tin = tout = 0
    for p in Path(cache_dir).glob("*.json"):
        u = json.loads(p.read_text(encoding="utf-8")).get("usage") or {}
        tin += u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        tout += u.get("output_tokens", 0)
        n += 1
    return (tin / n, tout / n) if n else (0.0, 0.0)


def estimate_usd(n_requests, avg_in, avg_out, price):
    """Worst case: no prompt-cache hits."""
    return n_requests * (avg_in * price["input"] + avg_out * price["output"]) / 1e6


def spend(entries, price):
    tok = {k: sum(e["usage"].get(k, 0) for e in entries) for k in
           ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    usd = (tok["input_tokens"] * price["input"]
           + tok["cache_creation_input_tokens"] * price["input"] * price["cache_write_multiplier"]
           + tok["cache_read_input_tokens"] * price["input"] * price["cache_read_multiplier"]
           + tok["output_tokens"] * price["output"]) / 1e6
    return tok, round(usd, 4)


class State:
    def __init__(self, state_dir):
        self.dir = Path(state_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "state.json"
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"batches": []}

    def save(self):
        self.path.write_text(json.dumps(self.data, indent=2) + "\n")

    def in_flight_keys(self):
        keys = set()
        for b in self.data["batches"]:
            if not b["collected"]:
                keys.update(self.lines(b["id"]))
        return keys

    def lines(self, batch_id):
        out = {}
        with open(self.dir / f"{batch_id}.jsonl", encoding="utf-8") as f:
            for row in f:
                r = json.loads(row)
                out[r["key"]] = (r["clean_text"], r["parent_text"])
        return out

    def add(self, batch_id, chunk):
        with open(self.dir / f"{batch_id}.jsonl", "w", encoding="utf-8") as f:
            for key, (clean, parent) in chunk:
                f.write(json.dumps({"key": key, "clean_text": clean, "parent_text": parent},
                                   ensure_ascii=False) + "\n")
        self.data["batches"].append({"id": batch_id, "requests": len(chunk), "submitted_at": now(),
                                     "collected": False})
        self.save()


def real_api(llm):
    import anthropic
    from dotenv import load_dotenv
    load_dotenv(REPO_ROOT / ".env")
    return anthropic.Anthropic(max_retries=int(llm["max_retries"]))


def setup(scope="wide"):
    params = load_params()
    b = params["batch"]
    cache_dir, state_dir, sample, sources = scope_paths(params, scope)
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    client = LLMClient(dict(params["llm"], cache_dir=cache_dir), mode="replay")
    paths = {"state_dir": REPO_ROOT / state_dir, "sample": sample, "sources": [REPO_ROOT / s for s in sources]}
    return params, b, reports, flat, client, paths


def cmd_plan_or_submit(args, submit):
    params, b, reports, flat, client, paths = setup(args.scope)
    lines = load_lines(flat, False, sample_nct_ids(reports, paths["sample"]))
    missing, copied = find_missing(lines, client, float(params["review"]["confidence_threshold"]),
                                   paths["sources"])
    state = State(paths["state_dir"])
    in_flight = state.in_flight_keys()
    todo = sorted((k, v) for k, v in missing.items() if k not in in_flight)
    if args.limit:
        todo = todo[:args.limit]
    avg_in, avg_out = average_usage(REPO_ROOT / params["llm"]["cache_dir"])
    est = estimate_usd(len(todo), avg_in, avg_out, b["price_per_mtok"])
    head = {} if args.scope == "wide" else {"scope": args.scope, "cache_dir": str(client.cache_dir)}
    print(json.dumps({**head, "lines": len(lines), "copied_from_main_cache": copied,
                      "missing_unique_keys": len(missing),
                      "already_in_flight": len(in_flight), "to_submit": len(todo),
                      "avg_tokens_per_request": {"input": round(avg_in), "output": round(avg_out)},
                      "estimated_usd_no_cache_hits": round(est, 2)}, indent=2))
    if not submit or not todo:
        return
    if est > args.max_usd:
        sys.exit(f"estimate ${est:.2f} is above --max-usd {args.max_usd}: nothing submitted")
    api = real_api(params["llm"])
    size = int(b["requests_per_batch"])
    for i in range(0, len(todo), size):
        chunk = todo[i:i + size]
        batch = api.messages.batches.create(
            requests=[build_request(client, k, c, p) for k, (c, p) in chunk])
        state.add(batch.id, chunk)
        print(f"submitted {batch.id}: {len(chunk)} requests")


def cmd_status(args):
    params, b, *_, paths = setup(args.scope)
    state = State(paths["state_dir"])
    api = real_api(params["llm"])
    for rec in state.data["batches"]:
        if rec["collected"]:
            print(f"{rec['id']}: collected")
            continue
        bt = api.messages.batches.retrieve(rec["id"])
        print(f"{rec['id']}: {bt.processing_status} {bt.request_counts}")


def cmd_collect(args):
    params, b, reports, flat, client, paths = setup(args.scope)
    state = State(paths["state_dir"])
    api = real_api(params["llm"])
    written, results = [], {"succeeded": 0, "errored": 0, "expired": 0, "canceled": 0}
    for rec in state.data["batches"]:
        if rec["collected"]:
            continue
        bt = api.messages.batches.retrieve(rec["id"])
        if bt.processing_status != "ended":
            print(f"{rec['id']}: still {bt.processing_status}, skipped")
            continue
        texts = state.lines(rec["id"])
        for r in api.messages.batches.results(rec["id"]):
            kind = r.result.type
            results[kind] = results.get(kind, 0) + 1
            if kind != "succeeded" or r.custom_id not in texts:
                continue
            path = client.cache_dir / f"{r.custom_id}.json"
            if path.exists():
                continue
            clean, parent = texts[r.custom_id]
            entry = entry_from_message(client, r.custom_id, clean, parent, r.result.message, rec["id"])
            _write_new(path, json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
            written.append(entry)
        rec["collected"] = True
        rec["collected_at"] = now()
        state.save()
        print(f"{rec['id']}: collected")
    spend_path = reports / "batch_spend.json"
    log = json.loads(spend_path.read_text()) if spend_path.exists() else {"runs": []}
    if written:
        add_spend_run(log, spend_run(written, results, b["price_per_mtok"], args.scope))
        spend_path.write_text(json.dumps(log, indent=2) + "\n")
    print(json.dumps({"entries_written": len(written), "results": results}, indent=2))


def spend_run(written, results, price, scope):
    """One new run for reports/batch_spend.json, tagged with its scope."""
    tok, usd = spend(written, price)
    return {"collected_at": now(), "scope": scope, "entries_written": len(written), "results": results,
            "tokens": tok, "estimated_usd": usd,
            "note": "estimate at batch.price_per_mtok; the Anthropic Console bill is the authority"}


def add_spend_run(log, run):
    """Append a run; the runs already in the log are never modified."""
    log.setdefault("runs", []).append(run)
    return log


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--scope", choices=tuple(SCOPES), default="wide",
                        help="wide: reports/sample_wide.json (default); chia: reports/sample_chia.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan", parents=[common])
    s = sub.add_parser("submit", parents=[common])
    s.add_argument("--max-usd", type=float, required=True, help="refuse to submit above this estimate")
    s.add_argument("--limit", type=int, default=0, help="submit only the first N missing keys")
    sub.add_parser("status", parents=[common])
    sub.add_parser("collect", parents=[common])
    return ap


def main():
    args = build_parser().parse_args()
    if args.cmd == "plan":
        args.limit = 0
        cmd_plan_or_submit(args, submit=False)
    elif args.cmd == "submit":
        cmd_plan_or_submit(args, submit=True)
    elif args.cmd == "status":
        cmd_status(args)
    else:
        cmd_collect(args)


if __name__ == "__main__":
    main()
