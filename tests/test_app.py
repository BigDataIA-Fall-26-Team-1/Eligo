"""Tests for the app (app/streamlit_app.py, app/api_client.py, app/view.py), Part 8 #54 and #55.

The app talks to the real API code (src/eligo/api.py) through FastAPI's TestClient, which is an httpx client, so no
server is started. The API runs on the made-up data and fake agent from tests/test_api.py. One test checks the app's
client against the committed reports when the real data is pulled (skipped in CI)."""

import csv
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "tests"))

import api_client  # noqa: E402
import view as v  # noqa: E402
from api_client import ApiError, EligoClient  # noqa: E402
from eligo import api  # noqa: E402
from test_api import LIVE_A, LIVE_B, FakeAgent, FakeData  # noqa: E402

APP = str(ROOT / "app" / "streamlit_app.py")
NEW = {"age_years": 45, "sex": "female", "current_conditions": ["Diabetes mellitus type 2 (disorder)"]}
RECORDED = [   # what agent_eval.QUESTIONS gives through GET /questions: patient, trial (None: all trials), question
    {"kind": "what_to_collect", "patient_id": LIVE_A, "typed_in_patient": None, "nct_id": None,
     "question": "What should I collect next for this patient?"},
    {"kind": "why_excluded", "patient_id": LIVE_B, "typed_in_patient": None, "nct_id": "NCT00000001",
     "question": "Why was this patient excluded from NCT00000001?"},
    {"kind": "why_needs_info", "patient_id": None, "typed_in_patient": NEW, "nct_id": "NCT00000001",
     "question": "Why is this new patient's result possible_needs_info?"},
]


@pytest.fixture
def env(tmp_path, monkeypatch):
    data, agent, screens = FakeData(tmp_path), FakeAgent(), {}
    reports = tmp_path / "reports"
    reports.mkdir()
    settings = {**api.API_DEFAULTS, "agent_mode": "replay", "reports_dir": reports, "max_screens": 50,
                "decisions_path": tmp_path / "ledger" / "decisions.jsonl",
                "suggested_questions": ["What should I collect next for this patient?",
                                        "Why is this patient possible_needs_info for {nct_id}?"]}
    api.app.dependency_overrides.update({api.get_data: lambda: data, api.get_settings: lambda: settings,
                                         api.get_explainer: lambda: agent, api.get_screens: lambda: screens,
                                         api.get_recorded: lambda: RECORDED})
    monkeypatch.setattr(api_client, "HTTP_FACTORY", lambda: TestClient(api.app))
    yield {"client": EligoClient(), "agent": agent, "settings": settings}
    api.app.dependency_overrides.clear()


# ---------------------------------------------------------------- the client

def test_client_reads_the_api(env):
    c = env["client"]
    assert c.health()["extracted_trials"] == 2
    assert [p["patient_id"] for p in c.patients()] == [LIVE_A, LIVE_B]
    r = c.screen(patient_id=LIVE_A)
    assert {t["nct_id"]: t["rollup"] for t in r["trials"]} == {"NCT00000001": "possible_needs_info",
                                                               "NCT00000002": "possible_match"}
    assert c.why(r["screen_id"], "What should I collect next for this patient?")["declined"] is False
    assert [x["nct_id"] for x in c.trials()] == ["NCT00000001", "NCT00000002"]
    assert c.trial_patients("NCT00000001", "excluded")["patients"][0]["patient_id"] == LIVE_B
    assert [ln["line_no"] for ln in c.criteria("NCT00000001")["lines"]] == [1, 2, 3, 4, 5, 6]


def test_client_turns_refusals_into_api_errors(env):
    c = env["client"]
    with pytest.raises(ApiError) as e:
        c.screen(patient_id="nobody")
    assert (e.value.status, e.value.code) == (404, "patient_not_found")
    with pytest.raises(ApiError) as e:
        c.screen(patient={"age_years": 200, "sex": "female"})
    assert e.value.status == 422 and "age_years" in e.value.message
    with pytest.raises(ApiError) as e:
        c.why("no-such-screen", "Why?")
    assert e.value.code == "screen_not_found"


