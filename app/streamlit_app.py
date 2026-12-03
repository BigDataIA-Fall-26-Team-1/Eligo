"""Eligo demo: screen any patient against the extracted trial rules, live.

Matching is the pipeline's own code (eligo.match.match), run on the spot for the patient
on screen: no LLM, no network, no API key. Every other number is read from reports/.
Run from the repo root:  streamlit run app/streamlit_app.py
"""

import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo import demo_data as dd  # noqa: E402
from eligo import match as m  # noqa: E402
from eligo.config import load_params  # noqa: E402

P = load_params()
REPORTS = REPO_ROOT / P["paths"]["reports"]
SNAP = json.loads((REPORTS / "manifest.json").read_text())["snapshot_id"]
PP = P["patients"]
REF = date.fromisoformat(str(PP["reference_date"]))

st.set_page_config(page_title="Eligo", layout="wide")


@st.cache_data
def load():
    rules = dd.load_rules(REPO_ROOT / P["paths"]["rules"] / SNAP / "rules.parquet")
    mapping_rows = dd.read_csv_dicts(REPO_ROOT / PP["conditions_mapping"])
    coverage = dd.read_csv_dicts(REPORTS / "coverage.csv")
    patients = dd.read_csv_dicts(REPO_ROOT / PP["dir"] / "patients.csv")
    conditions = dd.read_csv_dicts(REPO_ROOT / PP["dir"] / "conditions.csv")
    trials = sorted({r["nct_id"] for r in coverage})
    try:
        ids = ", ".join(f"'{t}'" for t in trials)
        flat = REPO_ROOT / P["paths"]["flat"] / SNAP
        titles = dict(dd.load_parquet(flat / "trials.parquet", f"WHERE nct_id IN ({ids})")[["nct_id", "brief_title"]]
                      .itertuples(index=False))
        criteria = dd.load_parquet(flat / "criteria_lines.parquet", f"WHERE nct_id IN ({ids})")
    except Exception:
        titles, criteria = {}, None
    return rules, mapping_rows, coverage, patients, conditions, trials, titles, criteria


rules, mapping_rows, coverage, patients_rows, conditions_rows, trials, titles, criteria = load()
mapping = m.load_mapping(REPO_ROOT / PP["conditions_mapping"])
options = dd.condition_options(mapping_rows)
picker = dd.living_patients(patients_rows, REF)
sample = dd.read_json(REPORTS / "sample.json")

st.title("Eligo: clinical trial pre-screening")
st.markdown(f"Free-text eligibility criteria from **{len(trials)} recruiting {sample.get('area_name', '')} trials** "
            "were turned into validated rules. Pick or describe a patient and the rules are checked live, with the "
            "reason and the exact criterion behind every answer.")
st.warning("Synthetic patients (Synthea). Not for clinical use. A coordinator reviews every result; nothing here is "
           "an eligibility decision.")

tab_screen, tab_trial, tab_proof = st.tabs(["1. Screen a patient", "2. Inside a trial", "3. How we know it is right"])

