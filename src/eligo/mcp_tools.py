"""Part 6, the tools: one gate for every call, and the six read-only tools behind it.

EligoTools.call(tool, arguments) is the only way in. For every call, in this order:
    1. make a call_id
    2. tool not one of the six                   -> Refusal unknown_tool
    3. arguments fail the tool's input model     -> Refusal invalid_input
    4. run the tool; the tool may refuse          -> Refusal invalid_input | not_found | not_extracted |
                                                     patient_deceased
    5. anything else goes wrong                   -> ToolError (never confused with a refusal)
    6. write exactly one ledger row (ok, refused or error) and return the result; result and row
       carry the same call_id

Nothing here writes data or decides eligibility: data comes from mcp_data.EligoData (read-only) and
matching is eligo.match.match(). The ledger is the only thing written.
"""

import time

from pydantic import ValidationError

from eligo import mcp_contracts as c
from eligo.config import load_params
from eligo.mcp_data import EligoData, UnknownConditionLabel
from eligo.mcp_ledger import Ledger


class Refuse(Exception):
    """Raised inside a tool to refuse the call with one of the five refusal codes."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _validation_message(exc):
    parts = []
    for e in exc.errors():
        loc = ".".join(str(p) for p in e["loc"])
        parts.append(f"{loc}: {e['msg']}" if loc else e["msg"])
    return "; ".join(parts)


class EligoTools:
    def __init__(self, data, ledger):
        self.data, self.ledger = data, ledger
        self._handlers = {
            "get_trial": self._get_trial,
            "get_criteria": self._get_criteria,
            "get_rules": self._get_rules,
            "get_patient_summary": self._get_patient_summary,
            "match_patient": self._match_patient,
            "search_criteria": self._search_criteria,
        }
        assert tuple(self._handlers) == c.TOOL_NAMES

    @classmethod
    def from_params(cls, fixture=False):
        params = load_params(fixture=fixture)
        data = EligoData(params)
        return cls(data, Ledger.from_params(params, data.snapshot_id))

    # ---------------------------------------------------------------- the gate

    def call(self, tool, arguments=None, caller=None):
        """Run one tool call through the gate. Returns the output model, a Refusal or a ToolError."""
        t0 = time.perf_counter()
        call_id = self.ledger.new_call_id()
        arguments = dict(arguments or {})
        n_items = None
        try:
            if tool not in c.TOOLS:
                raise Refuse("unknown_tool", f"{tool!r} is not one of the six tools: {', '.join(c.TOOL_NAMES)}")
            in_model, out_model = c.TOOLS[tool]
            try:
                inp = in_model.model_validate(arguments)
            except ValidationError as e:
                raise Refuse("invalid_input", _validation_message(e)) from None
            payload, n_items = self._handlers[tool](inp)
            result = out_model(snapshot_id=self.data.snapshot_id, call_id=call_id, **payload)
            outcome, refusal_code, error_type = "ok", None, None
        except Refuse as r:
            result = c.Refusal(code=r.code, message=r.message, call_id=call_id)
            outcome, refusal_code, error_type, n_items = "refused", r.code, None, None
        except Exception as e:   # a server fault: reported as an error, never as a refusal
            result = c.ToolError(error_type=type(e).__name__, message=str(e)[:500], call_id=call_id)
            outcome, refusal_code, error_type, n_items = "error", None, type(e).__name__, None
        response_json = result.model_dump_json()
        self.ledger.record(call_id=call_id, tool=tool, arguments=arguments, outcome=outcome,
                           response_json=response_json, latency_ms=(time.perf_counter() - t0) * 1000,
                           caller=caller, refusal_code=refusal_code, error_type=error_type, n_items=n_items)
        return result

    # ---------------------------------------------------------------- shared checks

    def _need_trial(self, nct_id):
        if not self.data.trial_exists(nct_id):
            raise Refuse("not_found", f"{nct_id} is not in snapshot {self.data.snapshot_id}")

    def _need_extracted(self, nct_id):
        self._need_trial(nct_id)
        if not self.data.is_extracted(nct_id):
            raise Refuse("not_extracted", f"{nct_id} is in the snapshot but has no extracted rules or coverage")

    def _need_living_patient(self, patient_id):
        p = self.data.patient(patient_id)
        if p is None:
            raise Refuse("not_found", f"patient {patient_id!r} is not in the patient files")
        if p.get("DEATHDATE"):
            raise Refuse("patient_deceased", f"patient {patient_id[:8]} is deceased; deceased patients are not screened")
        return p

    def _limit(self, value, default_key, max_key):
        maximum = self.data.defaults[max_key]
        if value is not None and value > maximum:
            raise Refuse("invalid_input", f"limit {value} is above the maximum {maximum} (params.yaml mcp.{max_key})")
        return value or self.data.defaults[default_key]

    # ---------------------------------------------------------------- the six tools (each returns payload, n_items)

    def _get_trial(self, inp):
        t = self.data.trial(inp.nct_id)
        if t is None:
            raise Refuse("not_found", f"{inp.nct_id} is not in snapshot {self.data.snapshot_id}")
        return t, 1

    def _get_criteria(self, inp):
        limit = self._limit(inp.limit, "criteria_page_size", "criteria_page_max")
        self._need_trial(inp.nct_id)
        out = self.data.criteria(inp.nct_id, inp.section, inp.include_non_criteria, inp.include_raw, limit, inp.offset)
        return out, len(out["lines"])

    def _get_rules(self, inp):
        self._need_extracted(inp.nct_id)
        out = self.data.rules_for(inp.nct_id, inp.line_category)
        return out, out["n_rules"]

    def _get_patient_summary(self, inp):
        self._need_living_patient(inp.patient_id)
        return self.data.patient_summary(inp.patient_id), 1

    def _match_patient(self, inp):
        if inp.nct_id is not None:
            self._need_extracted(inp.nct_id)
        if inp.patient_id is not None:
            patient = self._need_living_patient(inp.patient_id)
            conds = [x for x in self.data.conditions if x["PATIENT"] == inp.patient_id]
            label = inp.patient_id[:8]
        else:
            p = inp.patient
            try:
                patient, conds = self.data.build_inline_patient(p.age_years, p.sex, p.current_conditions,
                                                                p.past_conditions)
            except UnknownConditionLabel as e:
                raise Refuse("invalid_input", str(e)) from None
            label = f"new patient, {p.age_years}, {p.sex}"
        out = self.data.match(patient, conds, inp.nct_id, inp.include_reasons)
        return {"patient_label": label, **out}, out["n_trials"]

    def _search_criteria(self, inp):
        limit = self._limit(inp.limit, "search_limit", "search_limit_max")
        for nct in inp.nct_ids or []:
            self._need_extracted(nct)
        out = self.data.search(inp.query, inp.section, inp.nct_ids, limit)
        return out, out["n_hits"]
