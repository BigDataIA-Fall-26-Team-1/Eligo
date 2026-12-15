"""Labels and tables for the app (app/streamlit_app.py). Plain functions over the API's JSON: no Streamlit, no
HTTP, no pandas, so tests/test_app.py checks each one directly.

One set of labels is used everywhere a result is named (counters, section headings, tables), and no label says a
patient is eligible: Eligo gives pass, fail or unknown per rule, and a coordinator decides.
"""

from collections import Counter, defaultdict

ROLLUP_ORDER = ("possible_match", "possible_needs_info", "excluded", "no_rules")
ROLLUP_LABELS = {
    "possible_match": "Possible match",
    "possible_needs_info": "Needs information",
    "excluded": "Excluded",
    "no_rules": "Review manually",
}
ROLLUP_HELP = {
    "possible_match": "No rule failed and none is unknown. A coordinator still reviews it, and the lines without a "
                      "rule still need a manual read.",
    "possible_needs_info": "No rule failed, but at least one could not be checked from the record.",
    "excluded": "At least one rule failed.",
    "no_rules": "None of this trial's lines became a rule the code can check. Read the criteria by hand.",
}
OUTCOME_LABELS = {"pass": "Meets", "fail": "Does not meet", "unknown": "Not checked: needs information"}
OP_SYMBOL = {"gte": ">=", "gt": ">", "lte": "<=", "lt": "<", "eq": "=", "present": "present", "absent": "absent"}

# The three demo pairs from the Parts 4-5 document (patient ids are prefixes). Copied from eligo.demo_data,
# which the app no longer imports.
DEMO_PAIRS = [
    ("144c2edf", "NCT07467460", "Possible match resting on one rule"),
    ("08917fa9", "NCT07083336", "Same trial, non-diabetic patient: excluded"),
    ("75d6a35c", "NCT07083336", "Same trial, diabetic patient: needs information"),
]

# What happened to a criteria line (reports/coverage.csv category), in plain words.
LINE_LABELS = {
    "rule": "Rule: used in matching",
    "low_confidence": "Rule with low confidence: held for a person to review, not used",
    "not_a_criterion": "Not a criterion (heading or blank)",
}
DECLINE_LABELS = {   # decline:<code>, the model said no rule can be written
    "subjective": "needs a clinician's judgement",
    "ambiguous": "the wording is ambiguous",
    "administrative": "administrative, not about the patient's health",
    "not_patient_criterion": "not about the patient",
    "out_of_catalog": "asks for something Eligo cannot check",
}
REFUSED_LABELS = {   # schema_refused:<code>, the contract rejected the model's answer
    "both_rule_and_decline": "the model gave a rule and a decline for the same line",
    "span_not_found": "the quoted text is not in the line",
    "malformed": "the model's answer had the wrong form",
    "bad_unit": "the unit was not recognised",
}
TRIAGED_LABELS = {   # set aside before or after extraction (match.TRIAGED)
    "none_declared": "the line says there are none",
    "no_section_heading": "not under an inclusion or exclusion heading",
    "non_patient_population": "about people other than the patient",
    "cohort_specific": "applies to one cohort or arm only",
    "inclusion_disjunction": "an either/or inclusion list (matching does not handle OR yet)",
    "not_recorded": "no record from the pipeline",
}
# The agent's decline codes (Part 7, agent_contracts.DECLINE_CODES), in plain words.
AGENT_DECLINE_LABELS = {
    "eligibility_question": "The question asks for an eligibility decision. Eligo does not decide; the coordinator does.",
    "out_of_scope": "The question is outside what the agent explains.",
    "invalid_output": "The agent's answer did not have the required form.",
    "citation_failed": "The agent's answer quoted text that is not in the criteria.",
    "decision_language": "The agent's answer stated an eligibility decision.",
    "rollup_mismatch": "The agent's answer disagreed with the matching results.",
    "coverage_not_stated": "The agent's answer did not say how many trials it covered.",
    "tool_refused:not_found": "The patient or trial was not found.",
    "tool_refused:invalid_input": "The patient or question was not accepted.",
    "tool_refused:not_extracted": "This trial's criteria have not been extracted.",
    "tool_refused:patient_deceased": "Deceased patients are left out of matching.",
    "tool_error": "A data tool failed.",
}
ASK_FIELDS = ("lab_range", "pregnancy", "medication_within", "procedure_within")


