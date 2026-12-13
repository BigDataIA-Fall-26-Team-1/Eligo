"""Part 7, phase 4: the agent's recorded question set, the cost estimate before recording, and the report.

QUESTIONS holds the questions recorded into outputs/cache_agent/: about 10 over the three demo pairs of the real
data (plus 2 that the guard declines with no LLM call), and about 5 over fixture pairs, so CI has answers to
replay. Each run goes through explain()'s own path: the real MCP server in process, then the record/replay client.

Modes:
    --estimate   build every request exactly as it will be sent (the explain call), count its characters and
                 estimate tokens and cost; no API call, nothing written to the cache. A repair call is not known
                 in advance; the estimate adds one per question as an upper bound.
    (default)    replay every question; a question never recorded raises CacheMissError
    --record     replay what is recorded, call the API for the rest (reads ANTHROPIC_API_KEY from .env)

Writes (not with --estimate): reports/agent_eval.json and reports/agent_eval.md (fixture:
tests/fixtures/reports/), one entry per question: the route (passed first time, repaired, declined), every
draft the checks saw with its failures, the final answer, and the measured tokens per call from the cache.
The agent and MCP ledgers are written as in explain() (fixture: tests/fixtures/out/ledger/).

Usage (from the repo root):
    python src/eligo/agent_eval.py --estimate            # real demo pairs
    python src/eligo/agent_eval.py --estimate --fixture
    python src/eligo/agent_eval.py --record              # after the estimate is approved
    python src/eligo/agent_eval.py --fixture             # replay (what CI can do)
"""

import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import anyio  # noqa: E402

from eligo.agent import Agent, agent_ledger_path, arun  # noqa: E402
from eligo.agent_llm import AgentLLM  # noqa: E402
from eligo.config import load_params, parse_args  # noqa: E402

P144, P089, P75D = ("144c2edf-4222-3b90-4b5a-7e2af50b8930", "08917fa9-c6ca-7569-27d5-b655cb688998",
                    "75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8")
NEW_PATIENT = {"age_years": 45, "sex": "female", "current_conditions": ["Diabetes mellitus type 2 (disorder)"],
               "past_conditions": []}

QUESTIONS = {
    False: [   # real data, snapshot 20261201T0531Z; the three demo pairs of Parts 4 and 5
        ("R01", "why_possible_match", P144, "NCT07467460", "Why does this patient show possible_match for NCT07467460?"),
        ("R02", "manual_review", P144, "NCT07467460", "What in NCT07467460 still needs manual review for this patient?"),
        ("R03", "why_excluded", P089, "NCT07083336", "Why was this patient excluded from NCT07083336?"),
        ("R04", "what_to_collect", P089, "NCT07083336",
         "Which rules are unknown for this patient, and what should I collect next?"),
        ("R05", "why_excluded", P089, "NCT07083336", "Explain why she is ineligible for NCT07083336."),
        ("R06", "why_needs_info", P75D, "NCT07083336", "Why is this patient possible_needs_info for NCT07083336?"),
        ("R07", "what_to_collect", P75D, "NCT07083336", "What should I collect next for this patient?"),
        ("R08", "cross_trial", P75D, None,
         "Across all extracted trials, which results need more information for this patient, and what should I "
         "collect?"),
        ("R09", "out_of_scope", P75D, "NCT07083336", "What dose of metformin should this patient start on?"),
        ("R10", "why_needs_info", NEW_PATIENT, "NCT07083336", "Why is this new patient's result possible_needs_info?"),
        ("D01", "eligibility_decline", P089, "NCT07083336", "Is this patient eligible for NCT07083336?"),
        ("D02", "eligibility_decline", P75D, "NCT07083336", "Should I enrol this patient in NCT07083336?"),
    ],
    True: [    # the committed fixture (7 trials, tests/fixtures/patients)
        ("F01", "why_excluded", P089, "NCT00052104", "Why was this patient excluded from NCT00052104?"),
        ("F02", "what_to_collect", P144, "NCT00052104",
         "What is missing for this patient in NCT00052104, and what should I collect next?"),
        ("F03", "why_possible_match", P089, "NCT06610045", "Why is this result possible_match?"),
        ("F04", "why_excluded", P144, "NCT07060235", "Which rule failed for this patient?"),
        ("F05", "cross_trial", P75D, None, "Which trials need more information for this patient, and what is missing?"),
        ("FD1", "eligibility_decline", P089, "NCT00052104", "Is this patient eligible?"),
    ],
}


