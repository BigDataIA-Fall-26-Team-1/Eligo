"""Part 7: the Eligo agent. Explains screening results to a clinical research coordinator.

The agent answers a coordinator's question about one patient and one trial, or one patient across the
extracted trials: why a rule failed, what is missing, what to collect next. It never decides eligibility.

Public contract (Preksha's FastAPI calls this for GET /screen/{id}/why):

    explain(patient, nct_id=None, question=DEFAULT_QUESTION, ...) -> AgentAnswer      (synchronous)
    await aexplain(...) -> AgentAnswer                                                   (inside an event loop)

    patient    a patient_id (full Synthea Id) or an inline patient dict
               {age_years, sex, current_conditions, past_conditions} (mcp_contracts.InlinePatient)
    nct_id     one trial (NCT + 8 digits), or None for every extracted trial
    question   the coordinator's question, in plain words

    The result is always an AgentAnswer (agent_contracts.py); the agent does not raise for a bad
    patient, trial or question, it declines. It raises ValueError only for an empty question or a
    patient that is neither a string nor a dict.
        run_id               joins the answer to its rows in the agent ledger (one row per LLM call)
        answer, citations    the LLM's explanation; every quote is word for word in get_criteria
        outcome_summary      copied by code from match_patient, one line per trial (never the LLM's words)
        missing_information  what to collect next, built by code from the rules match_patient left
                             unknown; a list for the coordinator, not a question (the agent never waits)
        declined, decline_reason   see agent_contracts.DECLINE_CODES

Graph (LangGraph; every node is plain code except explain and repair, which make one LLM call each):

    guard            an eligibility question ("is this patient eligible?") declines here, before any
                     tool or LLM call, with the fixed message agent_contracts.ELIGIBILITY_DECLINE_MESSAGE
    load_context     get_patient_summary (patient_id only); for one trial, get_trial and get_criteria
    screen           match_patient with per-rule reasons; for every extracted trial, the trials shown in
                     detail are ordered possible_match, possible_needs_info, excluded, no_rules (then
                     nct_id), at most agent.max_trials_in_detail, and get_criteria is read for each
    ask_coordinator  only if a rule is unknown: builds missing_information (what to collect next) from
                     match_patient's unknown rules. It does not pause for input.
    explain          one LLM call; the model returns an AgentDraft through one forced tool call
    check_citations  plain code: the draft's form, every quote word for word in the cited get_criteria
                     line, and no decision language in the agent's own words
    repair           at most agent.max_repairs (1) more LLM call, listing exactly what failed
    respond          the AgentAnswer
    decline          a fixed message; outcome_summary and missing_information are still filled if
                     match_patient ran

Data comes only from the six MCP tools (Part 6). The LLM sees tool outputs with call_id removed, as
canonical JSON, so the request (and the record/replay cache key) is the same on every run.

LangSmith tracing is off unless LANGSMITH_TRACING is set before this module is imported; no run
leaves the machine by default.

Phase 2 (this file): tools and model are passed in (tests use fakes that follow mcp_contracts exactly).
Phase 3 wires the in-process MCP client and the record/replay LLM client.
"""

import os

os.environ.setdefault("LANGSMITH_TRACING", "false")
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")

import json  # noqa: E402
import operator  # noqa: E402
import uuid  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Annotated, Protocol, TypedDict  # noqa: E402

import anyio  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from eligo import agent_checks as checks  # noqa: E402
from eligo.agent_contracts import DECLINE_MESSAGES, AgentAnswer, AgentDraft  # noqa: E402

DEFAULT_QUESTION = "Why did this patient get this result, what is missing, and what should I collect next?"
ROLLUP_ORDER = {"possible_match": 0, "possible_needs_info": 1, "excluded": 2, "no_rules": 3}
SETTINGS_KEYS = ("max_repairs", "max_trials_in_detail", "criteria_page_size")


# ---------------------------------------------------------------- what the agent is given

class Tools(Protocol):
    """The six MCP tools. Returns the call's structured content: the output model, a Refusal
    ({"refused": true, "code", ...}) or a ToolError ({"error": true, "error_type", ...}), as a dict."""
    async def call(self, tool: str, arguments: dict) -> dict: ...