def test_client_keeps_a_declined_agent_answer(env):
    from test_api import _declined
    env["agent"].reply = _declined("tool_refused:not_extracted")
    c = env["client"]
    ans = c.why(c.screen(patient_id=LIVE_A)["screen_id"], "Why?")
    assert ans["declined"] is True and ans["http_status"] == 409 and ans["answer"] == "fixed message"


def test_client_reports_an_unreachable_api(monkeypatch):
    monkeypatch.setenv("ELIGO_API_URL", "http://127.0.0.1:9")
    with pytest.raises(ApiError) as e:
        EligoClient().health()
    assert e.value.code == "api_unreachable" and "127.0.0.1:9" in e.value.message


def test_decisions_through_the_client(env):
    c = env["client"]
    c.decide("NCT00000001", "confirm", "Preksha", "HbA1c checked", patient_id=LIVE_A)
    assert [d["reviewer"] for d in c.decisions(nct_id="NCT00000001")] == ["Preksha"]


# ---------------------------------------------------------------- labels and tables (#55)

def test_one_label_set_and_no_eligibility_claim():
    assert set(v.ROLLUP_LABELS) == set(v.ROLLUP_ORDER) == set(v.ROLLUP_HELP)
    words = " ".join([*v.ROLLUP_LABELS.values(), *v.ROLLUP_HELP.values(), *v.OUTCOME_LABELS.values()]).lower()
    assert "eligible" not in words


def test_plural_cut_and_evidence():
    assert v.plural(1, "rule") == "1 rule" and v.plural(2, "rule") == "2 rules" and v.plural(0, "line") == "0 lines"
    assert v.evidence_text({"rules_evaluated": 1, "coverage": {"manual_review_lines": 1}}) == \
        "1 rule checked; 1 line needs manual review"
    assert v.evidence_text({"rules_evaluated": 3, "coverage": {"manual_review_lines": 0}}) == \
        "3 rules checked; 0 lines need manual review"
    title = "A Study of Semaglutide Once Weekly Versus Placebo in Adults With Type 2 Diabetes and Kidney Disease"
    short = v.cut(title, 40)
    assert short.endswith("...") and title.startswith(short[:-3]) and title[len(short) - 3] == " "
    assert v.cut("Short title", 40) == "Short title"


def test_line_and_decline_labels_are_plain_words():
    codes = ["rule", "low_confidence", "not_a_criterion", "decline:subjective", "decline:out_of_catalog",
             "schema_refused:both_rule_and_decline", "schema_refused:span_not_found", "inclusion_disjunction",
             "cohort_specific", "none_declared", "no_section_heading", "non_patient_population", "not_recorded", None]
    group_labels = {label for label, _ in v.LINE_GROUPS.values()}
    for c in codes:
        label = v.line_label(c)
        assert "_" not in label and (label in group_labels or label.startswith("Left for a person: ")), label
    assert v.line_label("rule") == "Used in matching" and v.line_label("cohort_specific") == (
        "Left for a person: it applies to one study group only")
    for c in ["eligibility_question", "out_of_scope", "citation_failed", "tool_refused:not_found",
              "tool_refused:patient_deceased", "tool_error:FileNotFoundError", "rollup_mismatch"]:
        assert "_" not in v.agent_decline_label(c), c


def test_next_steps_split_ask_from_not_checkable():
    trials = [
        {"nct_id": "NCT1", "rollup": "possible_needs_info", "rule_results": [
            {"field": "lab_range", "item": "HbA1c", "outcome": "unknown", "reason": "lab_range not matched in prototype"},
            {"field": "condition_present", "value_text": "heart failure", "outcome": "unknown",
             "reason": "term 'heart failure' not mapped"},
            {"field": "age", "outcome": "pass", "reason": "age 60"}]},
        {"nct_id": "NCT2", "rollup": "possible_needs_info", "rule_results": [
            {"field": "lab_range", "item": "HbA1c", "outcome": "unknown", "reason": "x"},
            {"field": "pregnancy", "outcome": "unknown", "reason": "x"}]},
        {"nct_id": "NCT3", "rollup": "excluded", "rule_results": [   # excluded trials need nothing collected
            {"field": "pregnancy", "outcome": "unknown", "reason": "x"}]},
    ]
    ask, not_checkable = v.next_steps(trials)
    assert [(r["What to find out"], r["Trials waiting on it"]) for r in ask] == [("Lab result: HbA1c", 2),
                                                                                ("Pregnancy status", 1)]
    assert [r["What to find out"] for r in not_checkable] == ["Condition the trial asks about: heart failure"]


