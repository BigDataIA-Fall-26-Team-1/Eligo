"""Labels, tables and small HTML pieces for the app (app/streamlit_app.py). Plain functions over the API's JSON: no
Streamlit, no HTTP, no pandas, so tests/test_app.py checks each one directly.

Wording rules (docs: eligo_ui_plan.md, section 5):
- one set of result labels everywhere, and no label says a patient is eligible: Eligo gives meets, does not meet or
  needs information per rule, and a person decides;
- names are written for a coordinator, not copied from data columns;
- only a short patient id, age and sex are shown, never names or other identity details.
"""

import html
from collections import Counter, defaultdict

ROLLUP_ORDER = ("possible_match", "possible_needs_info", "excluded", "no_rules")
ROLLUP_LABELS = {
    "possible_match": "Possible match",
    "possible_needs_info": "Needs information",
    "excluded": "Excluded",
    "no_rules": "Review manually",
}
ROLLUP_HELP = {
    "possible_match": "No rule failed and none is missing information. A person still reviews it, and lines that "
                      "did not become rules still need a read.",
    "possible_needs_info": "No rule failed, but at least one could not be checked from the record.",
    "excluded": "At least one rule failed.",
    "no_rules": "None of this trial's lines became a rule Eligo can check. Read the criteria by hand.",
}
ROLLUP_COLORS = {   # one colour per result, used everywhere a result appears
    "possible_match": "#1E7A4F",
    "possible_needs_info": "#A86A0B",
    "excluded": "#B0344A",
    "no_rules": "#5B6472",
}
OUTCOME_LABELS = {"pass": "Meets", "fail": "Does not meet", "unknown": "Needs information"}
OP_SYMBOL = {"gte": ">=", "gt": ">", "lte": "<=", "lt": "<", "eq": "=", "present": "present", "absent": "absent"}
SECTION_LABELS = {"inclusion": "Inclusion", "exclusion": "Exclusion"}
FIELD_LABELS = {"age": "Age", "sex": "Sex", "condition_present": "Has condition", "condition_absent": "Does not have",
                "pregnancy": "Pregnancy", "lab_range": "Lab result", "medication_within": "Medication",
                "procedure_within": "Procedure"}

# What happened to a criteria line (reports/coverage.csv category), in plain words.
LINE_GROUPS = {   # group key -> (label, one-sentence meaning), in the order they are shown
    "used": ("Used in matching", "The line became a rule, and Eligo checks it against each patient."),
    "held": ("Held back for review", "The line became a rule, but the model was unsure of it, so it is not used "
                                     "until a person checks it."),
    "person": ("Left for a person to read", "Eligo did not turn the line into a rule it can check. A coordinator "
                                            "reads the original text."),
    "heading": ("Heading or blank", "Section headings and empty lines. Nothing to check."),
}
DECLINE_LABELS = {   # decline:<code>: the model said no rule can be written
    "subjective": "it needs a clinician's judgement",
    "ambiguous": "the wording can be read more than one way",
    "administrative": "it is administrative, not about the patient's health",
    "not_patient_criterion": "it is about someone other than the patient",
    "out_of_catalog": "it asks for something Eligo cannot check yet",
}
REFUSED_LABELS = {   # schema_refused:<code>: our checks rejected the model's answer
    "both_rule_and_decline": "the model gave a rule and a refusal for the same line",
    "span_not_found": "the model quoted text that is not in the line",
    "malformed": "the model's answer was not in the required form",
    "bad_unit": "the model used a unit Eligo does not recognise",
    "unknown_field": "the model used a rule type that does not exist",
}
TRIAGED_LABELS = {   # set aside before the model saw the line
    "none_declared": "the line says there are no criteria of this kind",
    "no_section_heading": "it is not under an inclusion or exclusion heading",
    "non_patient_population": "it is about other people, such as caregivers or donors",
    "cohort_specific": "it applies to one study group only",
    "inclusion_disjunction": "it is an either/or list, which Eligo cannot check yet",
    "not_recorded": "no model answer was recorded for this line",
}
AGENT_DECLINE_LABELS = {
    "eligibility_question": "Declined: the question asks for an eligibility decision.",
    "out_of_scope": "The question is outside what the agent explains.",
    "invalid_output": "The agent's answer did not have the required form.",
    "citation_failed": "The agent's answer quoted text that is not in the criteria.",
    "decision_language": "The agent's answer stated an eligibility decision.",
    "rollup_mismatch": "The agent's answer disagreed with the matching results.",
    "coverage_not_stated": "The agent's answer did not say how many trials it covered.",
    "tool_refused:not_found": "The patient or trial was not found.",
    "tool_refused:invalid_input": "The patient or question was not accepted.",
    "tool_refused:not_extracted": "This trial's criteria have not been turned into rules yet.",
    "tool_refused:patient_deceased": "Deceased patients are left out of matching.",
    "tool_error": "A data tool failed.",
}
AGENT_MODE_TEXT = {
    "replay": "Agent mode: replay. Only questions recorded in advance can be answered.",
    "record": "Agent mode: live. Any question is answered by the model; its quotes are checked by code.",
}