@dataclass(frozen=True)
class ModelReply:
    raw_json: str | None   # the forced tool call's input as JSON; None if the model refused or was cut off
    content: list          # the assistant message content blocks, as dicts (the repair turn needs them)
    usage: dict            # input_tokens, output_tokens, cache_creation_input_tokens, cache_read_input_tokens
    key: str               # the record/replay cache key
    from_cache: bool
    stop_reason: str | None = None
    model_id: str | None = None


class Model(Protocol):
    """One LLM call: the conversation so far -> the model's reply. The client owns the system prompt,
    the AgentDraft tool schema and the forced tool_choice."""
    def complete(self, messages: list[dict]) -> ModelReply: ...


@dataclass
class RunResult:
    answer: AgentAnswer
    trace: list[str]        # node and tool events, without call_ids or timings (two replays compare equal)
    mcp_calls: list[dict]   # tool, arguments, outcome, call_id
    llm_calls: list[dict]   # the agent ledger rows of this run
    state: dict = field(repr=False, default_factory=dict)


# ---------------------------------------------------------------- state

class AgentState(TypedDict, total=False):
    run_id: str
    question: str
    patient_id: str | None
    patient: dict | None
    nct_id: str | None
    patient_summary: dict | None
    trial: dict | None
    criteria: dict           # {nct_id: [get_criteria line dicts]}, every page
    match: dict | None
    detail_trials: list[str]
    missing: list[dict]
    messages: list[dict]
    reply: ModelReply | None
    draft: dict | None
    failures: list[tuple[str, str]]   # (decline code, message) per failed check
    repairs: int
    decline: str | None      # a DECLINE_CODES value, with ":<detail>" for tool_refused and tool_error
    decline_detail: str
    answer: AgentAnswer | None
    trace: Annotated[list, operator.add]
    mcp_calls: Annotated[list, operator.add]
    llm_calls: Annotated[list, operator.add]


# ---------------------------------------------------------------- helpers

def strip_call_ids(obj):
    """A copy of a tool output without call_id at any depth (it is random per call)."""
    if isinstance(obj, dict):
        return {k: strip_call_ids(v) for k, v in obj.items() if k != "call_id"}
    if isinstance(obj, list):
        return [strip_call_ids(v) for v in obj]
    return obj


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _failed(out):
    return bool(out.get("refused") or out.get("error"))


def _tool_decline(out):
    if out.get("refused"):
        return {"decline": f"tool_refused:{out['code']}", "decline_detail": out["message"]}
    return {"decline": f"tool_error:{out.get('error_type', 'error')}", "decline_detail": out.get("message", "")}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# ---------------------------------------------------------------- the agent