def test_only_recorded_questions_are_offered_in_replay():
    assert v.recorded_for(RECORDED, {"patient_id": LIVE_A}, None) == ["What should I collect next for this patient?"]
    assert v.recorded_for(RECORDED, {"patient_id": LIVE_A}, "NCT00000001") == []
    assert v.recorded_for(RECORDED, {"patient_id": LIVE_B}, "NCT00000001") == ["Why was this patient excluded from "
                                                                              "NCT00000001?"]
    typed = {**NEW, "past_conditions": []}   # the app always sends both condition lists
    assert v.recorded_for(RECORDED, {"patient": typed}, "NCT00000001") == [
        "Why is this new patient's result possible_needs_info?"]
    assert v.recorded_for(RECORDED, {"patient": {**typed, "age_years": 46}}, "NCT00000001") == []
    assert v.recorded_pairs(RECORDED) == ("aaaaaaaa with all trials; bbbbbbbb with NCT00000001; "
                                          "a typed-in patient (45, female) with NCT00000001")


def test_review_queue_shows_latest_decision_and_waiting_first():
    view = {"patients": [
        {"patient_id": "p1", "short_id": "p1", "age_years": 60, "sex": "female", "rollup": "possible_match",
         "n_pass": 2, "n_fail": 0, "n_unknown": 0, "rules_evaluated": 2},
        {"patient_id": "p2", "short_id": "p2", "age_years": 50, "sex": "male", "rollup": "possible_needs_info",
         "n_pass": 1, "n_fail": 0, "n_unknown": 1, "rules_evaluated": 2},
        {"patient_id": "p3", "short_id": "p3", "age_years": 40, "sex": "male", "rollup": "excluded",
         "n_pass": 0, "n_fail": 1, "n_unknown": 0, "rules_evaluated": 2}]}
    decisions = [{"patient_id": "p1", "nct_id": "NCT1", "decision": "reject", "reviewer": "A", "note": "",
                  "ts_utc": "2026-12-14T10:00:00.000000Z"},
                 {"patient_id": "p1", "nct_id": "NCT1", "decision": "confirm", "reviewer": "B", "note": "rechecked",
                  "ts_utc": "2026-12-14T11:00:00.000000Z"}]
    q = v.review_queue({"NCT1": view}, decisions, {"NCT1": "Trial one"})
    assert [(r["Patient"], r["Status"], r["Reviewer"]) for r in q] == [("p2", "Waiting", ""), ("p1", "Advanced", "B")]
    assert all(not k.startswith("_") for k in v.shown(q[0]))


def test_decision_reason_is_saved_in_the_note_and_read_back():
    note = v.note_with_reason("reject", "Rule looks misparsed", "line 17 is the healthy-control rule")
    assert note == "[Pre-screen exclude: rule looks misparsed] line 17 is the healthy-control rule"
    assert v.split_reason(note) == ("rule looks misparsed", "line 17 is the healthy-control rule")
    assert v.note_with_reason("confirm", "", "") == "[Advance to investigator review]"
    assert v.split_reason("plain note") == ("", "plain note")
    assert "eligible" not in " ".join([*v.DECISION_LABELS.values(), *v.STATUS_WORDS.values()]).lower()


def test_prescreening_log_has_no_identity_columns():
    decisions = [{"patient_id": "p1234567-xyz", "nct_id": "NCT1", "decision": "reject", "reviewer": "A",
                  "note": "[Pre-screen exclude: out of scope] arm B only", "ts_utc": "2026-12-14T10:00:00.000000Z"}]
    rows = v.log_rows(decisions, {("p1234567-xyz", "NCT1"): "Possible match"})
    assert list(rows[0]) == list(v.LOG_COLUMNS)
    assert rows[0]["Patient"] == "p1234567" and rows[0]["Reason"] == "out of scope" and rows[0]["Note"] == "arm B only"
    text = v.log_csv(rows)
    assert text.splitlines()[0] == ",".join(v.LOG_COLUMNS) and "p1234567-xyz" not in text
    assert not any(w in text.lower() for w in ("birth", "name,", "address"))


