"""Part 10 B6 (#125): token cost and latency, as fixed in docs/evaluation_plan.md section 11 (B6).

    extraction  tokens and latency_ms per entry of the interactive extraction cache (outputs/cache): median and 90th
                percentile, with the entry count (measured)
    batch       cost per line for each run in reports/batch_spend.json: estimated_usd / entries_written (estimate;
                the Anthropic Console bill is the authority). Batch entries have no latency.
    agent       tokens and latency per call in the agent cache (outputs/cache_agent): median and 90th percentile
                (measured); cost per call and per answer at agent.price_per_mtok (estimate). An answer is a first
                call plus its repair calls (same prompt version, system prompt and first message).
    API         src/eligo/api.py served locally by uvicorn in replay (ELIGO_AGENT_MODE=replay, no ANTHROPIC_API_KEY),
                20 requests each to POST /screen, GET /screen/{screen_id}/why (a question recorded for a demo pair,
                so it replays) and GET /trials/{nct_id}/patients; median, 90th percentile and max, timed at the
                client over HTTP on 127.0.0.1 (measured). The machine is named. Local, replay, not AWS.

The 90th percentile is Python's statistics.quantiles(values, n=10, method="inclusive")[8] (linear interpolation).
The served API writes its agent and MCP ledgers to a temporary folder, so the local ledgers are not touched.

Writes reports/eval_cost_latency.md and reports/eval_cost_latency.json (with --fixture: tests/fixtures/cost/out/;
the fixture uses the constructed caches in tests/fixtures/cost/ and serves the API on the pipeline fixture, which
needs `python src/eligo/{flatten,extract,match}.py --fixture` first). Read-only on every input. No LLM calls.

Usage (from the repo root):
    python src/eligo/eval_cost_latency.py            # real snapshot
    python src/eligo/eval_cost_latency.py --fixture  # constructed caches, API on the pipeline fixture
"""

import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.eval_golden import InputError, git_info, rel  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "cost"
N_REQUESTS = 20
DEMO_QID = {False: "R03", True: "F01"}   # src/eligo/agent_eval.py QUESTIONS: a recorded question on a demo pair
LOCAL = "local, replay, not AWS"
P90_METHOD = 'statistics.quantiles(values, n=10, method="inclusive")[8], linear interpolation'

# The served API: load_params is wrapped before eligo.api is imported, so every module (api, mcp_data, agent,
# agent_tools) reads the same settings: the fixture switch, and ledgers in a temporary folder.
SERVER_CODE = """
import os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "src"))
import eligo.config as cfg
_orig = cfg.load_params
FIX = os.environ["ELIGO_B6_FIXTURE"] == "1"
LED = os.environ["ELIGO_B6_LEDGER_DIR"]
def load_params(fixture=False):
    p = _orig(fixture=fixture or FIX)
    p["mcp"]["ledger_path"] = os.path.join(LED, "mcp_ledger.jsonl")
    p["agent"]["ledger_path"] = os.path.join(LED, "agent_ledger.jsonl")
    api = p.setdefault("api", {})
    api["decisions_path"] = os.path.join(LED, "decisions.jsonl")
    api["extract_dir"] = os.path.join(LED, "extract")
    return p
cfg.load_params = load_params
import uvicorn
from eligo.api import app
uvicorn.run(app, host="127.0.0.1", port=int(os.environ["ELIGO_B6_PORT"]), log_level="warning")
"""


# ---------- paths

def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    return {"extract_cache": root / "cache", "agent_cache": root / "cache_agent",
            "batch_spend": root / "batch_spend.json", "out_md": root / "out" / "eval_cost_latency.md",
            "out_json": root / "out" / "eval_cost_latency.json", "fixture": True}


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    return {"extract_cache": REPO_ROOT / params["llm"]["cache_dir"],
            "agent_cache": REPO_ROOT / params["agent"]["cache_dir"],
            "batch_spend": reports / "batch_spend.json", "out_md": reports / "eval_cost_latency.md",
            "out_json": reports / "eval_cost_latency.json", "fixture": False}