class Agent:
    def __init__(self, tools: Tools, model: Model, settings: dict, ledger_path: str | Path | None = None):
        missing = [k for k in SETTINGS_KEYS if k not in settings]
        if missing:
            raise ValueError(f"agent settings are missing {missing} (params.yaml agent)")
        self.tools, self.model, self.settings = tools, model, settings
        self.ledger_path = Path(ledger_path) if ledger_path else None
        self.graph = self._build()

    # ---------- graph

    def _build(self):
        g = StateGraph(AgentState)
        for name in ("guard", "load_context", "screen", "ask_coordinator", "explain", "check_citations",
                     "repair", "respond", "decline"):
            g.add_node(name, getattr(self, name))
        g.add_edge(START, "guard")
        g.add_conditional_edges("guard", self._route_guard, ["load_context", "decline"])
        g.add_conditional_edges("load_context", self._route_declined("screen"), ["screen", "decline"])
        g.add_conditional_edges("screen", self._route_screen, ["ask_coordinator", "explain", "decline"])
        g.add_edge("ask_coordinator", "explain")
        g.add_edge("explain", "check_citations")
        g.add_conditional_edges("check_citations", self._route_check, ["respond", "repair", "decline"])
        g.add_edge("repair", "check_citations")
        g.add_edge("respond", END)
        g.add_edge("decline", END)
        return g.compile()

    @staticmethod
    def _route_guard(s):
        return "decline" if s.get("decline") else "load_context"

    @staticmethod
    def _route_declined(nxt):
        return lambda s: "decline" if s.get("decline") else nxt

    @staticmethod
    def _route_screen(s):
        if s.get("decline"):
            return "decline"
        detail = set(s["detail_trials"])
        unknown = any(r["outcome"] == "unknown" for t in s["match"]["trials"] if t["nct_id"] in detail
                      for r in t.get("rule_results") or [])
        return "ask_coordinator" if unknown else "explain"

    def _route_check(self, s):
        if s.get("decline"):
            return "decline"
        if not s["failures"]:
            return "respond"
        return "repair" if s["repairs"] < self.settings["max_repairs"] else "decline"

    # ---------- tool calls (every call is traced without its call_id)

    async def _call(self, node, tool, arguments):
        out = await self.tools.call(tool, arguments)
        outcome = "refused" if out.get("refused") else "error" if out.get("error") else "ok"
        event = f"{node}: {tool} {outcome}" + (f" {out['code']}" if outcome == "refused" else "")
        return out, {"trace": [event],
                     "mcp_calls": [{"tool": tool, "arguments": arguments, "outcome": outcome,
                                    "call_id": out.get("call_id")}]}

    async def _criteria(self, node, nct_id):
        """Every page of get_criteria for one trial. -> (lines or a failed output, state update)."""
        lines, update, offset = [], {"trace": [], "mcp_calls": []}, 0
        while True:
            out, u = await self._call(node, "get_criteria", {"nct_id": nct_id, "offset": offset,
                                                             "limit": self.settings["criteria_page_size"]})
            update["trace"] += u["trace"]
            update["mcp_calls"] += u["mcp_calls"]
            if _failed(out):
                return out, update
            lines += out["lines"]
            if not out["has_more"]:
                return lines, update
            offset += out["limit"]

    # ---------- nodes

    async def guard(self, s):
        if checks.is_eligibility_question(s["question"]):
            return {"decline": "eligibility_question", "trace": ["guard: eligibility question"]}
        return {"trace": ["guard: ok"]}

    async def load_context(self, s):
        update = {"trace": [], "mcp_calls": [], "criteria": {}}

        def add(u):
            update["trace"] += u["trace"]
            update["mcp_calls"] += u["mcp_calls"]

        if s.get("patient_id") is not None:
            out, u = await self._call("load_context", "get_patient_summary", {"patient_id": s["patient_id"]})
            add(u)
            if _failed(out):
                return {**update, **_tool_decline(out)}
            update["patient_summary"] = out
        if s.get("nct_id") is not None:
            out, u = await self._call("load_context", "get_trial", {"nct_id": s["nct_id"]})
            add(u)
            if _failed(out):
                return {**update, **_tool_decline(out)}
            update["trial"] = out
            lines, u = await self._criteria("load_context", s["nct_id"])
            add(u)
            if isinstance(lines, dict):
                return {**update, **_tool_decline(lines)}
            update["criteria"] = {s["nct_id"]: lines}
        return update

    async def screen(self, s):
        args = {"patient_id": s["patient_id"]} if s.get("patient_id") is not None else {"patient": s["patient"]}
        args.update({"nct_id": s.get("nct_id"), "include_reasons": True})
        out, update = await self._call("screen", "match_patient", args)
        if _failed(out):
            return {**update, **_tool_decline(out)}
        update["match"] = out
        if s.get("nct_id") is not None:
            update["detail_trials"] = [t["nct_id"] for t in out["trials"]]
            return update
        ranked = sorted(out["trials"], key=lambda t: (ROLLUP_ORDER.get(t["rollup"], 9), t["nct_id"]))
        detail = [t["nct_id"] for t in ranked[: self.settings["max_trials_in_detail"]]]
        update["detail_trials"] = detail
        criteria = dict(s.get("criteria") or {})
        for nct in detail:
            lines, u = await self._criteria("screen", nct)
            update["trace"] += u["trace"]
            update["mcp_calls"] += u["mcp_calls"]
            if isinstance(lines, dict):
                return {**update, **_tool_decline(lines)}
            criteria[nct] = lines
        update["criteria"] = criteria
        return update

    async def ask_coordinator(self, s):
        """Builds missing_information (what to collect next); it does not pause for input."""
        missing = checks.missing_information(s["match"], set(s["detail_trials"]))
        return {"missing": [m.model_dump() for m in missing],
                "trace": [f"ask_coordinator: {len(missing)} facts to collect"]}

    async def explain(self, s):
        messages = [{"role": "user", "content": self._context(s)}]
        return {**await self._llm("explain", s, messages), "repairs": 0}

    async def check_citations(self, s):
        reply = s["reply"]
        failures, draft = [], None
        if reply.raw_json is None:
            failures.append(("invalid_output", f"the answer was cut off or refused (stop_reason "
                                               f"{reply.stop_reason}); call the tool once with a complete answer"))
        else:
            try:
                draft = AgentDraft.model_validate_json(reply.raw_json)
            except ValidationError as e:
                failures.append(("invalid_output", "the answer does not fit the tool schema: " +
                                 "; ".join(f"{'.'.join(map(str, x['loc'])) or 'answer'}: {x['msg']}"
                                           for x in e.errors(include_url=False))))
        if draft is not None and draft.declined:
            return {"draft": draft.model_dump(), "failures": [], "decline": "out_of_scope",
                    "trace": ["check_citations: the model declined (out of scope)"]}
        if draft is not None:
            criteria = {n: {ln["line_no"]: ln["text"] for ln in lines} for n, lines in s["criteria"].items()}
            for msg in checks.check_citations(draft, criteria, self._allowed_quotes(s)):
                failures.append(("citation_failed", msg))
            for phrase in checks.decision_language(draft):
                failures.append(("decision_language", f'"{phrase}" states an eligibility decision; describe '
                                                      f"the rule results instead"))
        kinds = sorted({k for k, _ in failures}) or ["pass"]
        return {"draft": draft.model_dump() if draft else None, "failures": failures,
                "trace": [f"check_citations: {', '.join(kinds)}"]}

    async def repair(self, s):
        reply = s["reply"]
        text = ("Your answer failed these checks. Call the tool again with a corrected answer. Quote criteria "
                "word for word from <criteria>, cite the right nct_id and line_no, and do not state an "
                "eligibility decision.\n" + "\n".join(f"- {m}" for _, m in s["failures"]))
        tool_use = next((b for b in reply.content if b.get("type") == "tool_use"), None)
        messages = list(s["messages"])
        if reply.content:
            messages.append({"role": "assistant", "content": reply.content})
        if tool_use is not None:
            messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_use["id"],
                                                          "content": text, "is_error": True}]})
        else:
            messages.append({"role": "user", "content": text})
        return {**await self._llm("repair", s, messages), "repairs": s["repairs"] + 1}

    async def respond(self, s):
        draft = AgentDraft.model_validate(s["draft"])
        answer = AgentAnswer(run_id=s["run_id"], answer=draft.answer, citations=draft.citations,
                             outcome_summary=checks.outcome_summary(s["match"]),
                             missing_information=s.get("missing") or [], declined=False)
        return {"answer": answer, "trace": ["respond"]}

    async def decline(self, s):
        code = s.get("decline")
        if code is None:   # checks still failing after the last repair
            kinds = {k for k, _ in s["failures"]}
            code = next(k for k in ("invalid_output", "citation_failed", "decision_language") if k in kinds)
        base = code.split(":", 1)[0]
        match = s.get("match")
        missing = s.get("missing")
        if match is not None and missing is None:
            missing = [m.model_dump() for m in checks.missing_information(match, set(s.get("detail_trials") or []))]
        answer = AgentAnswer(run_id=s["run_id"],
                             answer=DECLINE_MESSAGES[base].format(detail=s.get("decline_detail", "")),
                             citations=[], outcome_summary=checks.outcome_summary(match) if match else None,
                             missing_information=missing or [], declined=True, decline_reason=code)
        return {"answer": answer, "trace": [f"decline: {code}"]}

    # ---------- the LLM call and its ledger row

    async def _llm(self, node, s, messages):
        reply = await anyio.to_thread.run_sync(self.model.complete, messages)
        mcp_ids = [c["call_id"] for c in s.get("mcp_calls") or [] if c["outcome"] == "ok"]
        row = {"run_id": s["run_id"], "llm_call_id": uuid.uuid4().hex, "ts_utc": _now(), "node": node,
               "model_id": reply.model_id, "cache_key": reply.key, "from_cache": reply.from_cache,
               "stop_reason": reply.stop_reason, "usage": dict(reply.usage), "mcp_call_ids": mcp_ids}
        if self.ledger_path is not None:
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.ledger_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        hit = "replay" if reply.from_cache else "recorded"
        return {"messages": messages, "reply": reply, "llm_calls": [row], "trace": [f"{node}: llm {hit}"]}

    # ---------- what the LLM sees

    def _context(self, s):
        detail = set(s["detail_trials"])
        match = strip_call_ids(s["match"])
        for t in match["trials"]:
            if t["nct_id"] not in detail:
                t["rule_results"] = None
        patient = strip_call_ids(s["patient_summary"]) if s.get("patient_summary") else {"inline": s["patient"]}
        criteria = {n: [{k: ln[k] for k in ("line_no", "section", "section_qualifier", "text", "category")}
                        for ln in s["criteria"][n]] for n in sorted(detail) if n in s["criteria"]}
        parts = [("question", s["question"]), ("patient", canonical(patient))]
        if s.get("trial"):
            parts.append(("trial", canonical(strip_call_ids(s["trial"]))))
        parts += [("screening", canonical(match)), ("criteria", canonical(criteria)),
                  ("missing_information", canonical(s.get("missing") or []))]
        return "\n".join(f"<{tag}>\n{body}\n</{tag}>" for tag, body in parts)

    @staticmethod
    def _allowed_quotes(s):
        """Strings the answer may put in double quotes besides criteria text: match_patient's own words."""
        out = set(ROLLUP_ORDER)
        for t in s["match"]["trials"]:
            for r in t.get("rule_results") or []:
                out.update((r["reason"], r["source_span"]))
        if s.get("patient_summary"):
            out.update(c["description"] for c in s["patient_summary"]["mapped_conditions"])
        elif s.get("patient"):
            out.update(s["patient"].get("current_conditions") or [])
            out.update(s["patient"].get("past_conditions") or [])
        return out

    # ---------- running

    async def arun(self, patient, nct_id=None, question=DEFAULT_QUESTION) -> RunResult:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")
        if isinstance(patient, str):
            pid, inline = patient, None
        elif isinstance(patient, dict):
            pid, inline = None, dict(patient)
        elif hasattr(patient, "model_dump"):
            pid, inline = None, patient.model_dump()
        else:
            raise ValueError("patient must be a patient_id string or an inline patient dict")
        state = {"run_id": uuid.uuid4().hex, "question": question, "patient_id": pid, "patient": inline,
                 "nct_id": nct_id, "criteria": {}, "detail_trials": [], "failures": [], "repairs": 0,
                 "trace": [], "mcp_calls": [], "llm_calls": []}
        final = await self.graph.ainvoke(state)
        return RunResult(answer=final["answer"], trace=final["trace"], mcp_calls=final["mcp_calls"],
                         llm_calls=final["llm_calls"], state=final)


# ---------------------------------------------------------------- public functions

async def aexplain(patient, nct_id=None, question=DEFAULT_QUESTION, *, tools=None, model=None, settings=None,
                   ledger_path=None) -> AgentAnswer:
    if tools is None or model is None or settings is None:
        raise NotImplementedError("Phase 2: pass tools, model and settings; the MCP and LLM clients are "
                                  "wired in Phase 3")
    agent = Agent(tools, model, settings, ledger_path)
    return (await agent.arun(patient, nct_id, question)).answer


def explain(patient, nct_id=None, question=DEFAULT_QUESTION, **kwargs) -> AgentAnswer:
    return anyio.run(lambda: aexplain(patient, nct_id, question, **kwargs))