def test_first_failed_criterion_for_excluded_trials():
    t = {"rule_results": [
        {"line_no": 9, "rule_index": 0, "outcome": "fail", "source_span": "Later line", "reason": "r9"},
        {"line_no": 3, "rule_index": 0, "outcome": "fail", "source_span": "Type 2 diabetes", "reason": "not in record"},
        {"line_no": 1, "rule_index": 0, "outcome": "pass", "source_span": "Adults", "reason": "ok"}]}
    assert v.first_fail(t) == 'Line 3: "Type 2 diabetes" (not in record)'
    assert v.first_fail({"rule_results": []}) is None


def test_criteria_rows_by_section_and_group():
    crit = {"lines": [{"line_no": 1, "section": "inclusion", "text": "Inclusion Criteria:", "category": "not_a_criterion"},
                      {"line_no": 2, "section": "inclusion", "text": "Aged 18 or older", "category": "rule"},
                      {"line_no": 5, "section": "exclusion", "text": "Investigator's opinion", "category": "decline:subjective"}]}
    rules = [{"line_no": 2, "field": "age", "op": "gte", "value_number": 18.0, "value_text": None, "unit": "years"}]
    rows = v.criteria_rows(crit, rules, section="inclusion", groups={"used", "held", "person"})
    assert rows == [{"Line": 2, "Criterion": "Aged 18 or older", "What Eligo did with it": "Used in matching",
                     "Rule(s) it became": "Age >= 18 years"}]
    ex = v.criteria_rows(crit, rules, section="exclusion")
    assert ex[0]["What Eligo did with it"] == "Left for a person: it needs a clinician's judgement"
    cards = dict((k, n) for k, n, _ in v.coverage_cards({"lines_in": 8, "rule_lines": 3, "low_confidence_lines": 1,
                                                        "declined_lines": 2, "triaged_lines": 1, "refused_lines": 1}))
    assert cards == {"Criteria lines in total": 8, "Used in matching": 3, "Held back for review": 1,
                     "Left for a person to read": 4}


def test_trial_facts_and_held_rules_for_a_looked_up_trial():
    facts = dict(v.trial_facts({"overall_status": "RECRUITING", "last_update_post_date": "2026-11-20",
                                "min_age_raw": "18 Years", "max_age_raw": None, "sex": "ALL", "phases": ["PHASE2"],
                                "conditions": ["Type 2 Diabetes"], "n_sites": 3}))
    assert facts["Status in the snapshot"] == "Recruiting" and facts["Ages"] == "18 Years" and facts["Sex"] == "All"
    held = {"lines_in": 4, "rules_written": 1, "llm_calls": 2, "categories": {"rule": 1, "decline:administrative": 1},
            "rules": [{"line_no": 2, "rule_index": 0, "section": "inclusion", "field": "age", "op": "gte",
                       "value_number": 18.0, "value_text": None, "unit": "years", "source_span": "Adults 18+",
                       "confidence": 0.95, "line_category": "rule"}]}
    assert v.held_rule_rows(held)[0]["Rule"] == "Age >= 18 years"
    assert dict((k, n) for k, n, _ in v.held_summary(held))["Left for a person to read"] == 1


# ---------------------------------------------------------------- the page itself, through the API

def _app():
    from streamlit.testing.v1 import AppTest
    import streamlit as st
    st.cache_data.clear()
    st.cache_resource.clear()
    return AppTest.from_file(APP, default_timeout=30)


def test_app_runs_every_tab_through_the_api(env):
    at = _app().run()
    assert not at.exception, at.exception
    md = " ".join(m.value for m in at.markdown)
    assert 'Possible match</div><div class="rnum">1<' in md and 'Needs information</div><div class="rnum">1<' in md
    headings = [m.value for m in at.markdown if m.value.startswith("#### ")]
    assert "#### Needs information (1)" in headings and "#### Possible match (1)" in headings   # same labels
    assert "Rules extracted from 2 trials" in md and "Synthetic patients only, not for clinical use" in md
    assert any("Lab result: HbA1c" in t.value.to_string() for t in at.dataframe)    # ask the patient
    for page in ("Patients for a trial", "Trial criteria", "Look up any trial", "Review queue",
                 "How results are checked"):
        at.radio(key="page").set_value(page).run()
        assert not at.exception, (page, at.exception)
        assert "Synthetic patients only, not for clinical use" in " ".join(m.value for m in at.markdown), page
        if page == "Review queue":
            assert any("Waiting" in t.value.to_string() for t in at.dataframe)