def plural(n, word, many=None):
    n = int(n)
    return f"{n} {word if n == 1 else (many or word + 's')}"


def cut(text, limit=80):
    """Shorten at a word boundary, never inside a word."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    head = text[:limit + 1].rsplit(" ", 1)[0] if " " in text[:limit + 1] else text[:limit]
    return head.rstrip(" ,;:.-") + "..."


def evidence_text(trial):
    """'1 rule checked; 2 lines need manual review' from one screened trial."""
    manual = (trial.get("coverage") or {}).get("manual_review_lines", 0)
    verb = "needs" if int(manual) == 1 else "need"
    return f"{plural(trial['rules_evaluated'], 'rule')} checked; {plural(manual, 'line')} {verb} manual review"


def line_label(category, detail=None):
    c = category or "not_recorded"
    if c in LINE_LABELS:
        return LINE_LABELS[c]
    kind, _, code = c.partition(":")
    if kind == "decline":
        return "Declined by the model: " + DECLINE_LABELS.get(code, code.replace("_", " "))
    if kind == "schema_refused":
        return "Refused by the contract: " + REFUSED_LABELS.get(code, code.replace("_", " "))
    return "Set aside, not sent to matching: " + TRIAGED_LABELS.get(c, c.replace("_", " "))


def agent_decline_label(code):
    code = code or ""
    if code in AGENT_DECLINE_LABELS:
        return AGENT_DECLINE_LABELS[code]
    if code.startswith("tool_error"):
        return AGENT_DECLINE_LABELS["tool_error"]
    if code.startswith("tool_refused:"):
        return "The screening data could not be read: " + code.split(":", 1)[1].replace("_", " ") + "."
    return code.replace("_", " ")


def format_rule(r):
    """One rule as short text, e.g. 'age >= 18 years' or 'lab HbA1c <= 10.5 %' (same as demo_data.format_rule)."""
    f, op = r.get("field"), OP_SYMBOL.get(r.get("op"), r.get("op") or "")
    val = r.get("value_text") if r.get("value_text") not in (None, "") else r.get("value_number")
    if isinstance(val, float) and val == int(val):
        val = int(val)
    unit = r.get("unit") or ""
    if f == "lab_range":
        text = f"lab {r.get('item') or ''} {op} {val} {unit}"
    elif f in ("medication_within", "procedure_within"):
        w = r.get("window")
        text = f"{f.split('_')[0]} {val} {op}" + (f" within {w:g} {unit}" if w is not None and w == w else "")
    elif f == "pregnancy":
        text = f"pregnancy {op}"
    else:
        text = f"{f} {op} {'' if val is None else val} {unit}"
    return " ".join(text.split())


# ---------- screening results

def rollup_counts(trials):
    c = Counter(t["rollup"] for t in trials)
    return {r: c.get(r, 0) for r in ROLLUP_ORDER}


def group_trials(trials):
    """rollup -> trials, in ROLLUP_ORDER, empty groups left out."""
    g = defaultdict(list)
    for t in sorted(trials, key=lambda t: t["nct_id"]):
        g[t["rollup"]].append(t)
    return [(r, g[r]) for r in ROLLUP_ORDER if g[r]]


def rule_rows(trial):
    """Per-rule evidence for one screened trial."""
    return [{"line": x["line_no"], "section": x.get("section") or "", "rule": format_rule(x),
             "outcome": OUTCOME_LABELS[x["outcome"]], "reason": x["reason"], "criterion (quoted)": x["source_span"]}
            for x in sorted(trial.get("rule_results") or [], key=lambda x: (x["line_no"], x["rule_index"]))]


def lines_not_used(coverage):
    c = coverage or {}
    return (f"Lines not used in matching: {c.get('declined_lines', 0)} declined by the model, "
            f"{c.get('low_confidence_lines', 0)} low confidence, {c.get('triaged_lines', 0)} set aside, "
            f"{c.get('refused_lines', 0)} refused by the contract.")


def _need(x):
    """(group, label) for one unknown rule: 'ask' if a person can find it out, 'not_checkable' otherwise."""
    f = x.get("field")
    if f == "lab_range":
        return "ask", f"Lab result: {x.get('item') or 'unnamed lab'}"
    if f == "pregnancy":
        return "ask", "Pregnancy status"
    if f == "medication_within":
        return "ask", f"Medication history: {x.get('value_text') or 'unnamed medication'}"
    if f == "procedure_within":
        return "ask", f"Procedure history: {x.get('value_text') or 'unnamed procedure'}"
    if f in ("age", "sex") and "not supported" not in (x.get("reason") or ""):
        return "ask", "Age" if f == "age" else "Sex"
    if f in ("condition_present", "condition_absent"):
        return "not_checkable", f"Condition not yet mapped to codes: {x.get('value_text') or ''}".strip()
    return "not_checkable", f"Rule type not supported yet: {format_rule(x)}"


def next_steps(trials):
    """What would move 'Needs information' trials forward, split in two:
    ask   - information a coordinator can get from the patient or the chart (Eligo does not read it yet)
    not_checkable - rules Eligo cannot check at all yet (a person reads the quoted criterion)
    Each row counts the trials waiting on that item; other unknowns in the same trial may still remain."""
    need = {"ask": defaultdict(set), "not_checkable": defaultdict(set)}
    for t in trials:
        if t["rollup"] != "possible_needs_info":
            continue
        for x in t.get("rule_results") or []:
            if x["outcome"] == "unknown":
                group, label = _need(x)
                need[group][label].add(t["nct_id"])
    out = {}
    for group, items in need.items():
        rows = [{"information": k, "trials waiting on it": len(v), "trials": ", ".join(sorted(v))}
                for k, v in items.items()]
        out[group] = sorted(rows, key=lambda r: (-r["trials waiting on it"], r["information"]))
    return out["ask"], out["not_checkable"]


def recorded_for(recorded, kw, nct_id):
    """The recorded questions (GET /questions, recorded) for this patient and trial; nct_id None means a question
    about every trial. kw is what was screened: {"patient_id": ...} or {"patient": {...typed in...}}."""
    pid, typed = kw.get("patient_id"), kw.get("patient")
    return [r["question"] for r in recorded if r["nct_id"] == nct_id
            and ((pid is not None and r["patient_id"] == pid)
                 or (typed is not None and r["typed_in_patient"] is not None
                     and {**{"current_conditions": [], "past_conditions": []}, **r["typed_in_patient"]} == typed))]


def recorded_pairs(recorded):
    """Where recorded answers exist, in words: '08917fa9 with NCT07083336; ...'."""
    out = []
    for r in recorded:
        if r["patient_id"]:
            who = r["patient_id"][:8]
        else:
            t = r["typed_in_patient"] or {}
            who = f"a typed-in patient ({t.get('age_years')}, {t.get('sex')})"
        pair = f"{who} with {r['nct_id'] or 'all trials'}"
        if pair not in out:
            out.append(pair)
    return "; ".join(out)


def fill_question(question, nct_id):
    """A suggested question with {nct_id} filled in; None if it needs a trial and none is chosen."""
    if "{nct_id}" in question:
        return question.replace("{nct_id}", nct_id) if nct_id else None
    return question


# ---------- trials

def trial_choice_label(trial, limit=70):
    return f"{trial['nct_id']}  {cut(trial.get('brief_title') or '', limit)}".strip()


def coverage_rows(coverage):
    """What happened to a trial's lines, as a small table."""
    c = coverage or {}
    rows = [("Rules used in matching", c.get("rule_lines", 0)),
            ("Rules with low confidence, held for review", c.get("low_confidence_lines", 0)),
            ("Declined by the model", c.get("declined_lines", 0)),
            ("Set aside, not sent to matching", c.get("triaged_lines", 0)),
            ("Refused by the contract", c.get("refused_lines", 0)),
            ("Not a criterion (heading or blank)", c.get("not_a_criterion_lines", 0))]
    out = [{"what happened": k, "lines": int(v)} for k, v in rows]
    out.append({"what happened": "Total lines", "lines": int(c.get("lines_in", 0))})
    return out