def require_inputs(paths):
    missing = [rel(paths[k]) for k in ("extract_cache", "agent_cache", "batch_spend") if not Path(paths[k]).exists()]
    if missing:
        raise InputError("missing input(s): " + ", ".join(missing))


# ---------- statistics

def p90(values):
    v = sorted(values)
    return v[0] if len(v) == 1 else statistics.quantiles(v, n=10, method="inclusive")[8]


def stats(values):
    if not values:
        return {"n": 0}
    return {"n": len(values), "median": statistics.median(values), "p90": p90(values), "max": max(values),
            "min": min(values), "mean": statistics.fmean(values)}


def _entries(folder):
    """-> (list of cache entries, names of files that are not JSON entries)."""
    out, skipped = [], []
    for f in sorted(Path(folder).iterdir()):
        if f.suffix != ".json":
            skipped.append(f.name)
            continue
        out.append(json.loads(f.read_text(encoding="utf-8")))
    return out, skipped


# ---------- extraction (interactive cache)

def extraction(folder):
    entries, skipped = _entries(folder)
    if not entries:
        raise InputError(f"no cache entries in {rel(folder)}")
    tin = [e["usage"]["input_tokens"] for e in entries]
    tout = [e["usage"]["output_tokens"] for e in entries]
    lat = [e["latency_ms"] for e in entries if e.get("latency_ms") is not None]
    return {"entries": len(entries), "skipped_files": skipped,
            "versions": dict(Counter(f"{e.get('model_id')} / prompt {e.get('prompt_version')} / effort "
                                     f"{e.get('effort')}" for e in entries)),
            "recorded": [min(e["recorded_at"] for e in entries), max(e["recorded_at"] for e in entries)],
            "input_tokens": stats(tin), "output_tokens": stats(tout),
            "total_tokens": stats([a + b for a, b in zip(tin, tout)]), "latency_ms": stats(lat),
            "latency_over_10s": sum(1 for v in lat if v > 10000),
            "entries_without_latency": len(entries) - len(lat)}


# ---------- batch (reports/batch_spend.json)

def batch(path):
    runs = json.loads(Path(path).read_text(encoding="utf-8")).get("runs", [])
    out = []
    for i, r in enumerate(runs, 1):
        n, usd, tok = r["entries_written"], r["estimated_usd"], r.get("tokens", {})
        out.append({"run": i, "scope": r.get("scope") or "wide", "scope_in_file": "scope" in r,
                    "collected_at": r["collected_at"], "entries_written": n, "results": r.get("results", {}),
                    "estimated_usd": usd, "usd_per_line": usd / n if n else None,
                    "tokens_per_line": {k: v / n for k, v in tok.items()} if n else {}, "note": r.get("note", "")})
    by_scope = defaultdict(lambda: [0, 0.0])
    for r in out:
        by_scope[r["scope"]][0] += r["entries_written"]
        by_scope[r["scope"]][1] += r["estimated_usd"]
    totals = {s: {"entries_written": n, "estimated_usd": round(u, 4), "usd_per_line": u / n if n else None}
              for s, (n, u) in by_scope.items()}
    return {"runs": out, "by_scope": totals}


# ---------- agent (cache_agent)

def _usage(e):
    u = e["response"]["usage"]
    return {k: int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                                            "cache_read_input_tokens")}


def call_cost(u, price):
    """USD at the standard price (agent.price_per_mtok); cache tokens, if any, at the input price."""
    cached = u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
    return ((u["input_tokens"] + cached) * price["input"] + u["output_tokens"] * price["output"]) / 1e6


def answer_key(e):
    req = e["request"]
    first = req["messages"][0] if req.get("messages") else None
    return e.get("prompt_version"), json.dumps(req.get("system"), sort_keys=True, default=str), \
        json.dumps(first, sort_keys=True, default=str)


