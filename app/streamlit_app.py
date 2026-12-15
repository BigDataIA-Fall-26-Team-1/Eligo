"""Eligo app: the coordinator's screens, on top of the Part 8 API.

Every number and result on this page comes from the API (src/eligo/api.py) over HTTP; the app reads no data file and
runs no matching itself. The API address is the environment variable ELIGO_API_URL (default http://localhost:8000).

Run from the repo root, with the API already running:
    uvicorn eligo.api:app --app-dir src --port 8000
    streamlit run app/streamlit_app.py
"""

import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import view as v  # noqa: E402
from api_client import ApiError, EligoClient  # noqa: E402

st.set_page_config(page_title="Eligo", layout="wide")
WIDE = {"rule": st.column_config.TextColumn(width="large"),   # wide enough to read a whole rule
        "reason": st.column_config.TextColumn(width="large"),
        "criterion (quoted)": st.column_config.TextColumn(width="large"),
        "criterion": st.column_config.TextColumn(width="large"),
        "what happened": st.column_config.TextColumn(width="large"),
        "rules extracted": st.column_config.TextColumn(width="medium")}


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


def open_in_tab1(pid, nct_id):
    """Runs before the next rerun, so it may set the tab 1 widgets' values."""
    st.session_state["mode"], st.session_state["pid"], st.session_state["focus"] = (
        "Pick a synthetic patient", pid, nct_id)


try:
    health = api.health()
    trials = cached("trials")
except ApiError as e:
    show_error(e, "The API did not answer")
    st.stop()
titles = {t["nct_id"]: t.get("brief_title") or "" for t in trials}
trial_ids = [t["nct_id"] for t in trials]
trial_label = {t["nct_id"]: v.trial_choice_label(t) for t in trials}

# ---------------------------------------------------------------- header
st.title("Eligo: clinical trial pre-screening")
st.markdown(
    f"Screens a patient against eligibility rules extracted from **{v.plural(health['extracted_trials'], 'trial')}** "
    f"(registry snapshot `{health['snapshot_id']}`). An LLM read each criteria line and either wrote it as a rule "
    "or declined; code then checks each rule against the patient and gives **meets**, **does not meet** or **not "
    "checked**, with the criterion it came from. Lines that did not become a rule are counted and left for a person "
    "to read.")
st.warning("Synthetic patients (Synthea), not real people. Not for clinical use. Eligo does not decide eligibility: "
           "a coordinator reviews every result.")
st.caption(f"API {api.base_url} · agent mode: {health['agent_mode']}")

tab_screen, tab_view, tab_trial, tab_queue, tab_proof = st.tabs(
    ["1. Screen a patient", "2. Trial view", "3. Inside a trial", "4. Review queue", "5. How we check it"])