def criteria_rows(criteria, rules):
    """Every criteria line with what the pipeline did with it and the rules it became."""
    by_line = defaultdict(list)
    for r in rules:
        by_line[int(r["line_no"])].append(format_rule(r))
    return [{"line": x["line_no"], "section": x["section"], "criterion": x.get("text") or "",
             "what happened": line_label(x.get("category"), x.get("category_detail")),
             "rules extracted": "; ".join(by_line.get(int(x["line_no"]), []))}
            for x in criteria["lines"]]


def trial_view_rows(view):
    return [{"patient": p["short_id"], "age": p["age_years"], "sex": p["sex"], "result": ROLLUP_LABELS[p["rollup"]],
             "rules met": p["n_pass"], "not met": p["n_fail"], "not checked": p["n_unknown"],
             "rules checked": p["rules_evaluated"]}
            for p in view["patients"]]


# ---------- review queue

QUEUE_ROLLUPS = ("possible_match", "possible_needs_info")


def latest_decisions(decisions):
    """(patient_id, nct_id) -> the most recent decision for that pair (synthetic patients only)."""
    out = {}
    for d in sorted(decisions, key=lambda d: d["ts_utc"]):
        if d.get("patient_id"):
            out[(d["patient_id"], d["nct_id"])] = d
    return out