def _agent_group(entries, price):
    calls = [(e, _usage(e)) for e in entries]
    answers = defaultdict(list)
    for e, u in calls:
        answers[answer_key(e)].append(call_cost(u, price))
    costs = [call_cost(u, price) for _, u in calls]
    return {"calls": len(calls), "answers": len(answers),
            "repair_calls": sum(1 for e, _ in calls if len(e["request"].get("messages") or []) > 1),
            "input_tokens": stats([u["input_tokens"] for _, u in calls]),
            "output_tokens": stats([u["output_tokens"] for _, u in calls]),
            "cache_tokens": sum(u["cache_creation_input_tokens"] + u["cache_read_input_tokens"] for _, u in calls),
            "latency_ms": stats([e["latency_ms"] for e, _ in calls if e.get("latency_ms") is not None]),
            "usd_per_call": stats(costs), "usd_per_answer": stats([sum(c) for c in answers.values()]),
            "usd_total": sum(costs)}


def agent(folder, price):
    entries, skipped = _entries(folder)
    if not entries:
        raise InputError(f"no cache entries in {rel(folder)}")
    by_version = defaultdict(list)
    for e in entries:
        by_version[e.get("prompt_version") or "?"].append(e)
    return {"skipped_files": skipped, "models": dict(Counter(e.get("model_id") for e in entries)),
            "all": _agent_group(entries, price),
            "by_version": {v: _agent_group(es, price) for v, es in sorted(by_version.items())}}


# ---------- API (served locally, replay)

def machine():
    cpu = platform.processor() or platform.machine()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    ram = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                ram = int(line.split()[1]) * 1024
    except OSError:
        try:
            ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        except (ValueError, OSError, AttributeError):
            pass
    os_name = platform.platform()
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = f"{line.split('=', 1)[1].strip(chr(34))} ({platform.system()} {platform.release()})"
    except OSError:
        pass
    return {"cpu": cpu, "logical_cpus": os.cpu_count(), "ram_bytes": ram, "os": os_name,
            "wsl": "microsoft" in platform.release().lower(),
            "python": f"{platform.python_implementation()} {platform.python_version()}"}


def demo(fixture):
    from eligo.agent_eval import QUESTIONS
    qid = DEMO_QID[fixture]
    for q, kind, patient, nct_id, question in QUESTIONS[fixture]:
        if q == qid:
            return {"qid": q, "kind": kind, "patient_id": patient, "nct_id": nct_id, "question": question}
    raise InputError(f"recorded question {qid} not found in agent_eval.QUESTIONS")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _timed(client, method, url, **kw):
    t0 = time.perf_counter()
    r = client.request(method, url, **kw)
    body = r.content
    ms = (time.perf_counter() - t0) * 1000
    if r.status_code != 200:
        raise InputError(f"{method} {url} returned {r.status_code}: {body[:300]!r}")
    return ms, r.json()