# Review queue: what a coordinator records (the API stores confirm or reject).
DECISION_LABELS = {"confirm": "Advance to investigator review", "reject": "Pre-screen exclude"}
STATUS_WORDS = {"confirm": "Advanced", "reject": "Pre-screen excluded"}
REASONS = ("Failed criterion", "Missing information", "Rule looks misparsed", "Out of scope", "Other")
NCT_PATTERN = r"^NCT\d{8}$"


def esc(text):
    return html.escape(str(text if text is not None else ""))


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


def line_group(category):
    c = category or "not_recorded"
    if c == "rule":
        return "used"
    if c == "low_confidence":
        return "held"
    if c == "not_a_criterion":
        return "heading"
    return "person"


def line_label(category, detail=None):
    """What happened to one criteria line, in a full plain sentence."""
    c = category or "not_recorded"
    group = line_group(c)
    if group != "person":
        return LINE_GROUPS[group][0]
    kind, _, code = c.partition(":")
    if kind == "decline":
        why = DECLINE_LABELS.get(code, code.replace("_", " "))
    elif kind == "schema_refused":
        why = REFUSED_LABELS.get(code, code.replace("_", " "))
    else:
        why = TRIAGED_LABELS.get(c, c.replace("_", " "))
    return f"Left for a person: {why}"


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
    """One rule as short text a coordinator can read, e.g. 'Age >= 18 years' or 'Lab result HbA1c <= 10.5 %'."""
    f, op = r.get("field"), OP_SYMBOL.get(r.get("op"), r.get("op") or "")
    val = r.get("value_text") if r.get("value_text") not in (None, "") else r.get("value_number")
    if isinstance(val, float) and val == int(val):
        val = int(val)
    unit = r.get("unit") or ""
    if f == "lab_range":
        text = f"Lab result {r.get('item') or ''} {op} {val} {unit}"
    elif f in ("medication_within", "procedure_within"):
        w = r.get("window")
        verb = "Took" if f == "medication_within" else "Had"
        neg = "" if r.get("op") == "present" else "No: "
        text = f"{neg}{verb} {val}" + (f" in the last {w:g} {unit}" if w is not None and w == w else "")
    elif f == "pregnancy":
        text = "Pregnant" if r.get("op") == "present" else "Not pregnant"
    elif f == "condition_present":
        text = f"Has {val}"
    elif f == "condition_absent":
        text = f"Does not have {val}"
    elif f == "sex":
        text = f"Sex is {val}"
    else:
        text = f"{FIELD_LABELS.get(f, f)} {op} {'' if val is None else val} {unit}"
    return " ".join(str(text).split())


# ---------- the page header and result cards (HTML; the app adds the styles)

def header_html(health):
    trials = plural(health.get("extracted_trials", 0), "trial")
    return (
        '<div class="eligo-head">'
        '<div class="eligo-mark">Eligo</div>'
        '<div class="eligo-tag">Pre-screen patients against clinical trial criteria, with the reason behind every '
        'result.</div>'
        f'<div class="eligo-sub">Synthetic patients only, not for clinical use. Rules extracted from {esc(trials)}, '
        f'ClinicalTrials.gov snapshot {esc(health.get("snapshot_id", ""))}.</div>'
        '</div>')