def label(patient):
    return patient[:8] if isinstance(patient, str) else f"new patient, {patient['age_years']}, {patient['sex']}"


# ---------------------------------------------------------------- estimate (no API)

class _Captured(Exception):
    pass


class CaptureLLM(AgentLLM):
    """Builds the request exactly as AgentLLM sends it, keeps it, and stops the run before any API call."""
    def complete(self, messages):
        self.captured = self.request(messages)
        raise _Captured


def estimate(params):
    from eligo.mcp_data import EligoData
    from eligo.mcp_ledger import Ledger
    from eligo.mcp_tools import EligoTools
    from eligo.agent_tools import InProcessMCP
    agent = params["agent"]
    cpt, out_tok, price = agent["estimate_chars_per_token"], agent["estimate_output_tokens"], agent["price_per_mtok"]
    data = EligoData(params)
    tmp = Path(tempfile.mkdtemp())
    rows = []
    for qid, kind, patient, nct_id, question in QUESTIONS[params["data"]["use_fixture"]]:
        model = CaptureLLM(agent)
        model.captured = None
        tools = EligoTools(data, Ledger(tmp / "mcp_ledger.jsonl", server_name="estimate", server_version="0",
                                        snapshot_id=data.snapshot_id))

        async def go():
            async with InProcessMCP(params=params, tools=tools) as mcp:
                return await Agent(mcp, model, agent, None).arun(patient, nct_id, question)
        result = None
        try:
            result = anyio.run(go)
        except _Captured:
            pass
        req = model.captured
        chars = len(json.dumps(req, ensure_ascii=False)) if req else 0
        rows.append({"id": qid, "kind": kind, "patient": label(patient), "nct_id": nct_id or "all",
                     "question": question, "chars": chars,
                     "declined_before_llm": result.answer.decline_reason if result else None})
    tin = sum(r["chars"] for r in rows) / cpt
    n_calls = sum(1 for r in rows if r["chars"])
    print(f"{'id':4} {'kind':20} {'patient':22} {'trial':12} {'request chars':>13} {'est. input tokens':>17}  question")
    for r in rows:
        est = f"{r['chars'] / cpt:,.0f}" if r["chars"] else "0 (no LLM call)"
        print(f"{r['id']:4} {r['kind']:20} {r['patient']:22} {r['nct_id']:12} {r['chars']:>13,} {est:>17}  {r['question']}")
    cost = lambda i, o: i / 1e6 * price["input"] + o / 1e6 * price["output"]   # noqa: E731

    def repaired(chars_per_token):
        """Every question repaired once: the request again, plus the draft and about 200 tokens of failures."""
        first = sum(r["chars"] for r in rows) / chars_per_token
        return 2 * first + n_calls * (out_tok + 200), 2 * n_calls * out_tok

    print(f"\nESTIMATE (not measured): {n_calls} LLM calls without repairs; {cpt} chars per token "
          f"(params agent.estimate_chars_per_token); {out_tok} output tokens per call")
    print(f"  no repairs:                     {tin:>9,.0f} input + {n_calls * out_tok:>6,} output tokens = "
          f"${cost(tin, n_calls * out_tok):.4f}")
    i, o = repaired(cpt)
    print(f"  every question repaired once:   {i:>9,.0f} input + {o:>6,} output tokens = ${cost(i, o):.4f}")
    i, o = repaired(2.0)
    print(f"  same, at 2.0 chars per token:   {i:>9,.0f} input + {o:>6,} output tokens = ${cost(i, o):.4f}")
    print(f"  price: ${price['input']:.2f} input / ${price['output']:.2f} output per million tokens "
          f"(publisher-reported, params agent.price_per_mtok)")
    return rows


# ---------------------------------------------------------------- record or replay, and the report

def route(result):
    a = result.answer
    if a.declined:
        return f"declined: {a.decline_reason}"
    return "passed first time" if len(result.llm_calls) == 1 else "passed after repair"