def test_app_ask_why_and_record_a_decision(env):
    at = _app().run()
    next(b for b in at.button if b.label == "Ask").click().run()
    assert not at.exception, at.exception
    assert any("HbA1c is not matched yet" in s.value for s in at.success)
    assert env["agent"].calls[-1][2] == "What should I collect next for this patient?"

    at.radio(key="page").set_value("Review queue").run()
    at.text_input(key="reviewer").set_value("Preksha")   # inside the form: sent with the submit click
    next(b for b in at.button if b.label == "Save decision").click().run()
    assert not at.exception, at.exception
    saved = env["settings"]["decisions_path"].read_text().splitlines()
    assert len(saved) == 1 and '"reviewer": "Preksha"' in saved[0]
    assert any(s.value.startswith("Saved:") for s in at.success)


def test_app_offers_nothing_unrecorded_in_replay(env):
    at = _app().run()
    at.selectbox(key="pid").set_value(LIVE_B).run()   # LIVE_B has a recorded question only for NCT00000001
    assert not at.exception, at.exception
    assert any("No answers are recorded for this patient and a question about all trials" in i.value
               and "bbbbbbbb with NCT00000001" in i.value for i in at.info)
    q = next(s for s in at.selectbox if s.label == "Question")
    assert q.options == ["Type my own question"]


def test_app_says_so_when_the_api_is_down(monkeypatch):
    monkeypatch.setattr(api_client, "HTTP_FACTORY", None)
    monkeypatch.setenv("ELIGO_API_URL", "http://127.0.0.1:9")
    at = _app().run()
    assert not at.exception
    assert any("Cannot reach the Eligo API at http://127.0.0.1:9" in e.value for e in at.error)


# ---------------------------------------------------------------- live vs reports through the app's client (#54)

def test_app_client_matches_committed_reports_for_real_patients():
    """When the real data is pulled: the app's client, through the API, must reproduce reports/match_summary.csv."""
    needed = ("data/rules/20261201T0531Z/rules.parquet", "data/patients/csv/patients.csv",
              "data/flat/20261201T0531Z/trials.parquet", "reports/match_summary.csv")
    if not all((ROOT / n).exists() for n in needed):
        pytest.skip("real rules, patients, flat tables or match_summary.csv not present")
    api.app.dependency_overrides.clear()
    client = EligoClient(http=TestClient(api.app))
    with open(ROOT / "reports/match_summary.csv", newline="", encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    for pid in sorted({r["patient_id"] for r in expected})[:5]:
        got = {t["nct_id"]: t["rollup"] for t in client.screen(patient_id=pid)["trials"]}
        assert got == {r["nct_id"]: r["rollup"] for r in expected if r["patient_id"] == pid}
    nct = expected[0]["nct_id"]   # the trial view agrees with the same reports
    tv = {p["patient_id"]: p["rollup"] for p in client.trial_patients(nct)["patients"]}
    assert tv == {r["patient_id"]: r["rollup"] for r in expected if r["nct_id"] == nct}


def test_look_up_tab_checks_the_nct_id(env):
    at = _app().run()
    at.radio(key="page").set_value("Look up any trial").run()
    at.text_input(key="lookup_id").set_value("nct123").run()
    assert not at.exception, at.exception
    assert any("NCT followed by 8 digits" in e.value for e in at.error)
    at.text_input(key="lookup_id").set_value("NCT99999999").run()
    assert not at.exception, at.exception
    assert any("NCT99999999 is not in the snapshot" in e.value for e in at.error)


def test_open_in_screen_a_patient_switches_the_page(env):
    at = _app().run()
    at.radio(key="page").set_value("Patients for a trial").run()
    next(b for b in at.button if b.label == "Open in Screen a patient").click().run()
    assert not at.exception, at.exception
    assert at.radio(key="page").value == "Screen a patient"