def result_cards_html(counts):
    """Four result cards in the result colours, with a plain explanation under each number."""
    cells = []
    for r in ROLLUP_ORDER:
        cells.append(
            f'<div class="rcard" style="--c:{ROLLUP_COLORS[r]}" data-rollup="{r}" title="{esc(ROLLUP_HELP[r])}">'
            f'<div class="rlabel">{esc(ROLLUP_LABELS[r])}</div><div class="rnum">{int(counts.get(r, 0))}</div>'
            f'<div class="rhelp">{esc(ROLLUP_HELP[r])}</div></div>')
    return '<div class="rcards">' + "".join(cells) + "</div>"


def stat_cards_html(items):
    """Small neutral number cards: items are (label, number, help)."""
    cells = [f'<div class="scard" title="{esc(h)}"><div class="snum">{int(n)}</div><div class="slabel">{esc(lbl)}</div>'
             f'</div>' for lbl, n, h in items]
    return '<div class="scards">' + "".join(cells) + "</div>"


NOWRAP = ("Line", "Section", "Result", "Trial ID", "Status", "Model confidence")


def html_table(rows, wide=(), nowrap=NOWRAP):
    """A plain HTML table whose cells wrap, so long criteria text is shown in full (st.dataframe cuts it off).
    wide: column names that get more room; nowrap: short columns kept on one line."""
    if not rows:
        return ""
    cols = list(rows[0])

    def cls(c):
        return " ".join(x for x, on in (("w", c in wide), ("nw", c in nowrap)) if on)
    head = "".join(f'<th class="{cls(c)}">{esc(c)}</th>' for c in cols)
    body = "".join("<tr>" + "".join(f'<td class="{cls(c)}">{esc(r.get(c, ""))}</td>' for c in cols) + "</tr>"
                   for r in rows)
    return f'<div class="tblwrap"><table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def facts_html(facts):
    """Trial facts as label and value pairs in a grid, not a two-column table."""
    cells = "".join(f'<div class="fact"><div class="flabel">{esc(k)}</div><div class="fval">{esc(val)}</div></div>'
                    for k, val in facts)
    return f'<div class="facts">{cells}</div>'


def result_badge(rollup):
    return f'<span class="badge" style="--c:{ROLLUP_COLORS[rollup]}">{esc(ROLLUP_LABELS[rollup])}</span>'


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
    return [{"Line": x["line_no"], "Section": SECTION_LABELS.get(x.get("section"), x.get("section") or ""),
             "Rule checked": format_rule(x), "Result": OUTCOME_LABELS[x["outcome"]], "Why": x["reason"],
             "Original criterion text": x["source_span"]}
            for x in sorted(trial.get("rule_results") or [], key=lambda x: (x["line_no"], x["rule_index"]))]


def first_fail(trial):
    """The first failed rule of a trial (by line), as one line of text; None if no rule failed."""
    fails = sorted((x for x in trial.get("rule_results") or [] if x["outcome"] == "fail"),
                   key=lambda x: (x["line_no"], x["rule_index"]))
    if not fails:
        return None
    x = fails[0]
    return f'Line {x["line_no"]}: "{cut(x["source_span"], 90)}" ({x["reason"]})'


def lines_not_used(coverage):
    c = coverage or {}
    left = sum(int(c.get(k, 0)) for k in ("declined_lines", "triaged_lines", "refused_lines"))
    return (f"Not used in matching: {plural(left, 'line')} left for a person to read, "
            f"{plural(c.get('low_confidence_lines', 0), 'rule')} held back for review.")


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
        return "not_checkable", f"Condition the trial asks about: {x.get('value_text') or 'unnamed'}"
    return "not_checkable", f"Rule type Eligo cannot check yet: {format_rule(x)}"


NEED_COLS = ("What to find out", "Trials waiting on it", "Trial IDs")


def next_steps(trials):
    """What would move 'Needs information' trials forward, split in two:
    ask           - information a coordinator can get from the patient or the chart
    not_checkable - rules Eligo cannot check yet (a person reads the original criterion)
    Each row counts the trials waiting on that item; other open items in the same trial may remain."""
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
        rows = [{NEED_COLS[0]: k, NEED_COLS[1]: len(v), NEED_COLS[2]: ", ".join(sorted(v))} for k, v in items.items()]
        out[group] = sorted(rows, key=lambda r: (-r[NEED_COLS[1]], r[NEED_COLS[0]]))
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