def api(fixture, n=N_REQUESTS, startup_timeout=600):
    import httpx
    d = demo(fixture)
    port = _free_port()
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        env.update(ELIGO_AGENT_MODE="replay", ELIGO_B6_FIXTURE="1" if fixture else "0", ELIGO_B6_LEDGER_DIR=tmp,
                   ELIGO_B6_PORT=str(port))
        log = open(Path(tmp) / "server.log", "w+", encoding="utf-8")
        t_start = time.perf_counter()
        proc = subprocess.Popen([sys.executable, "-c", SERVER_CODE], cwd=REPO_ROOT, env=env, stdout=log,
                                stderr=subprocess.STDOUT)
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(base_url=base, timeout=300) as client:
                health = None
                while time.perf_counter() - t_start < startup_timeout:
                    if proc.poll() is not None:
                        log.seek(0)
                        raise InputError(f"the API exited with code {proc.returncode}:\n{log.read()[-2000:]}")
                    try:
                        r = client.get("/health")
                        if r.status_code == 200:
                            health = r.json()
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.25)
                if health is None:
                    raise InputError(f"the API did not answer /health within {startup_timeout} s")
                ready_s = time.perf_counter() - t_start
                if health.get("agent_mode") != "replay":
                    raise InputError(f"the API runs in {health.get('agent_mode')!r} mode, not replay")
                screen_body = {"patient_id": d["patient_id"]}
                why_params = {"question": d["question"], "nct_id": d["nct_id"]}
                trial_url = f"/trials/{d['nct_id']}/patients"
                res = {"screen": [], "why": [], "trial_patients": []}
                info = {}
                for _ in range(n):
                    ms, body = _timed(client, "POST", "/screen", json=screen_body)
                    res["screen"].append(ms)
                info["screen_trials"] = len(body["trials"])
                _, setup = _timed(client, "POST", "/screen", json={"patient_id": d["patient_id"], "nct_id": d["nct_id"]})
                why_url = f"/screen/{setup['screen_id']}/why"
                for _ in range(n):
                    ms, body = _timed(client, "GET", why_url, params=why_params)
                    res["why"].append(ms)
                info["why_declined"] = body.get("declined")
                for _ in range(n):
                    ms, body = _timed(client, "GET", trial_url)
                    res["trial_patients"].append(ms)
                info["trial_patients_rows"] = len(body["patients"])
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()
    endpoints = {
        "screen": {"request": f"POST /screen {json.dumps(screen_body)} (every extracted trial)",
                   "detail": f"{info['screen_trials']} trials in each response"},
        "why": {"request": f"GET /screen/{{screen_id}}/why?question=...&nct_id={d['nct_id']}",
                "detail": f"recorded question {d['qid']} ({d['kind']}): \"{d['question']}\"; one screen_id from an "
                          f"untimed POST /screen for {d['patient_id'][:8]} and {d['nct_id']}; declined: "
                          f"{info['why_declined']}"},
        "trial_patients": {"request": f"GET {trial_url}",
                           "detail": f"{info['trial_patients_rows']} living patients in each response"}}
    for k in endpoints:
        endpoints[k]["ms"] = stats(res[k])
        endpoints[k]["first_ms"] = res[k][0]
        endpoints[k]["all_ms"] = [round(x, 1) for x in res[k]]
    return {"machine": machine(), "requests_each": n, "ready_s": ready_s,
            "health": {k: health.get(k) for k in ("snapshot_id", "extracted_trials", "rules", "living_patients",
                                                  "agent_mode")},
            "demo": d, "endpoints": endpoints, "where": LOCAL}


# ---------- report

def _ms(x):
    return f"{x:,.0f}" if x >= 100 else f"{x:,.1f}"


def _n(x):
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.1f}"


def _usd(x):
    return f"${x:.6f}"


