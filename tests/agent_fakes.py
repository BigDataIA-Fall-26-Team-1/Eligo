"""Fakes for the Part 7 agent tests: MCP tools that follow mcp_contracts exactly, and a scripted model.

Nothing here reads data files, calls an API or needs a key. The trials and patients are constructed
for the tests (NCT0000000x ids do not exist in the registry).
"""

import copy
import hashlib
import json
import uuid

from eligo import mcp_contracts as c
from eligo.agent import ModelReply

# ---------------------------------------------------------------- constructed data

ALIVE = "aaaaaaaa-0000-0000-0000-000000000001"
DECEASED = "dddddddd-0000-0000-0000-000000000002"
NO_SEX = "cccccccc-0000-0000-0000-000000000003"

T1, T2, T_NOT_EXTRACTED = "NCT00000001", "NCT00000002", "NCT00000003"

LINES = {
    T1: [
        (1, "inclusion", "Age 18 to 75 years", "rule"),
        (2, "inclusion", "Diagnosis of type 2 diabetes mellitus", "rule"),
        (3, "inclusion", "HbA1c between 7.0% and 10.5%", "rule"),
        (4, "exclusion", "Pregnant or breastfeeding women", "rule"),
        (5, "inclusion", "Participants who were eligible for the prior study may enrol", "decline:subjective"),
        (6, "exclusion", "History of heart failure", "rule"),
    ],
    T2: [(1, "inclusion", "Age 18 years or older", "rule")],
    T_NOT_EXTRACTED: [(1, "inclusion", "Adults with asthma", None)],
}

RULE_RESULTS = {
    T1: [
        (1, 0, "age", "pass", "age 60 is within 18 to 75 years", "Age 18 to 75 years"),
        (2, 0, "condition", "pass", "patient has 44054006 Diabetes mellitus type 2", "type 2 diabetes mellitus"),
        (3, 0, "lab", "unknown", "lab values are not checked yet", "HbA1c between 7.0% and 10.5%"),
        (4, 0, "pregnancy", "unknown", "pregnancy is not checked yet", "Pregnant or breastfeeding women"),
        (6, 0, "condition", "fail", "patient has 84114007 Heart failure", "heart failure"),
    ],
    T2: [(1, 0, "age", "pass", "age 60 is 18 years or older", "Age 18 years or older")],
}
ROLLUPS = {T1: "excluded", T2: "possible_match"}

COVERAGE = {"lines_in": 6, "rule_lines": 5, "low_confidence_lines": 0, "declined_lines": 1, "triaged_lines": 0,
            "refused_lines": 0, "not_a_criterion_lines": 0, "manual_review_lines": 1}


def _trial_match(nct, include_reasons):
    rr = [dict(zip(("line_no", "rule_index", "field", "outcome", "reason", "source_span"), r))
          for r in RULE_RESULTS[nct]]
    n = {o: sum(r["outcome"] == o for r in rr) for o in ("pass", "fail", "unknown")}
    cov = dict(COVERAGE, lines_in=len(LINES[nct]), rule_lines=len(rr), manual_review_lines=len(LINES[nct]) - len(rr))
    return {"nct_id": nct, "rollup": ROLLUPS[nct], "n_pass": n["pass"], "n_fail": n["fail"],
            "n_unknown": n["unknown"], "rules_evaluated": len(rr), "coverage": cov,
            "evidence": f"{len(rr)} rules checked; {cov['manual_review_lines']} lines need manual review",
            "rule_results": rr if include_reasons else None}