def patient_label(p):
    return f"Patient {p['short_id']}, {p['age_years']}, {p['sex']}"


# ---------- trials

def trial_choice_label(trial, limit=70):
    title = cut(trial.get("brief_title") or "", limit)
    return f"{trial['nct_id']}: {title}" if title else trial["nct_id"]


def coverage_cards(coverage):
    """The four numbers that summarise what happened to a trial's lines."""
    c = coverage or {}
    person = sum(int(c.get(k, 0)) for k in ("declined_lines", "triaged_lines", "refused_lines"))
    return [("Criteria lines in total", int(c.get("lines_in", 0)), "Every line of the trial's eligibility text."),
            ("Used in matching", int(c.get("rule_lines", 0)), LINE_GROUPS["used"][1]),
            ("Held back for review", int(c.get("low_confidence_lines", 0)), LINE_GROUPS["held"][1]),
            ("Left for a person to read", person, LINE_GROUPS["person"][1])]


def criteria_rows(criteria, rules, section=None, groups=None):
    """Criteria lines with what Eligo did with each and the rules it became; optionally one section and some
    LINE_GROUPS keys only."""
    by_line = defaultdict(list)
    for r in rules:
        by_line[int(r["line_no"])].append(format_rule(r))
    rows = []
    for x in criteria["lines"]:
        if section and x["section"] != section:
            continue
        if groups is not None and line_group(x.get("category")) not in groups:
            continue
        rows.append({"Line": x["line_no"], "Criterion": x.get("text") or "",
                     "What Eligo did with it": line_label(x.get("category"), x.get("category_detail")),
                     "Rule(s) it became": "; ".join(by_line.get(int(x["line_no"]), []))})
    return rows


def trial_view_rows(view):
    return [{"Patient": p["short_id"], "Age": p["age_years"], "Sex": p["sex"], "Result": ROLLUP_LABELS[p["rollup"]],
             "Rules met": p["n_pass"], "Rules not met": p["n_fail"], "Rules needing information": p["n_unknown"],
             "Rules checked": p["rules_evaluated"]}
            for p in view["patients"]]


def trial_facts(trial):
    """Facts a coordinator checks first about a trial, as (label, value) pairs; empty values left out."""
    ages = " to ".join(x for x in (trial.get("min_age_raw"), trial.get("max_age_raw")) if x) or "Not stated"
    sex = {"ALL": "All", "FEMALE": "Female", "MALE": "Male"}.get(trial.get("sex") or "", trial.get("sex") or "")
    status = (trial.get("overall_status") or "").replace("_", " ").capitalize()
    pairs = [("Status in the snapshot", status), ("Last updated", trial.get("last_update_post_date") or ""),
             ("Ages", ages), ("Sex", sex), ("Phase", ", ".join(p.replace("_", " ").title()
                                                                for p in trial.get("phases") or [])),
             ("Conditions", ", ".join(trial.get("conditions") or [])),
             ("Study sites", str(trial.get("n_sites", "")) if trial.get("n_sites") is not None else "")]
    return [(k, v) for k, v in pairs if v]


def held_rule_rows(held):
    """The rules of a held extraction (POST or GET /trials/{nct_id}/extract)."""
    return [{"Line": r["line_no"], "Section": SECTION_LABELS.get(r.get("section"), r.get("section") or ""),
             "Rule": format_rule(r), "Original criterion text": r.get("source_span") or "",
             "Model confidence": round(float(r["confidence"]), 2) if r.get("confidence") is not None else None,
             "Status": "Held back: model unsure" if r.get("line_category") == "low_confidence" else "Held for review"}
            for r in sorted(held.get("rules") or [], key=lambda r: (r["line_no"], r.get("rule_index", 0)))]


def held_summary(held):
    c = Counter()
    for k, n in (held.get("categories") or {}).items():
        c[line_group(k)] += int(n)
    return [("Criteria lines in total", int(held.get("lines_in", 0)), "Every line of the trial's eligibility text."),
            ("Became rules", int(held.get("rules_written", 0)), "Rules written by the model, held for review."),
            ("Left for a person to read", c["person"], LINE_GROUPS["person"][1]),
            ("Model calls made", int(held.get("llm_calls", 0)), "New calls to the model; saved answers cost nothing.")]


