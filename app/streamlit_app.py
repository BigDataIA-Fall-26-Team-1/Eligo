"""Eligo app: the coordinator's screens, on top of the Part 8 API.

Every number and result on this page comes from the API (src/eligo/api.py) over HTTP; the app reads no data file and
runs no matching itself. The API address is the environment variable ELIGO_API_URL (default http://localhost:8000).

Run from the repo root, with the API already running:
    uvicorn eligo.api:app --app-dir src --port 8000
    streamlit run app/streamlit_app.py
"""

import json
import re
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import view as v  # noqa: E402
from api_client import ApiError, EligoClient  # noqa: E402

st.set_page_config(page_title="Eligo: trial pre-screening", layout="wide")

# One typeface chosen for legibility (Atkinson Hyperlegible, made for low-vision readers), one ink colour, and the four
# result colours as the only strong colour on the page. The font loads from Google Fonts; without it the system
# sans-serif is used.
STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap');
:root { --ink:#1C2B39; --muted:#5B6472; --line:#DCE3E8; --panel:#F3F6F8; --accent:#24566B; }
html, body, p, li, label, input, textarea, select, button, td, th, h1, h2, h3, h4, .stMarkdown {
  font-family: 'Atkinson Hyperlegible', system-ui, -apple-system, 'Segoe UI', sans-serif; }
[data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
.block-container { padding-top: 4.2rem; max-width: 1280px; }
.st-key-nav div[role="radiogroup"] { gap: .4rem; flex-wrap: wrap; }
.st-key-nav div[role="radiogroup"] label { border: 1px solid var(--line); border-radius: 6px;
  padding: .35rem .8rem; margin: 0; background: #fff; }
.st-key-nav div[role="radiogroup"] label:has(input:checked) { border-color: var(--accent); background: #EAF1F4; }
.st-key-nav { border-bottom: 1px solid var(--line); padding-bottom: .6rem; margin-bottom: .8rem; }
h1, h2, h3, h4 { color: var(--ink); letter-spacing: 0; }
.eligo-head { border-left: 6px solid var(--accent); padding: .3rem 0 .5rem 1.1rem; margin-bottom: .6rem; }
.eligo-mark { font-size: 2.6rem; font-weight: 700; color: var(--ink); line-height: 1.25; }
.eligo-tag { font-size: 1.15rem; color: var(--ink); margin: .25rem 0 .6rem; }
.eligo-sub { font-size: .9rem; color: var(--muted); }
.lead { color: var(--muted); font-size: 1rem; margin: -.2rem 0 .8rem; }
.tblwrap { overflow-x: auto; margin: .2rem 0 .8rem; }
.tbl { width: 100%; border-collapse: collapse; font-size: .92rem; }
.tbl th { text-align: left; font-weight: 700; color: var(--muted); background: var(--panel);
  border-bottom: 1px solid var(--line); padding: .45rem .6rem; }
.tbl th.w { width: 38%; }
.tbl td { border-bottom: 1px solid var(--line); padding: .45rem .6rem; vertical-align: top; color: var(--ink);
  white-space: normal; overflow-wrap: break-word; }
.tbl .nw { white-space: nowrap; width: 1%; }
.facts { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: .6rem; margin: .4rem 0 .9rem; }
.fact { background: var(--panel); border-radius: 6px; padding: .55rem .8rem; }
.flabel { font-size: .8rem; color: var(--muted); }
.fval { font-size: 1rem; color: var(--ink); font-weight: 700; }
.rcards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .7rem; margin: .4rem 0 1rem; }
.rcard { border: 1px solid var(--line); border-top: 5px solid var(--c); border-radius: 6px; padding: .6rem .8rem;
  background: #fff; }
.rlabel { font-weight: 700; color: var(--c); font-size: .95rem; }
.rnum { font-size: 2rem; font-weight: 700; color: var(--ink); line-height: 1.15; }
.rhelp { font-size: .8rem; color: var(--muted); line-height: 1.3; }
.scards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .6rem; margin: .3rem 0 .9rem; }
.scard { background: var(--panel); border-radius: 6px; padding: .55rem .8rem; }
.snum { font-size: 1.6rem; font-weight: 700; color: var(--ink); }
.slabel { font-size: .85rem; color: var(--muted); }
.badge { display: inline-block; font-size: .8rem; font-weight: 700; color: #fff; background: var(--c);
  padding: .08rem .5rem; border-radius: 4px; }
.group-head { display: flex; align-items: baseline; gap: .6rem; margin: 1.1rem 0 .1rem; }
.group-head .bar { width: 10px; height: 10px; border-radius: 2px; background: var(--c); display: inline-block; }
@media (max-width: 800px) { .rcards, .scards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
"""
st.markdown(STYLE, unsafe_allow_html=True)

COLS = {   # wide text columns, so a whole rule or criterion can be read
    "Rule checked": st.column_config.TextColumn(width="medium"),
    "Why": st.column_config.TextColumn(width="medium"),
    "Original criterion text": st.column_config.TextColumn(width="large"),
    "Criterion": st.column_config.TextColumn(width="large"),
    "What Eligo did with it": st.column_config.TextColumn(width="medium"),
    "Rule(s) it became": st.column_config.TextColumn(width="medium"),
    "Rule": st.column_config.TextColumn(width="medium"),
    "Trial": st.column_config.TextColumn(width="medium"),
}


@st.cache_resource
def client():
    return EligoClient()


api = client()


@st.cache_data(ttl=300, show_spinner=False)
def cached(name, *args):
    """Reference data that does not change while the API runs (patients, trials, criteria, trial views)."""
    return getattr(api, name)(*args)


def show_error(e, what):
    if e.code == "api_unreachable":
        st.error(f"Cannot reach the Eligo API at {api.base_url}. Start it from the repo root with "
                 "`uvicorn eligo.api:app --app-dir src --port 8000`, or set ELIGO_API_URL.")
    else:
        st.error(f"{what}: {e.message} (HTTP {e.status}, {e.code})")


def lead(text):
    st.markdown(f'<div class="lead">{v.esc(text)}</div>', unsafe_allow_html=True)


def group_heading(rollup, n):
    """'#### Possible match (n)' with the result colour beside it (the text stays a plain heading)."""
    st.markdown(f"#### {v.ROLLUP_LABELS[rollup]} ({n})")
    st.caption(v.ROLLUP_HELP[rollup])


def screen_once(**kw):
    """POST /screen once per patient and trial choice in this browser session (the API keeps the screen_id)."""
    key = json.dumps(kw, sort_keys=True)
    store = st.session_state.setdefault("screens", {})
    if key not in store:
        store[key] = api.screen(**kw)
    return key, store[key]


def ask_agent(key, kw, question, nct_id):
    """GET /screen/{id}/why. If the API restarted and forgot the screen, screen again once and retry."""
    store = st.session_state["screens"]
    try:
        return api.why(store[key]["screen_id"], question, nct_id)
    except ApiError as e:
        if e.code != "screen_not_found":
            raise
        store[key] = api.screen(**kw)
        return api.why(store[key]["screen_id"], question, nct_id)


PAGES = ("Screen a patient", "Patients for a trial", "Trial criteria", "Look up any trial", "Review queue",
         "How results are checked")


def open_in_screen_tab(pid, nct_id):
    """Runs before the next rerun: selects the patient, opens the trial and goes to Screen a patient."""
    st.session_state["mode"], st.session_state["pid"], st.session_state["focus"] = (
        "Pick a synthetic patient", pid, nct_id)
    st.session_state["page"] = PAGES[0]


def what_to_find_out(trials):
    """The open items behind this patient's Needs information results, shown right under that group."""
    ask, not_checkable = v.next_steps(trials)
    if not (ask or not_checkable):
        return
    n = sum(t["rollup"] == "possible_needs_info" for t in trials)
    st.markdown("#### What to find out for this patient")
    st.caption(f"From the {v.plural(n, 'trial')} above where this patient's result is Needs information. Each row "
               "is a rule Eligo could not check from the patient's record, with the trials waiting on it.")
    if ask:
        st.markdown("**Ask the patient or check the chart**")
        st.dataframe(ask, hide_index=True, width="stretch")
    if not_checkable:
        st.markdown("**Eligo cannot look these up in a record yet: read the original criterion in the trial**")
        st.dataframe(not_checkable, hide_index=True, width="stretch")


def trial_table(rows):
    """Tables with long text (criteria, rules) as wrapping HTML, so nothing is cut off."""
    st.markdown(v.html_table(rows, wide=("Criterion", "Original criterion text")), unsafe_allow_html=True)


try:
    health = api.health()
    trials = cached("trials")
except ApiError as e:
    show_error(e, "The API did not answer")
    st.stop()
titles = {t["nct_id"]: t.get("brief_title") or "" for t in trials}
trial_ids = [t["nct_id"] for t in trials]
trial_label = {t["nct_id"]: v.trial_choice_label(t) for t in trials}

# ---------------------------------------------------------------- header (every tab)
st.markdown(v.header_html(health), unsafe_allow_html=True)

with st.container(key="nav"):
    page = st.radio("Page", PAGES, horizontal=True, key="page", label_visibility="collapsed")
try:
    patients = cached("patients")
    options = cached("conditions")
except ApiError as e:
    show_error(e, "Could not load patients")
    st.stop()
by_id = {p["patient_id"]: p for p in patients}

# ---------------------------------------------------------------- Screen a patient
if page == PAGES[0]:
    lead("Pick a patient to see which trials could fit, the criterion that excludes the others, and what to find "
         "out next.")
    with st.container(border=True):
        mode = st.radio("Patient", ["Pick a synthetic patient", "Describe a new patient"], key="mode",
                        horizontal=True)
        if mode == "Describe a new patient":
            c1, c2, c3, c4 = st.columns([1, 1, 2, 2])
            age = c1.number_input("Age (years)", min_value=0, max_value=120, value=60, step=1)
            sex = c2.radio("Sex", ["female", "male"], horizontal=True)
            current = c3.multiselect("Current conditions", options)
            past = c4.multiselect("Past conditions (resolved)", [o for o in options if o not in current])
            st.caption(f"Only conditions the rules can check are listed ({len(options)}). Lab results, medications, "
                       "procedures and pregnancy are not read yet, so rules on them show as needing information.")
            kw = {"patient": {"age_years": int(age), "sex": sex, "current_conditions": current,
                              "past_conditions": past}}
            who = f"a new patient, {int(age)}, {sex}"
        else:
            labels = {p["patient_id"]: v.patient_label(p) for p in patients}
            if st.session_state.get("pid") not in labels:
                st.session_state["pid"] = patients[0]["patient_id"]
            pid = st.selectbox(f"Synthetic patient ({len(patients)} living)", list(labels), format_func=labels.get,
                               key="pid")
            kw = {"patient_id": pid}
            who = labels[pid].replace("Patient ", "patient ")

    try:
        key, res = screen_once(**kw)
    except ApiError as e:
        show_error(e, "Screening failed")
        st.stop()
    st.subheader(f"Results for {who}")
    counts = v.rollup_counts(res["trials"])
    st.markdown(v.result_cards_html(counts), unsafe_allow_html=True)

    focus = st.session_state.get("focus")
    for rollup, group in v.group_trials(res["trials"]):
        if rollup == "excluded":   # ruled out first: collapsed, one failed criterion per trial
            open_it = any(t["nct_id"] == focus for t in group)
            with st.expander(f"Excluded ({len(group)}): show the trials and the criterion that ruled each out",
                             expanded=open_it):
                st.caption(v.ROLLUP_HELP[rollup])
                for t in group:
                    with st.expander(f"{t['nct_id']}: {v.cut(titles.get(t['nct_id']), 60)}",
                                     expanded=t["nct_id"] == focus):
                        st.markdown(f"**First criterion not met.** {v.first_fail(t) or ''}")
                        trial_table(v.rule_rows(t))
                        st.caption(f"{v.evidence_text(t)}. {v.lines_not_used(t['coverage'])}")
            continue
        group_heading(rollup, len(group))
        for t in group:
            with st.expander(f"{t['nct_id']}: {v.cut(titles.get(t['nct_id']), 70)} ({v.evidence_text(t)})",
                             expanded=t["nct_id"] == focus):
                trial_table(v.rule_rows(t))
                st.caption(v.lines_not_used(t["coverage"]) + " The Trial criteria page shows every line.")
        if rollup == "possible_needs_info":
            what_to_find_out(res["trials"])

    # ---- the agent
    st.markdown("---")
    st.markdown("#### Ask why")
    st.caption(v.AGENT_MODE_TEXT.get(health["agent_mode"], f"Agent mode: {health['agent_mode']}."))
    try:
        q = cached("questions")
    except ApiError as e:
        show_error(e, "Could not load the suggested questions")
        q = {"suggested_questions": [], "agent_mode": health["agent_mode"]}
    screened = sorted(t["nct_id"] for t in res["trials"])
    choices = [None] + screened
    start = choices.index(focus) if focus in choices else 0
    nct_q = st.selectbox("About which trial", choices, index=start,
                         format_func=lambda n: "All trials" if n is None else trial_label.get(n, n))
    replay = q["agent_mode"] == "replay"
    if replay:   # only the questions recorded for this patient and trial can be answered
        offered = v.recorded_for(q.get("recorded", []), kw, nct_q)
    else:
        offered = [x for x in (v.fill_question(s, nct_q) for s in q["suggested_questions"]) if x]
    picked = st.selectbox("Question", offered + ["Type my own question"])
    question = st.text_input("Your question") if picked == "Type my own question" else picked
    if replay and not offered:
        st.info("No answers are recorded for this patient and "
                f"{'trial' if nct_q else 'a question about all trials'}. Recorded answers exist for: "
                f"{v.recorded_pairs(q.get('recorded', []))}.")
    if st.button("Ask", disabled=not question):
        with st.spinner("Asking the agent"):
            try:
                ans = ask_agent(key, kw, question, nct_q)
            except ApiError as e:
                ans = None
                if e.code == "not_recorded":
                    st.info("This exact question has no recorded answer for this patient and trial. Pick one "
                            "of the listed questions.")
                else:
                    show_error(e, "The agent did not answer")
        if ans is not None:
            if ans["declined"]:
                st.warning(f"**{v.agent_decline_label(ans['decline_reason'])}** {ans['answer']}")
            else:
                st.success(ans["answer"])
            if ans.get("citations"):
                st.markdown("**Criteria the answer quotes**")
                trial_table([{"Trial ID": c["nct_id"], "Line": c["line_no"], "Quoted text": c["quote"]}
                             for c in ans["citations"]])
            if ans.get("missing_information"):
                st.markdown("**Rules that need information**")
                trial_table([{"Trial ID": m["nct_id"], "Line": m["line_no"],
                              "Rule type": v.FIELD_LABELS.get(m["field"], m["field"]),
                              "Original criterion text": m["quote"], "Why": m["reason"]}
                             for m in ans["missing_information"]])
            st.caption("The agent explains the matching results; it does not decide. Code checks every quote "
                       "word for word against the criteria.")

# ---------------------------------------------------------------- Patients for a trial
if page == PAGES[1]:
    lead("Pick a trial to see how every synthetic patient fares against it, best results first.")
    nct_v = st.selectbox("Trial", trial_ids, format_func=trial_label.get, key="view_trial")
    try:
        tv = cached("trial_patients", nct_v)
    except ApiError as e:
        show_error(e, "Could not load the trial view")
        tv = None
    if tv:
        st.markdown(v.result_cards_html(tv["rollup_counts"]), unsafe_allow_html=True)
        keep = st.multiselect("Show results", v.ROLLUP_ORDER, default=list(v.ROLLUP_ORDER[:2]),
                              format_func=v.ROLLUP_LABELS.get, key="view_keep")
        shown = {**tv, "patients": [p for p in tv["patients"] if p["rollup"] in keep]}
        st.dataframe(v.trial_view_rows(shown), hide_index=True, width="stretch")
        st.caption(f"{v.plural(tv['living_patients'], 'living patient')} screened, with ages as of "
                   f"{tv['reference_date']}. Deceased patients are left out.")
        ids = [p["patient_id"] for p in shown["patients"]]
        if ids:
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            pick = c1.selectbox("Open one patient's full results", ids, key="view_pick",
                                format_func=lambda i: v.patient_label(by_id[i]) if i in by_id else i[:8])
            c2.button("Open in Screen a patient", on_click=open_in_screen_tab, args=(pick, nct_v), width="stretch")

# ---------------------------------------------------------------- Trial criteria
if page == PAGES[2]:
    lead("Every line of a trial's eligibility text, and what Eligo did with it.")
    nct_t = st.selectbox("Trial", trial_ids, format_func=trial_label.get, key="inside_trial")
    try:
        detail = cached("trial", nct_t)
        crit = cached("criteria", nct_t, True)
    except ApiError as e:
        show_error(e, "Could not load the trial")
        detail = None
    if detail:
        st.markdown(f"### {detail.get('brief_title') or nct_t}")
        st.markdown(v.stat_cards_html(v.coverage_cards(detail["coverage"])), unsafe_allow_html=True)
        with st.expander("What each label means"):
            for key_, (label, meaning) in v.LINE_GROUPS.items():
                st.markdown(f"**{label}.** {meaning}")
            st.markdown("Lines left for a person also say why, for example *it applies to one study group only* or "
                        "*it needs a clinician's judgement*.")
        picked_groups = st.multiselect("Show lines that were", list(v.LINE_GROUPS),
                                       default=["used", "held", "person"],
                                       format_func=lambda g: v.LINE_GROUPS[g][0], key="crit_groups")
        for section in ("inclusion", "exclusion"):
            rows = v.criteria_rows(crit, detail["rules"], section=section, groups=set(picked_groups))
            st.markdown(f"#### {v.SECTION_LABELS[section]} criteria ({len(rows)})")
            if rows:
                trial_table(rows)
            else:
                st.caption("No lines of this kind.")
        other = v.criteria_rows(crit, detail["rules"], groups=set(picked_groups))
        rest = [r for r in other if r["Line"] not in
                {x["line_no"] for x in crit["lines"] if x["section"] in ("inclusion", "exclusion")}]
        if rest:
            st.markdown(f"#### Lines outside both sections ({len(rest)})")
            trial_table(rest)

# ---------------------------------------------------------------- Look up any trial
if page == PAGES[3]:
    lead("Look up any trial in the registry snapshot by its NCT ID. For a trial Eligo has not read yet, you can have "
         "its rules extracted. They are held for review and never used in matching.")
    typed = st.text_input("NCT ID", placeholder="NCT01234567", key="lookup_id",
                          help="Any of the trials in the snapshot. Find an NCT ID on ClinicalTrials.gov.").strip().upper()
    if not typed:
        st.caption("Type an NCT ID (NCT followed by 8 digits) and press Enter. There is no list to pick from: the "
                   "snapshot holds every registered study, far too many for a dropdown. To see a trial Eligo has "
                   f"already read, try {trial_ids[0]}." if trial_ids else "Type an NCT ID and press Enter.")
    if typed and not re.match(v.NCT_PATTERN, typed):
        st.error("An NCT ID is NCT followed by 8 digits, for example NCT01234567.")
    elif typed:
        try:
            t = cached("trial", typed)
        except ApiError as e:
            t = None
            if e.code == "trial_not_found":
                st.error(f"{typed} is not in the snapshot ({health['snapshot_id']}).")
            else:
                show_error(e, "Could not load the trial")
        if t:
            st.markdown(f"### {t.get('brief_title') or typed}")
            st.markdown(v.facts_html(v.trial_facts(t)), unsafe_allow_html=True)
            st.info(f"From ClinicalTrials.gov snapshot {health['snapshot_id']}. Check the current protocol before "
                    "acting on it.")
            if t.get("coverage"):
                st.success("Eligo has already read this trial. See it on the Patients for a trial and Trial "
                           "criteria pages.")
            else:
                held = st.session_state.setdefault("held", {}).get(typed)
                if held is None:
                    try:
                        held = api.held_extraction(typed)
                        st.session_state["held"][typed] = held
                    except ApiError as e:
                        if e.code != "not_held":
                            show_error(e, "Could not read an earlier extraction")
                st.markdown("#### Extract this trial's rules")
                st.caption("Eligo's model reads each criteria line below and writes the rules it finds, the same "
                           "way it did for the 30 trials Eligo has read. The rules are saved for a person to review. "
                           "They do not change any screening result, and matching never uses them.")
                if st.button("Extract rules (held for review)", key="extract_btn"):
                    with st.spinner("Reading the criteria lines"):
                        try:
                            held = api.extract(typed)
                            st.session_state["held"][typed] = held
                        except ApiError as e:
                            messages = {
                                "already_extracted": "Eligo has already read this trial; see the Trial criteria tab.",
                                "no_criteria": "This trial has no criteria lines to extract.",
                                "daily_cap": f"The daily limit on model calls is reached. {e.message}",
                                "llm_error": "Extraction stopped part way. Saved answers are kept; try again.",
                            }
                            st.error(messages.get(e.code) or f"Extraction failed: {e.message}")
                if held:
                    st.markdown("#### Extracted rules: held for review")
                    st.warning("Held for review. Matching does not use these rules.")
                    st.markdown(v.stat_cards_html(v.held_summary(held)), unsafe_allow_html=True)
                    if held.get("mode") == "replay" and (held.get("categories") or {}).get("not_recorded"):
                        st.caption(f"{v.plural(held['categories']['not_recorded'], 'line')} had no recorded model "
                                   "answer: the API is in replay mode, which makes no new model calls.")
                    rows = v.held_rule_rows(held)
                    if rows:
                        trial_table(rows)
                try:
                    lines = cached("criteria", typed, False)
                    st.markdown(f"#### Criteria lines ({len(lines['lines'])})")
                    trial_table([{"Line": x["line_no"], "Section": v.SECTION_LABELS.get(x["section"], x["section"]),
                                  "Criterion": x.get("text") or ""} for x in lines["lines"]])
                except ApiError as e:
                    show_error(e, "Could not load the criteria")

# ---------------------------------------------------------------- Review queue
if page == PAGES[4]:
    lead("Results waiting for a coordinator: every Possible match and Needs information result. Advance each to the "
         "investigator, or exclude it at pre-screening with a reason. Only the investigator decides eligibility.")
    try:
        views = {n: cached("trial_patients", n) for n in trial_ids}
        decisions = api.decisions()
    except ApiError as e:
        show_error(e, "Could not load the queue")
        views, decisions = None, []
    if views is not None:
        queue = v.review_queue(views, decisions, titles)
        f1, f2, f3 = st.columns(3)
        status = f1.selectbox("Status", ["Waiting", "Advanced", "Pre-screen excluded", "All"], key="q_status")
        which = f2.selectbox("Result", ["Both"] + [v.ROLLUP_LABELS[r] for r in v.QUEUE_ROLLUPS], key="q_result")
        only = f3.selectbox("Trial", [None] + trial_ids, key="q_trial",
                            format_func=lambda n: "All trials" if n is None else trial_label[n])
        rows = [r for r in queue if (status == "All" or r["Status"] == status)
                and (which == "Both" or r["Result"] == which) and (only is None or r["Trial ID"] == only)]
        waiting = sum(r["Status"] == "Waiting" for r in queue)
        st.caption(f"{v.plural(len(queue), 'result')} in the queue, {waiting} waiting. Showing {len(rows)}.")
        st.dataframe([v.shown(r) for r in rows], hide_index=True, width="stretch", column_config=COLS)

        if rows:
            with st.form("decide"):
                st.markdown("#### Record a decision")
                item = st.selectbox("Result", range(len(rows)), format_func=lambda i: (
                    f"Patient {rows[i]['Patient']}, {rows[i]['Trial ID']}: {rows[i]['Result']} ({rows[i]['Status']})"))
                decision = st.radio("Decision", ["confirm", "reject"], horizontal=True,
                                    format_func=v.DECISION_LABELS.get)
                reason = st.selectbox("Reason (required to exclude)", [""] + list(v.REASONS),
                                      format_func=lambda r: r or "Choose a reason")
                reviewer = st.text_input("Your name", key="reviewer")
                note = st.text_input("Note (optional)", max_chars=900)
                if st.form_submit_button("Save decision"):
                    if not reviewer.strip():
                        st.error("Add your name first: every decision records who made it.")
                    elif decision == "reject" and not reason:
                        st.error("Choose a reason: every pre-screen exclusion records why.")
                    else:
                        r = rows[item]
                        try:
                            api.decide(r["Trial ID"], decision, reviewer.strip(),
                                       v.note_with_reason(decision, reason, note), patient_id=r["_patient_id"])
                            st.session_state["saved"] = (f"Saved: patient {r['Patient']}, {r['Trial ID']}: "
                                                         f"{v.STATUS_WORDS[decision].lower()} by {reviewer.strip()}.")
                            st.rerun()
                        except ApiError as e:
                            show_error(e, "Not saved")
        if st.session_state.get("saved"):
            st.success(st.session_state.pop("saved"))
        st.markdown("#### Recorded decisions")
        if decisions:
            st.dataframe(v.decision_rows(decisions), hide_index=True, width="stretch")
            results = {(r["_patient_id"], r["Trial ID"]): r["Result"] for r in queue}
            st.download_button("Download the pre-screening log (CSV)", v.log_csv(v.log_rows(decisions, results)),
                               file_name="eligo_prescreening_log.csv", mime="text/csv")
            st.caption("The log holds the short patient id only: no names, birth dates or other identity details.")
        else:
            st.caption("No decisions yet.")

# ---------------------------------------------------------------- How results are checked
if page == PAGES[5]:
    lead("The checks behind the numbers in this app, each with the file it comes from.")
    try:
        ev = api.evidence()
    except ApiError as e:
        show_error(e, "Could not load the evidence")
        ev = None
    if ev:
        st.dataframe([{"What was checked": r["what_was_checked"], "Result": r["result"], "Source file": r["source"]}
                      for r in ev["evidence"]], hide_index=True, width="stretch")
        if ev["not_available"]:
            st.caption("Not available in this deployment: " + ", ".join(ev["not_available"]))
    a, b = st.columns(2, gap="large")
    a.markdown("""
#### What Eligo does
- Downloads a registry snapshot and checks it against the registry's own counts.
- Has a language model turn each criteria line into a rule under a fixed contract, and records every answer so a run
  can be replayed.
- Compares the model's age and sex rules with the registry's own fields.
- Checks rules against a patient with plain code, and links related conditions through medical codes.
- Extracts a new trial's rules on request and holds them for review; matching does not use them.
- Explains results through an agent whose quotes are checked word for word.
""")
    b.markdown("""
#### What it does not do
- Decide eligibility: the investigator does.
- Read lab results, medications, procedures or pregnancy from the record; rules on these need information.
- Check conditions that are not linked to medical codes yet.
- Use real patient data.
""")
    with st.expander("About this app"):
        st.caption(f"API {api.base_url}. Agent mode: {health['agent_mode']}. Snapshot {health['snapshot_id']}. "
                   "Every number on these pages comes from the API at run time.")