def review_queue(views, decisions, titles=None):
    """Every possible match and needs-information result across the trial views, with its latest decision.
    views: nct_id -> GET /trials/{nct_id}/patients body."""
    titles, latest = titles or {}, latest_decisions(decisions)
    rows = []
    for nct, view in sorted(views.items()):
        for p in view["patients"]:
            if p["rollup"] not in QUEUE_ROLLUPS:
                continue
            d = latest.get((p["patient_id"], nct))
            rows.append({"patient_id": p["patient_id"], "patient": p["short_id"], "age": p["age_years"],
                         "sex": p["sex"], "nct_id": nct, "trial": cut(titles.get(nct) or "", 60),
                         "result": ROLLUP_LABELS[p["rollup"]], "rollup": p["rollup"],
                         "rules met": p["n_pass"], "not checked": p["n_unknown"],
                         "status": {"confirm": "Confirmed", "reject": "Rejected"}[d["decision"]] if d else "Waiting",
                         "reviewer": d["reviewer"] if d else "", "decided (UTC)": d["ts_utc"][:16].replace("T", " ") if d else "",
                         "note": d["note"] if d else ""})
    rows.sort(key=lambda r: (r["status"] != "Waiting", QUEUE_ROLLUPS.index(r["rollup"]), r["nct_id"], r["patient"]))
    return rows


def decision_rows(decisions):
    return [{"time (UTC)": d["ts_utc"][:19].replace("T", " "), "reviewer": d["reviewer"],
             "patient": (d.get("patient_id") or "")[:8] or "typed-in patient", "trial": d["nct_id"],
             "decision": {"confirm": "Confirmed", "reject": "Rejected"}[d["decision"]], "note": d.get("note", "")}
            for d in sorted(decisions, key=lambda d: d["ts_utc"], reverse=True)]