# ---------- review queue

QUEUE_ROLLUPS = ("possible_match", "possible_needs_info")


def note_with_reason(decision, reason, note):
    """The note saved with a decision: '[Pre-screen exclude: rule looks misparsed] the rest of the note'."""
    head = DECISION_LABELS[decision] + (f": {reason.lower()}" if reason else "")
    return f"[{head}] {note.strip()}".strip()


def split_reason(note):
    """(reason, note) from a saved note; reason is '' if the note has no '[...: reason]' prefix."""
    note = note or ""
    if note.startswith("[") and "]" in note:
        head, rest = note[1:].split("]", 1)
        reason = head.split(":", 1)[1].strip() if ":" in head else ""
        return reason, rest.strip()
    return "", note


def latest_decisions(decisions):
    """(patient_id, nct_id) -> the most recent decision for that pair (synthetic patients only)."""
    out = {}
    for d in sorted(decisions, key=lambda d: d["ts_utc"]):
        if d.get("patient_id"):
            out[(d["patient_id"], d["nct_id"])] = d
    return out


def review_queue(views, decisions, titles=None):
    """Every possible match and needs-information result across the trial views, with its latest decision.
    views: nct_id -> GET /trials/{nct_id}/patients body. Keys starting with '_' are for the app, not for display."""
    titles, latest = titles or {}, latest_decisions(decisions)
    rows = []
    for nct, view in sorted(views.items()):
        for p in view["patients"]:
            if p["rollup"] not in QUEUE_ROLLUPS:
                continue
            d = latest.get((p["patient_id"], nct))
            reason, note = split_reason(d["note"]) if d else ("", "")
            rows.append({"_patient_id": p["patient_id"], "_rollup": p["rollup"],
                         "Status": STATUS_WORDS[d["decision"]] if d else "Waiting",
                         "Patient": p["short_id"], "Age": p["age_years"], "Sex": p["sex"], "Trial ID": nct,
                         "Trial": cut(titles.get(nct) or "", 60), "Result": ROLLUP_LABELS[p["rollup"]],
                         "Rules met": p["n_pass"], "Rules needing information": p["n_unknown"],
                         "Reason": reason, "Reviewer": d["reviewer"] if d else "",
                         "Decided (UTC)": d["ts_utc"][:16].replace("T", " ") if d else "", "Note": note})
    rows.sort(key=lambda r: (r["Status"] != "Waiting", QUEUE_ROLLUPS.index(r["_rollup"]), r["Trial ID"], r["Patient"]))
    return rows


def shown(row):
    return {k: v for k, v in row.items() if not k.startswith("_")}


def decision_rows(decisions):
    out = []
    for d in sorted(decisions, key=lambda d: d["ts_utc"], reverse=True):
        reason, note = split_reason(d.get("note", ""))
        out.append({"Time (UTC)": d["ts_utc"][:19].replace("T", " "), "Reviewer": d["reviewer"],
                    "Patient": (d.get("patient_id") or "")[:8] or "typed-in patient", "Trial ID": d["nct_id"],
                    "Decision": STATUS_WORDS[d["decision"]], "Reason": reason, "Note": note})
    return out


LOG_COLUMNS = ("Patient", "NCT ID", "Result", "Decision", "Reason", "Reviewer", "Time (UTC)", "Note")


def log_rows(decisions, results=None):
    """The pre-screening log: one row per recorded decision, short patient id only (no identity columns).
    results: (patient_id, nct_id) -> rollup label, from the queue."""
    results = results or {}
    out = []
    for d in sorted(decisions, key=lambda d: d["ts_utc"]):
        reason, note = split_reason(d.get("note", ""))
        out.append({"Patient": (d.get("patient_id") or "")[:8] or "typed-in patient", "NCT ID": d["nct_id"],
                    "Result": results.get((d.get("patient_id"), d["nct_id"]), ""),
                    "Decision": STATUS_WORDS[d["decision"]], "Reason": reason, "Reviewer": d["reviewer"],
                    "Time (UTC)": d["ts_utc"][:19].replace("T", " "), "Note": note})
    return out


def log_csv(rows):
    import csv
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(LOG_COLUMNS), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