class Refuse(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


class FakeTools:
    """The six tools with the real gate's behaviour: input models, refusal codes and output models from
    mcp_contracts. fail_tool makes one tool raise (reported as a ToolError, like the real gate)."""

    def __init__(self, page_size_max=500, fail_tool=None):
        self.calls = []
        self.page_size_max = page_size_max
        self.fail_tool = fail_tool

    async def call(self, tool, arguments):
        call_id = uuid.uuid4().hex
        self.calls.append((tool, copy.deepcopy(arguments), call_id))
        try:
            if tool not in c.TOOLS:
                raise Refuse("unknown_tool", f"{tool!r} is not one of the six tools")
            in_model, out_model = c.TOOLS[tool]
            try:
                inp = in_model.model_validate(arguments)
            except Exception as e:
                raise Refuse("invalid_input", str(e)[:200]) from None
            if tool == self.fail_tool:
                raise RuntimeError(f"{tool} failed")
            payload = getattr(self, "_" + tool)(inp)
            result = out_model(snapshot_id="TEST", call_id=call_id, **payload)
        except Refuse as r:
            result = c.Refusal(code=r.code, message=r.message, call_id=call_id)
        except Exception as e:
            result = c.ToolError(error_type=type(e).__name__, message=str(e), call_id=call_id)
        return json.loads(result.model_dump_json())

    # ---------- checks shared by the tools (same codes as mcp_tools.EligoTools)

    @staticmethod
    def _need_trial(nct):
        if nct not in LINES:
            raise Refuse("not_found", f"{nct} is not in snapshot TEST")

    def _need_extracted(self, nct):
        self._need_trial(nct)
        if nct not in RULE_RESULTS:
            raise Refuse("not_extracted", f"{nct} is in the snapshot but has no extracted rules or coverage")

    @staticmethod
    def _need_living(pid):
        if pid not in (ALIVE, DECEASED, NO_SEX):
            raise Refuse("not_found", f"patient {pid!r} is not in the patient files")
        if pid == DECEASED:
            raise Refuse("patient_deceased", f"patient {pid[:8]} is deceased; deceased patients are not screened")

    # ---------- the six tools

    def _get_trial(self, inp):
        self._need_trial(inp.nct_id)
        return {"nct_id": inp.nct_id, "brief_title": f"Test trial {inp.nct_id[-1]}", "official_title": None,
                "overall_status": "RECRUITING", "study_type": "INTERVENTIONAL", "phases": ["PHASE2"], "sex": "ALL",
                "healthy_volunteers": False, "std_ages": ["ADULT"], "min_age_raw": "18 Years",
                "max_age_raw": "75 Years", "min_age_years": 18.0, "max_age_years": 75.0, "max_age_unbounded": False,
                "last_update_post_date": "2026-11-01", "has_criteria": True, "conditions": ["Type 2 Diabetes"],
                "mesh_conditions": [], "n_sites": 1,
                "extraction_status": "extracted" if inp.nct_id in RULE_RESULTS else "not_extracted"}

    def _get_criteria(self, inp):
        if inp.limit is not None and inp.limit > self.page_size_max:
            raise Refuse("invalid_input", f"limit {inp.limit} is above the maximum {self.page_size_max}")
        self._need_trial(inp.nct_id)
        limit = inp.limit or 200
        rows = LINES[inp.nct_id]
        page = rows[inp.offset:inp.offset + limit]
        extracted = inp.nct_id in RULE_RESULTS
        return {"nct_id": inp.nct_id, "extraction_status": "extracted" if extracted else "not_extracted",
                "coverage": _trial_match(inp.nct_id, False)["coverage"] if extracted else None,
                "total_lines": len(rows), "offset": inp.offset, "limit": limit,
                "has_more": inp.offset + limit < len(rows),
                "lines": [{"line_no": n, "section": sec, "section_qualifier": None, "kind": "star", "depth": 0,
                           "parent_line_no": None, "text": text, "raw_text": None, "category": cat,
                           "category_detail": None} for n, sec, text, cat in page]}

    def _get_rules(self, inp):
        self._need_extracted(inp.nct_id)
        return {"nct_id": inp.nct_id, "extraction_status": "extracted", "prompt_version": "v1",
                "model_id": "claude-haiku-5-5", "n_rules": 0, "rules": []}

    def _get_patient_summary(self, inp):
        self._need_living(inp.patient_id)
        return {"patient_id": inp.patient_id, "short_id": inp.patient_id[:8], "age_years": 60,
                "sex": "unknown" if inp.patient_id == NO_SEX else "male", "reference_date": "2026-12-01",
                "mapped_conditions": [{"snomed_code": "44054006", "description": "Diabetes mellitus type 2",
                                       "active": True},
                                      {"snomed_code": "84114007", "description": "Heart failure", "active": True}]}

    def _match_patient(self, inp):
        if inp.nct_id is not None:
            self._need_extracted(inp.nct_id)
        if inp.patient_id is not None:
            self._need_living(inp.patient_id)
            label = inp.patient_id[:8]
        else:
            label = f"new patient, {inp.patient.age_years}, {inp.patient.sex}"
        ncts = [inp.nct_id] if inp.nct_id else sorted(RULE_RESULTS)
        reasons = True if inp.include_reasons is None else inp.include_reasons
        trials = [_trial_match(n, reasons) for n in ncts]
        counts = {}
        for t in trials:
            counts[t["rollup"]] = counts.get(t["rollup"], 0) + 1
        return {"patient_label": label, "reference_date": "2026-12-01", "n_trials": len(trials),
                "rollup_counts": counts, "trials": trials}

    def _search_criteria(self, inp):
        return {"query": inp.query, "scope": "extracted", "n_hits": 0, "truncated": False, "hits": []}


# ---------------------------------------------------------------- the scripted model

def draft(answer, citations=(), declined=False, decline_reason=None):
    return {"answer": answer, "citations": [dict(zip(("nct_id", "line_no", "quote"), x)) for x in citations],
            "declined": declined, "decline_reason": decline_reason}


GOOD = draft('Line 6 failed: the trial excludes "History of heart failure" and the patient has heart failure. '
             'The HbA1c rule is unknown because lab values are not checked yet.',
             [(T1, 6, "History of heart failure"), (T1, 3, "HbA1c between 7.0% and 10.5%")])
BAD_CITATION = draft('The trial excludes "a history of cardiac failure".', [(T1, 6, "a history of cardiac failure")])


class ScriptedModel:
    """Returns the scripted replies in order. A reply is an AgentDraft dict, a raw JSON string, or None
    (a cut-off answer with no tool call). Every request is kept for the tests to inspect."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def complete(self, messages):
        self.requests.append(copy.deepcopy(messages))
        if not self.replies:
            raise AssertionError("the model was called more often than scripted")
        reply = self.replies.pop(0)
        key = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
        usage = {"input_tokens": 1000 + len(self.requests), "output_tokens": 50,
                 "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        if reply is None:
            return ModelReply(raw_json=None, content=[{"type": "text", "text": "..."}], usage=usage, key=key,
                              from_cache=True, stop_reason="max_tokens", model_id="fake")
        raw = reply if isinstance(reply, str) else json.dumps(reply)
        n = len(self.requests)
        content = [{"type": "tool_use", "id": f"toolu_{n}", "name": "record_agent_draft", "input": json.loads(raw)}]
        return ModelReply(raw_json=raw, content=content, usage=usage, key=key, from_cache=True,
                          stop_reason="tool_use", model_id="fake")


SETTINGS = {"max_repairs": 1, "max_trials_in_detail": 10, "criteria_page_size": 500}