def render(res, paths, today):
    src_x, src_a, src_b = (f"`{rel(paths[k])}`" for k in ("extract_cache", "agent_cache", "batch_spend"))
    x, b, a, s = res["extraction"], res["batch"], res["agent"], res["api"]
    price = res["agent_price_per_mtok"]
    L = ["# B6: token cost and latency (Part 10, #125)", "",
         f"Measured {today.isoformat()} by `src/eligo/eval_cost_latency.py`, as fixed in `docs/evaluation_plan.md` "
         "section 11 (B6). No LLM calls. No target.", "",
         "Labels: **measured** (read from the named file, or timed here) or **estimate** (tokens times a listed "
         "price; the Anthropic Console bill is the authority). 90th percentile: " + P90_METHOD + ".", "",
         "## Extraction: interactive cache", "",
         f"{x['entries']:,} entries (measured, {src_x}; "
         + (f"files that are not entries, not counted: {', '.join(x['skipped_files'])}; " if x["skipped_files"] else "")
         + f"recorded {x['recorded'][0][:10]} to {x['recorded'][1][:10]}; "
         + "; ".join(f"{k}: {v:,}" for k, v in x["versions"].items()) + ").", "",
         "| per entry | median | 90th percentile | max | label |", "|---|---|---|---|---|"]
    for k, label in (("input_tokens", "input tokens"), ("output_tokens", "output tokens"),
                     ("total_tokens", "input + output tokens"), ("latency_ms", "latency_ms")):
        t = x[k]
        L.append(f"| {label} | {_n(t['median'])} | {_n(t['p90'])} | {_n(t['max'])} | measured, {src_x} |")
    L += ["", f"Entries without latency_ms: {x['entries_without_latency']}. latency_ms is the time of one "
          "`messages.create` call when the entry was recorded, including any SDK retries with backoff "
          f"(`llm.max_retries` in `params.yaml`); {x['latency_over_10s']} of {x['entries']:,} entries took over "
          "10,000 ms (measured), which sets the max.", "",
          "## Extraction: batch cost per line", "",
          f"From {src_b}. A batch entry is one line's response. **Estimate:** `estimated_usd` is tokens times "
          "`batch.price_per_mtok` in `params.yaml`; the Anthropic Console bill is the authority. **Batch entries "
          "have no latency:** the Message Batches API returns results asynchronously, so no per-line time exists.",
          "", "| run | scope | collected | lines (entries written) | succeeded / errored | estimated USD | "
              "USD per line (estimate) | input / output / cache-read tokens per line (measured) |",
          "|---|---|---|---|---|---|---|---|"]
    for r in b["runs"]:
        tpl = r["tokens_per_line"]
        res_txt = f"{r['results'].get('succeeded', 0):,} / {r['results'].get('errored', 0):,}"
        scope = r["scope"] + ("" if r["scope_in_file"] else " (no scope in the file: the default, wide)")
        L.append(f"| {r['run']} | {scope} | {r['collected_at'][:10]} | {r['entries_written']:,} | {res_txt} | "
                 f"{r['estimated_usd']:.4f} | {_usd(r['usd_per_line'])} | "
                 f"{tpl.get('input_tokens', 0):,.0f} / {tpl.get('output_tokens', 0):,.0f} / "
                 f"{tpl.get('cache_read_input_tokens', 0):,.0f} |")
    L += ["", "| scope | lines | estimated USD | USD per line (estimate) |", "|---|---|---|---|"]
    for sc, t in b["by_scope"].items():
        L.append(f"| {sc} | {t['entries_written']:,} | {t['estimated_usd']:.4f} | {_usd(t['usd_per_line'])} |")
    L += ["", "## Agent: per call and per answer", "",
          f"From {src_a}: {a['all']['calls']} calls (measured; models: "
          + ", ".join(f"{m} {c}" for m, c in a["models"].items()) + "). The cache holds every recorded prompt "
          "version, and each version's real and fixture question sets. An answer is a first call plus its repair "
          "calls. Questions the guard declines make no call and cost nothing; they are not in the cache. "
          f"**Cost is an estimate:** measured tokens times `agent.price_per_mtok` (standard price, ${price['input']:.2f} "
          f"input and ${price['output']:.2f} output per million tokens, publisher-reported).", "",
          "| prompt | calls | answers | repair calls | input tokens median / p90 | output tokens median / p90 | "
          "latency_ms median / p90 / max | USD per call median / p90 (estimate) | USD per answer median / p90 "
          "(estimate) | USD total (estimate) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, g in [*a["by_version"].items(), ("all", a["all"])]:
        L.append(f"| {name} | {g['calls']} | {g['answers']} | {g['repair_calls']} | "
                 f"{_n(g['input_tokens']['median'])} / {_n(g['input_tokens']['p90'])} | "
                 f"{_n(g['output_tokens']['median'])} / {_n(g['output_tokens']['p90'])} | "
                 f"{_n(g['latency_ms']['median'])} / {_n(g['latency_ms']['p90'])} / {_n(g['latency_ms']['max'])} | "
                 f"{_usd(g['usd_per_call']['median'])} / {_usd(g['usd_per_call']['p90'])} | "
                 f"{_usd(g['usd_per_answer']['median'])} / {_usd(g['usd_per_answer']['p90'])} | "
                 f"{g['usd_total']:.4f} |")
    L += ["", f"Tokens and latency are measured ({src_a}, `response.usage` and `latency_ms`). Prompt-cache tokens "
          f"in these calls: {a['all']['cache_tokens']:,}.", ""]
    m = s["machine"]
    ram = f"{m['ram_bytes'] / 2**30:.1f} GiB" if m["ram_bytes"] else "unknown"
    L += ["## API: local, replay, not AWS", "",
          "**Local, replay, not AWS.** `src/eligo/api.py` served by uvicorn on 127.0.0.1 in a child process, with "
          "`ELIGO_AGENT_MODE=replay` and no `ANTHROPIC_API_KEY` (the agent answers only recorded questions and "
          "makes no LLM call). Each time is measured at the client (httpx, one kept-alive connection) from sending "
          f"the request to the last byte of the response. {s['requests_each']} requests each, one after another, "
          "in the order below; none is dropped as a warm-up.", "",
          f"**Machine:** {m['cpu']}, {m['logical_cpus']} logical CPUs, {ram} RAM, {m['os']}"
          + (" (WSL2)" if m["wsl"] else "") + f", Python {m['python']}.", "",
          f"Loaded (from GET /health): snapshot {s['health']['snapshot_id']}, {s['health']['extracted_trials']} "
          "extracted trials, "
          f"{s['health']['rules']} rules, {s['health']['living_patients']} living patients. The server answered "
          f"/health {s['ready_s']:.1f} s after start (data loaded once at start; measured).", "",
          "| request | n | median ms | 90th percentile ms | max ms | first request ms | what each response held |",
          "|---|---|---|---|---|---|---|"]
    for k in ("screen", "why", "trial_patients"):
        e = s["endpoints"][k]
        L.append(f"| `{e['request']}` | {e['ms']['n']} | {_ms(e['ms']['median'])} | {_ms(e['ms']['p90'])} | "
                 f"{_ms(e['ms']['max'])} | {_ms(e['first_ms'])} | {e['detail']} |")
    L += ["", "In replay no LLM call is made. A one-off profile (cProfile, not part of this script) showed that most "
          "of a GET /why request is spent building the agent's in-process MCP data layer again for each request "
          "(`EligoData`, which re-reads the patient lab file); POST /screen reuses the data loaded at start. In "
          "record mode each LLM call would add its own latency (see the agent table).", "",
          "All times measured here. On AWS (planned, Part 9) network, container size and cold starts would change "
          "them.", ""]
    if not paths["fixture"]:
        head, prov = git_info([paths["batch_spend"]])
        L += ["## Provenance", "", f"Git HEAD when measured: {head}. `{rel(paths['batch_spend'])}` last commit: "
              f"{prov[0][1]} ({prov[0][2]}). The two caches are committed to Git (one JSON file per entry).", ""]
    return "\n".join(L)


def run(paths, today=None, n=N_REQUESTS):
    today = today or date.today()
    require_inputs(paths)
    params = load_params()
    price = params["agent"]["price_per_mtok"]
    res = {"extraction": extraction(paths["extract_cache"]), "batch": batch(paths["batch_spend"]),
           "agent": agent(paths["agent_cache"], price), "agent_price_per_mtok": price}
    res["api"] = api(paths["fixture"], n=n)
    res["labels"] = {"extraction": "measured", "batch_usd": "estimate (Anthropic Console bill is the authority)",
                     "batch_tokens": "measured", "agent_tokens_latency": "measured",
                     "agent_usd": "estimate (standard price, publisher-reported)", "api_ms": "measured, " + LOCAL}
    res["p90_method"] = P90_METHOD
    res["sources"] = {k: rel(paths[k]) for k in ("extract_cache", "agent_cache", "batch_spend")}
    return res, render(res, paths, today)


def write_outputs(paths, res, md):
    out = Path(paths["out_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")
    Path(paths["out_json"]).write_text(json.dumps(res, indent=2, default=str) + "\n", encoding="utf-8")


def main():
    args = parse_args()
    try:
        paths = fixture_paths() if args.fixture else real_paths(load_params())
        res, md = run(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    write_outputs(paths, res, md)
    x, ag, e = res["extraction"], res["agent"]["all"], res["api"]["endpoints"]
    print(f"extraction {x['entries']} entries, latency median {x['latency_ms']['median']:.0f} ms; agent "
          f"{ag['calls']} calls, {ag['answers']} answers; API median ms: screen {e['screen']['ms']['median']:.1f}, "
          f"why {e['why']['ms']['median']:.1f}, trial patients {e['trial_patients']['ms']['median']:.1f}")
    print(f"wrote {rel(paths['out_md'])} and {rel(paths['out_json'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