# ---------- 1. Screen a patient ----------
with tab_screen:
    left, right = st.columns([1, 2])
    with left:
        mode = st.radio("Patient", ["Describe a new patient", "Pick a synthetic patient"], horizontal=False)
        if mode == "Describe a new patient":
            age = st.number_input("Age (years)", min_value=0, max_value=120, value=60, step=1)
            sex = st.radio("Sex", ["female", "male"], horizontal=True)
            current = st.multiselect("Current conditions", list(options))
            past = st.multiselect("Past conditions (resolved)", [o for o in options if o not in current])
            st.caption(f"Only conditions the rules can check are listed ({len(options)} mapped). "
                       "Labs, medications and pregnancy are not matched yet, so they show as 'needs information'.")
            patient, conds = dd.form_patient(int(age), sex, current, past, options, REF)
            who = f"new patient, {int(age)}, {sex}"
        else:
            st.markdown("**Demo pairs**")
            for prefix, nct, text in dd.DEMO_PAIRS:
                pid = dd.resolve_prefix(picker, prefix)
                if st.button(f"{prefix} · {nct}", help=text, disabled=pid is None, key=f"pair_{prefix}"):
                    st.session_state["pid"], st.session_state["focus"] = pid, nct
            labels = {r["Id"]: f"{r['short_id']} · {r['age']} · {r['sex']}" for r in picker}
            if st.session_state.get("pid") not in labels:
                st.session_state["pid"] = picker[0]["Id"]
            pid = st.selectbox("Synthetic patient (short id · age · sex)", list(labels), format_func=labels.get,
                               key="pid")
            patient = next(p for p in patients_rows if p["Id"] == pid)
            conds = [c for c in conditions_rows if c["PATIENT"] == pid]  # used for matching only, never shown
            who = labels[pid]

    results, summary = dd.screen(patient, conds, rules, mapping, coverage, REF)
    with right:
        st.subheader(f"Results for {who}")
        c = summary["rollup"].value_counts()
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Possible match", int(c.get("possible_match", 0)))
        k2.metric("Needs information", int(c.get("possible_needs_info", 0)))
        k3.metric("Excluded", int(c.get("excluded", 0)))
        k4.metric("Review manually", int(c.get("no_rules", 0)))

        q = dd.next_questions(results, summary, rules)
        if len(q):
            st.markdown("**What to collect next** (would resolve 'needs information' trials)")
            st.dataframe(q, hide_index=True)

        focus = st.session_state.get("focus")
        for rollup in dd.ROLLUP_ORDER:
            group = summary[summary["rollup"] == rollup]
            if group.empty:
                continue
            st.markdown(f"#### {dd.ROLLUP_LABELS[rollup]} ({len(group)})")
            for row in group.to_dict("records"):
                title = titles.get(row["nct_id"], "")
                with st.expander(f"{row['nct_id']}  {title[:90]}  ·  {row['evidence']}",
                                 expanded=row["nct_id"] == focus):
                    st.dataframe(dd.why(results, rules, row["nct_id"]), hide_index=True)
                    st.caption(f"{row['declined_lines']} declined, {row['low_confidence_lines']} low confidence, "
                               f"{row['triaged_lines']} triaged, {row['refused_lines']} refused. "
                               "See tab 2 for every line of this trial.")
        st.caption("Computed live by src/eligo/match.py, the same code that writes reports/match_results.csv.")

# ---------- 2. Inside a trial ----------
with tab_trial:
    st.markdown("Each line of a trial's eligibility text, and what the pipeline did with it.")
    nct = st.selectbox("Trial", trials, format_func=lambda t: f"{t}  {titles.get(t, '')[:100]}")
    st.dataframe(dd.line_breakdown(coverage, nct), hide_index=True)
    if criteria is None:
        st.info("Pull the flattened tables to see the criteria text: dvc pull data/flat")
    else:
        t = dd.trial_lines(criteria, coverage, rules, nct)
        if st.checkbox("Hide headings and blank lines", value=True):
            t = t[t["what happened"] != "Not a criterion (heading or blank)"]
        st.dataframe(t, hide_index=True)
    st.caption("Sources: reports/coverage.csv, data/rules (rules.parquet), data/flat (criteria_lines.parquet).")

# ---------- 3. How we know it is right ----------
with tab_proof:
    st.dataframe(dd.evidence(REPORTS), hide_index=True)
    st.markdown("""
**Working today:** full registry snapshot ingested and reconciled; flatten and audit; rule extraction with a validated
contract and replayed LLM responses; crosscheck against registry fields; live, deterministic matching of any patient.

**Planned for 18 December:** any new trial by NCT ID (live extraction with human review); ontology (MeSH, SNOMED CT,
UMLS) so related codes match; lab, medication and pregnancy matching; MCP server and an agent that explains these
results in plain language (it never decides eligibility); FastAPI and AWS deployment.
""")