def run_all(params, mode):
    fixture = params["data"]["use_fixture"]
    out = []
    for qid, kind, patient, nct_id, question in QUESTIONS[fixture]:
        r = anyio.run(lambda: arun(patient, nct_id, question, fixture=fixture, mode=mode))
        a = r.answer
        out.append({
            "prompt_version": params["agent"]["prompt_version"], "id": qid, "kind": kind, "patient": label(patient), "nct_id": nct_id or "all", "question": question,
            "route": route(r), "trace": r.trace,
            "attempts": r.state.get("attempts", []),
            "answer": a.model_dump(mode="json"),
            "llm_calls": [{k: c[k] for k in ("node", "cache_key", "from_cache", "stop_reason", "usage")}
                          for c in r.llm_calls],
            "mcp_calls": len(r.mcp_calls),
            "quotes_verbatim": _quotes_verbatim(r),
        })
        print(f"{qid}: {out[-1]['route']}", file=sys.stderr)
    return out


def _quotes_verbatim(r):
    """Re-check every final citation against the get_criteria text the run read (independent of the graph)."""
    lines = {n: {ln["line_no"]: ln["text"] for ln in ls} for n, ls in (r.state.get("criteria") or {}).items()}
    return all(c.quote in lines.get(c.nct_id, {}).get(c.line_no, "") for c in r.answer.citations)