# ---------------------------------------------------------------- 1. Screen a patient
with tab_screen:
    try:
        patients = cached("patients")
        options = cached("conditions")
    except ApiError as e:
        show_error(e, "Could not load patients")
        st.stop()
    by_id = {p["patient_id"]: p for p in patients}
    left, right = st.columns([1, 2])
    with left:
        mode = st.radio("Patient", ["Pick a synthetic patient", "Describe a new patient"], key="mode")
        if mode == "Describe a new patient":
            age = st.number_input("Age (years)", min_value=0, max_value=120, value=60, step=1)
            sex = st.radio("Sex", ["female", "male"], horizontal=True)
            current = st.multiselect("Current conditions", options)
            past = st.multiselect("Past conditions (resolved)", [o for o in options if o not in current])
            st.caption(f"Only conditions the rules can check are listed ({len(options)}). Labs, medications, "
                       "procedures and pregnancy are not read yet, so rules on them show as not checked.")
            kw = {"patient": {"age_years": int(age), "sex": sex, "current_conditions": current,
                              "past_conditions": past}}
            who = f"new patient, {int(age)}, {sex}"
        else:
            st.markdown("**Demo pairs**")
            for prefix, nct, text in v.DEMO_PAIRS:
                hits = [p for p in by_id if p.startswith(prefix)]
                if st.button(f"{prefix} · {nct}", help=text, disabled=len(hits) != 1, key=f"pair_{prefix}"):
                    st.session_state["pid"], st.session_state["focus"] = hits[0], nct
            labels = {p["patient_id"]: f"{p['short_id']} · {p['age_years']} · {p['sex']}" for p in patients}
            if st.session_state.get("pid") not in labels:
                st.session_state["pid"] = patients[0]["patient_id"]
            pid = st.selectbox("Synthetic patient (short id · age · sex)", list(labels), format_func=labels.get,
                               key="pid")
            kw = {"patient_id": pid}
            who = labels[pid]

    with right:
        try:
            key, res = screen_once(**kw)
        except ApiError as e:
            show_error(e, "Screening failed")
            st.stop()
        st.subheader(f"Results for {who}")
        counts = v.rollup_counts(res["trials"])
        for col, r in zip(st.columns(4), v.ROLLUP_ORDER):
            col.metric(v.ROLLUP_LABELS[r], counts[r], help=v.ROLLUP_HELP[r])

        ask, not_checkable = v.next_steps(res["trials"])
        if ask or not_checkable:
            st.markdown("**What to collect next** (for the *Needs information* trials)")
            a, b = st.columns(2)
            with a:
                st.markdown("Ask the patient or check the chart")
                if ask:
                    st.dataframe(ask, hide_index=True)
                else:
                    st.caption("Nothing to ask.")
                st.caption("Eligo does not read these from the record yet. Compare the answer with the quoted "
                           "criterion by hand.")
            with b:
                st.markdown("Not checkable yet")
                if not_checkable:
                    st.dataframe(not_checkable, hide_index=True)
                else:
                    st.caption("None.")
                st.caption("Eligo cannot check these rules yet. A person reads the quoted criterion.")

        focus = st.session_state.get("focus")
        for rollup, group in v.group_trials(res["trials"]):
            st.markdown(f"#### {v.ROLLUP_LABELS[rollup]} ({len(group)})")
            st.caption(v.ROLLUP_HELP[rollup])
            for t in group:
                with st.expander(f"{t['nct_id']}  {v.cut(titles.get(t['nct_id']), 70)}  ·  {v.evidence_text(t)}",
                                 expanded=t["nct_id"] == focus):
                    st.dataframe(v.rule_rows(t), hide_index=True, column_config=WIDE)
                    st.caption(v.lines_not_used(t["coverage"]) + " Tab 3 shows every line of this trial.")
        st.caption("Matching by POST /screen, the same code (src/eligo/match.py) that writes reports/match_results.csv.")

        # ---- the agent
        st.markdown("---")
        st.markdown("#### Ask why")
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
        if replay and offered:
            st.caption("Replay mode: these questions were recorded in advance for this patient and trial, and their "
                       "answers are played back. A question of your own is answered only if it was recorded.")
        elif replay:
            st.info("No answers are recorded for this patient and "
                    f"{'trial' if nct_q else 'a question about all trials'}. In replay mode the agent answers only "
                    f"recorded questions, which exist for: {v.recorded_pairs(q.get('recorded', []))}. "
                    "In live mode (ELIGO_AGENT_MODE=record) it answers any question.")
        if st.button("Ask", disabled=not question):
            with st.spinner("Asking the agent"):
                try:
                    ans = ask_agent(key, kw, question, nct_q)
                except ApiError as e:
                    ans = None
                    if e.code == "not_recorded":
                        st.info("This exact question has no recorded answer for this patient and trial, and the "
                                "API runs the agent in replay mode. Pick one of the listed questions.")
                    else:
                        show_error(e, "The agent did not answer")
            if ans is not None:
                if ans["declined"]:
                    st.warning(f"**{v.agent_decline_label(ans['decline_reason'])}** {ans['answer']}")
                else:
                    st.success(ans["answer"])
                if ans.get("citations"):
                    st.markdown("Criteria quoted")
                    st.dataframe([{"trial": c["nct_id"], "line": c["line_no"], "quote": c["quote"]}
                                  for c in ans["citations"]], hide_index=True)
                if ans.get("missing_information"):
                    st.markdown("Rules not checked")
                    st.dataframe([{"trial": m["nct_id"], "line": m["line_no"], "rule": m["field"],
                                   "criterion (quoted)": m["quote"], "reason": m["reason"]}
                                  for m in ans["missing_information"]], hide_index=True, column_config=WIDE)
                st.caption("The agent explains the matching results; it does not decide. Its quotes are checked "
                           "word for word against the criteria by code.")

# ---------------------------------------------------------------- 2. Trial view
with tab_view:
    st.markdown("Which synthetic patients possibly match one trial: every living patient screened against it, "
                "best results first.")
    nct_v = st.selectbox("Trial", trial_ids, format_func=trial_label.get, key="view_trial")
    try:
        tv = cached("trial_patients", nct_v)
    except ApiError as e:
        show_error(e, "Could not load the trial view")
        tv = None
    if tv:
        for col, r in zip(st.columns(4), v.ROLLUP_ORDER):
            col.metric(v.ROLLUP_LABELS[r], tv["rollup_counts"][r], help=v.ROLLUP_HELP[r])
        keep = st.multiselect("Show", v.ROLLUP_ORDER, default=list(v.ROLLUP_ORDER[:2]),
                              format_func=v.ROLLUP_LABELS.get, key="view_keep")
        shown = {**tv, "patients": [p for p in tv["patients"] if p["rollup"] in keep]}
        st.dataframe(v.trial_view_rows(shown), hide_index=True)
        st.caption(f"{v.plural(tv['living_patients'], 'living patient')} screened against {nct_v} with ages at "
                   f"{tv['reference_date']}. Each row is the same matching as tab 1 (GET /trials/{nct_v}/patients). "
                   "Deceased patients are left out.")
        ids = [p["patient_id"] for p in shown["patients"]]
        if ids:
            pick = st.selectbox("Open one patient's results in tab 1", ids,
                                format_func=lambda i: by_id[i]["short_id"] if i in by_id else i[:8], key="view_pick")
            if st.button("Open in tab 1", on_click=open_in_tab1, args=(pick, nct_v)):
                st.success("Done. Switch to tab 1: the patient is selected and this trial is opened.")

# ---------------------------------------------------------------- 3. Inside a trial
with tab_trial:
    st.markdown("Each line of a trial's eligibility text, and what the pipeline did with it.")
    nct_t = st.selectbox("Trial", trial_ids, format_func=trial_label.get, key="inside_trial")
    try:
        detail = cached("trial", nct_t)
        hide = st.checkbox("Hide headings and blank lines", value=True)
        crit = cached("criteria", nct_t, not hide)
    except ApiError as e:
        show_error(e, "Could not load the trial")
        detail = None
    if detail:
        st.markdown(f"**{detail.get('brief_title') or nct_t}**")
        a, b = st.columns([1, 3])
        with a:
            st.dataframe(v.coverage_rows(detail["coverage"]), hide_index=True)
        with b:
            st.dataframe(v.criteria_rows(crit, detail["rules"]), hide_index=True, column_config=WIDE)
        st.caption("Sources: reports/coverage.csv, data/rules (rules.parquet), data/flat (criteria_lines.parquet), "
                   f"through GET /trials/{nct_t} and /criteria.")