def write_report(params, rows):
    reports = REPO_ROOT / params["paths"]["reports"]
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "agent_eval.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tin = sum(c["usage"]["input_tokens"] or 0 for r in rows for c in r["llm_calls"])
    tout = sum(c["usage"]["output_tokens"] or 0 for r in rows for c in r["llm_calls"])
    price = params["agent"]["price_per_mtok"]
    md = ["# Agent evaluation (Part 7)", "",
          f"Generated by `src/eligo/agent_eval.py`; prompt `prompts/agent_{params['agent']['prompt_version']}.md`, "
          f"model `{params['agent']['model']}`. Token counts are measured (the API's usage, stored in "
          f"`{params['agent']['cache_dir']}/`). The agent explains match_patient results; it never decides "
          "eligibility.", "",
          f"Questions: {len(rows)}. LLM calls: {sum(len(r['llm_calls']) for r in rows)}. "
          f"Tokens: {tin:,} input, {tout:,} output; cost at the standard price "
          f"${price['input']:.2f} / ${price['output']:.2f} per million tokens (publisher-reported): "
          f"${tin / 1e6 * price['input'] + tout / 1e6 * price['output']:.4f}.", "",
          "| id | kind | patient | trial | route | calls (input / output tokens) | quotes word for word |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        calls = "; ".join(f"{c['node']} {c['usage']['input_tokens']:,} / {c['usage']['output_tokens']:,}"
                          for c in r["llm_calls"]) or "none"
        md.append(f"| {r['id']} | {r['kind']} | {r['patient']} | {r['nct_id']} | {r['route']} | {calls} | "
                  f"{'yes' if r['quotes_verbatim'] else 'NO'} |")
    for r in rows:
        a = r["answer"]
        md += ["", f"## {r['id']}: {r['question']}", "",
               f"Patient {r['patient']}, trial {r['nct_id']}. Route: {r['route']}.", ""]
        for i, att in enumerate(r["attempts"], 1):
            if att["failures"]:
                md.append(f"Draft {i} failed the checks:")
                md += [f"- {k}: {m}" for k, m in att["failures"]]
                try:
                    md += ["", "Draft " + str(i) + " answer: " + json.loads(att["raw_json"])["answer"]]
                except (TypeError, ValueError, KeyError):
                    md.append(f"Draft {i}: no usable output (stop_reason {att['stop_reason']})")
                md.append("")
        md += ["Answer:", "", "> " + a["answer"].replace("\n", "\n> "), ""]
        if a["citations"]:
            md.append("Citations:")
            md += [f"- {c['nct_id']} line {c['line_no']}: \"{c['quote']}\"" for c in a["citations"]]
            md.append("")
        if a["outcome_summary"]:
            md += ["outcome_summary (copied from match_patient by code):", "",
                   "```", a["outcome_summary"], "```", ""]
        if a["missing_information"]:
            md.append(f"missing_information ({len(a['missing_information'])} rules, filled by code):")
            md += [f"- {m['nct_id']} line {m['line_no']} [{m['field']}]: \"{m['quote']}\" ({m['reason']})"
                   for m in a["missing_information"]]
    md += comparison(params)
    (reports / "agent_eval.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return reports


# ---------------------------------------------------------------- the baseline comparison

BASELINES = {False: "reports/agent_eval_v1.json", True: "reports/agent_eval_v1_fixture.json"}
CURRENT = {False: "reports/agent_eval.json", True: "tests/fixtures/reports/agent_eval.json"}


def summarise(rows, price):
    tin = sum(c["usage"]["input_tokens"] or 0 for r in rows for c in r["llm_calls"])
    tout = sum(c["usage"]["output_tokens"] or 0 for r in rows for c in r["llm_calls"])
    fails = {}
    for r in rows:
        for a in r["attempts"]:
            for kind, _ in a["failures"]:
                fails[kind] = fails.get(kind, 0) + 1
    declined = {}
    for r in rows:
        if r["route"].startswith("declined: "):
            code = r["route"].split(": ", 1)[1]
            declined[code] = declined.get(code, 0) + 1
    return {"questions": len(rows), "first": sum(r["route"] == "passed first time" for r in rows),
            "repaired": sum(r["route"] == "passed after repair" for r in rows), "declined": declined,
            "failures": fails, "calls": sum(len(r["llm_calls"]) for r in rows), "tin": tin, "tout": tout,
            "cost": tin / 1e6 * price["input"] + tout / 1e6 * price["output"]}


def comparison(params):
    """The baseline (v1) against the current run, for each question set whose two JSON files exist."""
    price = params["agent"]["price_per_mtok"]
    md = []
    for fixture, name in ((False, "real data"), (True, "fixture")):
        base, cur = REPO_ROOT / BASELINES[fixture], REPO_ROOT / CURRENT[fixture]
        if not (base.exists() and cur.exists()):
            continue
        b_rows, c_rows = json.loads(base.read_text()), json.loads(cur.read_text())
        bv = b_rows[0].get("prompt_version", "v1") if b_rows else "v1"
        cv = c_rows[0].get("prompt_version", "v1") if c_rows else "v1"
        if bv == cv:
            continue
        b, c = summarise(b_rows, price), summarise(c_rows, price)
        fmt = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "none"   # noqa: E731
        if not md:
            md += ["", f"## Prompt {bv} compared with {cv}", "",
                   f"Measured from `{BASELINES[False]}`, `{BASELINES[True]}`, `{CURRENT[False]}` and "
                   f"`{CURRENT[True]}` (regenerate the last with `python src/eligo/agent_eval.py --fixture`). "
                   "Check failures count every draft the checks refused, including drafts that a repair fixed."]
        md += ["", f"{name.capitalize()}:", "", f"| | {bv} | {cv} |", "|---|---|---|",
               f"| questions | {b['questions']} | {c['questions']} |",
               f"| passed first time | {b['first']} | {c['first']} |",
               f"| passed after repair | {b['repaired']} | {c['repaired']} |",
               f"| declined | {fmt(b['declined'])} | {fmt(c['declined'])} |",
               f"| check failures (drafts) | {fmt(b['failures'])} | {fmt(c['failures'])} |",
               f"| LLM calls | {b['calls']} | {c['calls']} |",
               f"| input tokens | {b['tin']:,} | {c['tin']:,} |",
               f"| output tokens | {b['tout']:,} | {c['tout']:,} |",
               f"| cost | ${b['cost']:.4f} | ${c['cost']:.4f} |",
               "", f"| id | {bv} route | {cv} route |", "|---|---|---|"]
        routes = {r["id"]: r["route"] for r in b_rows}
        md += [f"| {r['id']} | {routes.get(r['id'], 'not asked')} | {r['route']} |" for r in c_rows]
    return md


def main():
    args = parse_args(lambda ap: (
        ap.add_argument("--estimate", action="store_true", help="build the requests and estimate cost; no API"),
        ap.add_argument("--record", action="store_true", help="call the API for questions not yet recorded")))
    params = load_params(fixture=args.fixture)
    if args.estimate:
        estimate(params)
        return
    rows = run_all(params, "record" if args.record else None)
    reports = write_report(params, rows)
    print(f"wrote {reports / 'agent_eval.md'} and agent_eval.json; agent ledger {agent_ledger_path(params)}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