# ---------------------------------------------------------------- 4. Review queue
with tab_queue:
    st.markdown("Results waiting for a coordinator: every *Possible match* and *Needs information* result for the "
                "synthetic patients, across all trials. Confirm or reject each one; the API stores the decision "
                "with your name and the time.")
    try:
        views = {n: cached("trial_patients", n) for n in trial_ids}
        decisions = api.decisions()
    except ApiError as e:
        show_error(e, "Could not load the queue")
        views, decisions = None, []
    if views is not None:
        queue = v.review_queue(views, decisions, titles)
        f1, f2, f3 = st.columns(3)
        status = f1.selectbox("Status", ["Waiting", "Confirmed", "Rejected", "All"], key="q_status")
        which = f2.selectbox("Result", ["Both"] + [v.ROLLUP_LABELS[r] for r in v.QUEUE_ROLLUPS], key="q_result")
        only = f3.selectbox("Trial", [None] + trial_ids, key="q_trial",
                            format_func=lambda n: "All trials" if n is None else trial_label[n])
        rows = [r for r in queue if (status == "All" or r["status"] == status)
                and (which == "Both" or r["result"] == which) and (only is None or r["nct_id"] == only)]
        waiting = sum(r["status"] == "Waiting" for r in queue)
        st.caption(f"{v.plural(len(queue), 'result')} in the queue, {waiting} waiting. Showing {len(rows)}.")
        st.dataframe([{k: x for k, x in r.items() if k not in ("patient_id", "rollup")} for r in rows],
                     hide_index=True)

        if rows:
            with st.form("decide"):
                st.markdown("**Record a decision**")
                item = st.selectbox("Result", range(len(rows)), format_func=lambda i: (
                    f"{rows[i]['patient']} · {rows[i]['nct_id']} · {rows[i]['result']} · {rows[i]['status']}"))
                decision = st.radio("Decision", ["confirm", "reject"], horizontal=True,
                                    format_func={"confirm": "Confirm the result", "reject": "Reject the result"}.get)
                reviewer = st.text_input("Your name", key="reviewer")
                note = st.text_input("Note (optional)", max_chars=1000)
                if st.form_submit_button("Save decision"):
                    if not reviewer.strip():
                        st.error("Add your name first: every decision records who made it.")
                    else:
                        r = rows[item]
                        try:
                            api.decide(r["nct_id"], decision, reviewer.strip(), note, patient_id=r["patient_id"])
                            st.session_state["saved"] = (f"Saved: {r['patient']} · {r['nct_id']} {decision}ed by "
                                                         f"{reviewer.strip()}.")
                            st.rerun()
                        except ApiError as e:
                            show_error(e, "Not saved")
        if st.session_state.get("saved"):
            st.success(st.session_state.pop("saved"))
        st.markdown("**Recorded decisions**")
        if decisions:
            st.dataframe(v.decision_rows(decisions), hide_index=True)
        else:
            st.caption("None yet.")
        st.caption("Decisions are stored by POST /decisions in outputs/ledger/decisions.jsonl on the API's side.")

# ---------------------------------------------------------------- 5. How we check it
with tab_proof:
    try:
        ev = api.evidence()
    except ApiError as e:
        show_error(e, "Could not load the evidence")
        ev = None
    if ev:
        st.dataframe([{"what was checked": r["what_was_checked"], "result": r["result"], "source": r["source"]}
                      for r in ev["evidence"]], hide_index=True)
        if ev["not_available"]:
            st.caption("Not available in this deployment: " + ", ".join(ev["not_available"]))
    st.markdown("""
**What Eligo does:** downloads a registry snapshot and reconciles it against the source counts; flattens and audits
it; has an LLM turn criteria lines into rules under a fixed contract, with every response recorded so a run can be
replayed; compares the LLM's age and sex rules with the registry's own fields; checks rules against a patient with
plain code; matches related condition codes through the SNOMED CT hierarchy; and explains results through an agent
whose quotes are checked word for word.

**What it does not do:** decide eligibility (a coordinator does); read labs, medications, procedures or pregnancy
from the record (rules on these show as not checked); check conditions that are not mapped to codes yet; extract a
new trial on request; or use real patient data.
""")
