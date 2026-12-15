"""Tests for src/eligo/api.py (Part 8). Made-up data through the real data layer (mcp_data.EligoData's own methods)
and the real matching code; the agent is replaced by a fake, so no LLM and no API key. One test checks the API
against the committed reports when the real data is pulled (skipped in CI)."""

import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import api  # noqa: E402
from eligo import match as m  # noqa: E402
from eligo.agent_contracts import AgentAnswer  # noqa: E402
from eligo.llm_client import CacheMissError  # noqa: E402
from eligo.mcp_data import EligoData, condition_labels  # noqa: E402

REF = date(2026, 12, 1)
LIVE_A, LIVE_B, DEAD = "aaaaaaaa-0000", "bbbbbbbb-0000", "dddddddd-0000"
RULES = [
    {"nct_id": "NCT00000001", "line_no": 3, "rule_index": 0, "section": "inclusion", "field": "age", "op": "gte",
     "value_number": 18.0, "value_text": None, "unit": "years", "item": None, "window": None, "value_years": 18.0,
     "source_span": "aged 18 or older", "line_category": "rule", "section_qualifier": None, "confidence": 0.9,
     "prompt_version": "v1", "model_id": "m"},
    {"nct_id": "NCT00000001", "line_no": 4, "rule_index": 0, "section": "inclusion", "field": "condition_present",
     "op": "present", "value_number": None, "value_text": "type 2 diabetes", "unit": None, "item": None,
     "window": None, "value_years": None, "source_span": "type 2 diabetes", "line_category": "rule",
     "section_qualifier": None, "confidence": 0.9, "prompt_version": "v1", "model_id": "m"},
    {"nct_id": "NCT00000001", "line_no": 5, "rule_index": 0, "section": "inclusion", "field": "lab_range", "op": "lte",
     "value_number": 10.5, "value_text": None, "unit": "%", "item": "HbA1c", "window": None, "value_years": None,
     "source_span": "HbA1c <= 10.5%", "line_category": "rule", "section_qualifier": None, "confidence": 0.9,
     "prompt_version": "v1", "model_id": "m"},
    {"nct_id": "NCT00000002", "line_no": 2, "rule_index": 0, "section": "exclusion", "field": "condition_present",
     "op": "present", "value_number": None, "value_text": "stroke", "unit": None, "item": None, "window": None,
     "value_years": None, "source_span": "history of stroke", "line_category": "rule", "section_qualifier": None,
     "confidence": 0.9, "prompt_version": "v1", "model_id": "m"},
]
COVERAGE = ([{"nct_id": "NCT00000001", "line_no": str(i), "category": c, "detail": ""} for i, c in
             [(1, "not_a_criterion"), (2, "not_a_criterion"), (3, "rule"), (4, "rule"), (5, "rule"),
              (6, "decline:subjective")]]
            + [{"nct_id": "NCT00000002", "line_no": "2", "category": "rule", "detail": ""}])
MAPPING_ROWS = [
    {"rule_term": "type 2 diabetes", "snomed_code": "44054006", "description": "Diabetes mellitus type 2 (disorder)",
     "match_on": "active"},
    {"rule_term": "stroke", "snomed_code": "230690007", "description": "Cerebrovascular accident (disorder)",
     "match_on": "ever"},
]
PATIENTS = [
    {"Id": LIVE_A, "BIRTHDATE": "1966-06-01", "DEATHDATE": "", "GENDER": "F"},
    {"Id": LIVE_B, "BIRTHDATE": "2012-06-01", "DEATHDATE": "", "GENDER": "M"},
    {"Id": DEAD, "BIRTHDATE": "1940-01-01", "DEATHDATE": "2020-01-01", "GENDER": "M"},
]
CONDITIONS = [{"PATIENT": LIVE_A, "CODE": "44054006", "STOP": ""},
              {"PATIENT": LIVE_B, "CODE": "230690007", "STOP": "2019-01-01"}]
RECORDED = [{"kind": "what_to_collect", "patient_id": LIVE_A, "typed_in_patient": None, "nct_id": "NCT00000001",
             "question": "What should I collect next for this patient?"}]
IN_SNAPSHOT = {"NCT00000001", "NCT00000002", "NCT00000099"}   # NCT00000099 exists but is not extracted


class FakeData(EligoData):
    """EligoData with its real matching, patient and coverage methods, fed made-up rows instead of files.
    Only the Parquet reads (trial facts, criteria lines) are replaced."""

    def __init__(self, tmp):
        p = tmp / "mapping.csv"
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(MAPPING_ROWS[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(MAPPING_ROWS)
        self.snapshot_id, self.ref = "TESTSNAP", REF
        self.defaults = {"criteria_page_size": 200, "criteria_page_max": 500, "search_limit": 20,
                         "search_limit_max": 50, "include_reasons": True}
        self.coverage_rows = COVERAGE
        self.extracted = sorted({r["nct_id"] for r in COVERAGE})
        self._cov = m.trial_coverage(COVERAGE)
        self._nac = Counter(r["nct_id"] for r in COVERAGE if r["category"] == "not_a_criterion")
        self._line_cat = {(r["nct_id"], int(r["line_no"])): (r["category"], r["detail"] or None) for r in COVERAGE}
        self.rules = RULES
        self.mapping = m.load_mapping(p)
        self.mapping_rows = MAPPING_ROWS
        self.labels = condition_labels(MAPPING_ROWS)
        self._description = {r["snomed_code"]: r["description"] for r in MAPPING_ROWS}
        self.patients = {x["Id"]: x for x in PATIENTS}
        self.conditions = CONDITIONS
        self._extracted_lines = {n: [{"nct_id": n, "line_no": int(r["line_no"]), "section": "inclusion",
                                      "section_qualifier": None, "kind": "item", "depth": 0, "parent_line_no": None,
                                      "raw_text": f"line {r['line_no']}", "clean_text": f"line {r['line_no']}"}
                                     for r in COVERAGE if r["nct_id"] == n] for n in self.extracted}

    def trial_exists(self, nct_id):
        return nct_id in IN_SNAPSHOT

    def _load_lines(self, nct_ids):
        return {}

    def trial(self, nct_id):
        if nct_id not in IN_SNAPSHOT:
            return None
        return {"nct_id": nct_id, "brief_title": f"Trial {nct_id[-1]}",
                "extraction_status": "extracted" if self.is_extracted(nct_id) else "not_extracted"}


class FakeAgent:
    def __init__(self):
        self.calls, self.reply = [], None

    async def __call__(self, patient, nct_id, question, mode):
        self.calls.append((patient, nct_id, question, mode))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply or AgentAnswer(run_id="r1", answer="Line 5 is unknown: HbA1c is not matched yet.",
                                         citations=[], outcome_summary="NCT00000001: possible_needs_info",
                                         missing_information=[], declined=False)


@pytest.fixture
def env(tmp_path):
    data, agent, screens = FakeData(tmp_path), FakeAgent(), {}
    reports = tmp_path / "reports"
    reports.mkdir()
    settings = {**api.API_DEFAULTS, "agent_mode": "replay", "reports_dir": reports, "max_screens": 3,
                "decisions_path": tmp_path / "ledger" / "decisions.jsonl",
                "suggested_questions": ["What should I collect next for this patient?"]}
    api.app.dependency_overrides.update({api.get_data: lambda: data, api.get_settings: lambda: settings,
                                         api.get_explainer: lambda: agent, api.get_screens: lambda: screens,
                                         api.get_recorded: lambda: RECORDED})
    yield {"client": TestClient(api.app), "data": data, "agent": agent, "screens": screens, "settings": settings,
           "reports": reports}
    api.app.dependency_overrides.clear()


def _screen(c, **body):
    return c.post("/screen", json=body)


# ---------------------------------------------------------------- reference data

def test_health_and_reference_endpoints(env):
    c = env["client"]
    h = c.get("/health").json()
    assert h == {"status": "ok", "snapshot_id": "TESTSNAP", "extracted_trials": 2, "rules": 4, "living_patients": 2,
                 "agent_mode": "replay"}
    assert c.get("/conditions").json()["conditions"] == ["Cerebrovascular accident (disorder)",
                                                         "Diabetes mellitus type 2 (disorder)"]
    pts = c.get("/patients").json()["patients"]
    assert [p["patient_id"] for p in pts] == [LIVE_A, LIVE_B]          # deceased left out
    assert set(pts[0]) == {"patient_id", "short_id", "age_years", "sex"}  # nothing else about a patient
    assert pts[0]["age_years"] == 60 and pts[0]["sex"] == "female"
    q = c.get("/questions").json()
    assert q["suggested_questions"] == ["What should I collect next for this patient?"] and q["recorded"] == RECORDED


def test_recorded_questions_come_from_agent_eval(monkeypatch):
    """GET /questions lists agent_eval.QUESTIONS for the data in use: patient ids, typed-in patients, all-trial
    questions."""
    import types
    fake = types.ModuleType("eligo.agent_eval")
    fake.QUESTIONS = {False: [("R1", "why", "pid-1", "NCT00000001", "Why?"),
                              ("R2", "cross", "pid-1", None, "Which trials?"),
                              ("R3", "new", {"age_years": 45, "sex": "female"}, "NCT00000001", "New?")],
                      True: [("F1", "why", "pid-2", "NCT00000002", "Fixture?")]}
    monkeypatch.setitem(sys.modules, "eligo.agent_eval", fake)
    monkeypatch.setattr(api, "_params", lambda: {"data": {"use_fixture": False}})
    api._recorded_questions.cache_clear()
    try:
        got = api._recorded_questions()
    finally:
        api._recorded_questions.cache_clear()
    assert [(r["patient_id"], r["nct_id"], r["question"]) for r in got] == [
        ("pid-1", "NCT00000001", "Why?"), ("pid-1", None, "Which trials?"), (None, "NCT00000001", "New?")]
    assert got[2]["typed_in_patient"] == {"age_years": 45, "sex": "female"}


# ---------------------------------------------------------------- POST /screen

def test_screen_by_patient_id_is_the_pipeline_match(env):
    c, data = env["client"], env["data"]
    r = _screen(c, patient_id=LIVE_A).json()
    got = {t["nct_id"]: t["rollup"] for t in r["trials"]}
    _, summary = m.match([PATIENTS[0]], CONDITIONS, RULES, data.mapping, COVERAGE, REF)
    assert got == {s["nct_id"]: s["rollup"] for s in summary}
    assert got == {"NCT00000001": "possible_needs_info", "NCT00000002": "possible_match"}
    assert r["rollup_counts"] == {"possible_needs_info": 1, "possible_match": 1}
    assert r["patient"]["short_id"] == "aaaaaaaa" and r["screen_id"] in env["screens"]
    t1 = next(t for t in r["trials"] if t["nct_id"] == "NCT00000001")
    assert [x["outcome"] for x in t1["rule_results"]] == ["pass", "pass", "unknown"]
    lab = t1["rule_results"][2]   # the rule's own values are copied onto its result
    assert (lab["section"], lab["op"], lab["item"], lab["value_number"], lab["unit"]) == ("inclusion", "lte", "HbA1c",
                                                                                         10.5, "%")


def test_screen_typed_in_patient_and_one_trial(env):
    c = env["client"]
    r = _screen(c, patient={"age_years": 15, "sex": "female", "past_conditions": ["Cerebrovascular accident (disorder)"]},
                nct_id="NCT00000002").json()
    assert [(t["nct_id"], t["rollup"]) for t in r["trials"]] == [("NCT00000002", "excluded")]  # history of stroke
    assert r["patient"]["typed_in"] is True and r["patient"]["patient_id"] is None
    assert env["screens"][r["screen_id"]]["patient"]["past_conditions"] == ["Cerebrovascular accident (disorder)"]


@pytest.mark.parametrize("body,status,code", [
    ({"patient": {"age_years": 130, "sex": "female"}}, 422, None),
    ({"patient": {"age_years": 40, "sex": "other"}}, 422, None),
    ({"patient": {"age_years": 40, "sex": "male", "current_conditions": ["Flu"]}}, 422, "unknown_condition"),
    ({"patient_id": LIVE_A, "patient": {"age_years": 40, "sex": "male"}}, 422, None),
    ({}, 422, None),
    ({"patient_id": "nobody"}, 404, "patient_not_found"),
    ({"patient_id": DEAD}, 409, "patient_deceased"),
    ({"patient_id": LIVE_A, "nct_id": "NCT123"}, 422, None),
    ({"patient_id": LIVE_A, "nct_id": "NCT99999999"}, 404, "trial_not_found"),
    ({"patient_id": LIVE_A, "nct_id": "NCT00000099"}, 409, "not_extracted"),
])
def test_screen_validation(env, body, status, code):
    r = _screen(env["client"], **body)
    assert r.status_code == status
    if code:
        assert r.json()["detail"]["code"] == code
    if code == "unknown_condition":
        assert r.json()["detail"]["allowed"] == ["Cerebrovascular accident (disorder)",
                                                 "Diabetes mellitus type 2 (disorder)"]


def test_screens_are_capped(env):
    ids = [_screen(env["client"], patient_id=LIVE_A).json()["screen_id"] for _ in range(5)]
    assert list(env["screens"]) == ids[-3:]


# ---------------------------------------------------------------- GET /screen/{id}/why

def test_why_passes_the_screen_to_the_agent(env):
    c, agent = env["client"], env["agent"]
    sid = _screen(c, patient_id=LIVE_A, nct_id="NCT00000001").json()["screen_id"]
    r = c.get(f"/screen/{sid}/why", params={"question": "What should I collect next for this patient?"})
    assert r.status_code == 200 and r.json()["declined"] is False and r.json()["nct_id"] == "NCT00000001"
    assert agent.calls == [(LIVE_A, "NCT00000001", "What should I collect next for this patient?", "replay")]
    sid2 = _screen(c, patient={"age_years": 45, "sex": "female",
                               "current_conditions": ["Diabetes mellitus type 2 (disorder)"]}).json()["screen_id"]
    c.get(f"/screen/{sid2}/why", params={"question": "Why?", "nct_id": "NCT00000001"})
    assert agent.calls[-1][0] == {"age_years": 45, "sex": "female",
                                  "current_conditions": ["Diabetes mellitus type 2 (disorder)"], "past_conditions": []}


def _declined(code):
    return AgentAnswer(run_id="r", answer="fixed message", citations=[], outcome_summary=None,
                       missing_information=[], declined=True, decline_reason=code)


@pytest.mark.parametrize("reply,status", [
    (_declined("eligibility_question"), 200), (_declined("out_of_scope"), 200), (_declined("citation_failed"), 200),
    (_declined("tool_refused:not_found"), 404), (_declined("tool_refused:invalid_input"), 422),
    (_declined("tool_refused:not_extracted"), 409), (_declined("tool_refused:patient_deceased"), 409),
    (_declined("tool_error:FileNotFoundError"), 500),
    (CacheMissError("no cached agent response"), 404), (ValueError("question must be a non-empty string"), 422),
])
def test_why_maps_declines_and_errors_to_status(env, reply, status):
    c = env["client"]
    env["agent"].reply = reply
    sid = _screen(c, patient_id=LIVE_A).json()["screen_id"]
    r = c.get(f"/screen/{sid}/why", params={"question": "Is this patient eligible?"})
    assert r.status_code == status
    if isinstance(reply, CacheMissError):
        assert r.json()["detail"]["code"] == "not_recorded"
    elif not isinstance(reply, Exception):
        assert r.json()["answer"] == "fixed message" and r.json()["decline_reason"] == reply.decline_reason


def test_why_unknown_screen_and_empty_question(env):
    c = env["client"]
    assert c.get("/screen/nope/why", params={"question": "Why?"}).json()["detail"]["code"] == "screen_not_found"
    sid = _screen(c, patient_id=LIVE_A).json()["screen_id"]
    assert c.get(f"/screen/{sid}/why", params={"question": ""}).status_code == 422
    assert c.get(f"/screen/{sid}/why").status_code == 422


def test_why_uses_the_live_mode_when_set(env):
    env["settings"]["agent_mode"] = "record"
    sid = _screen(env["client"], patient_id=LIVE_A).json()["screen_id"]
    env["client"].get(f"/screen/{sid}/why", params={"question": "Any question"})
    assert env["agent"].calls[-1][3] == "record"


# ---------------------------------------------------------------- trials and the trial view

def test_trial_and_criteria(env):
    c = env["client"]
    t = c.get("/trials/NCT00000001").json()
    assert t["coverage"]["lines_in"] == 6 and t["coverage"]["manual_review_lines"] == 6 - 3 - 2
    assert [r["line_no"] for r in t["rules"]] == [3, 4, 5]
    assert c.get("/trials/NCT99999999").status_code == 404
    assert c.get("/trials/NCT1").status_code == 422
    crit = c.get("/trials/NCT00000001/criteria").json()
    assert [ln["line_no"] for ln in crit["lines"]] == [1, 2, 3, 4, 5, 6]
    assert crit["lines"][5]["category"] == "decline:subjective"
    assert [(x["nct_id"], x["brief_title"]) for x in c.get("/trials").json()["trials"]] == [
        ("NCT00000001", "Trial 1"), ("NCT00000002", "Trial 2")]


def test_trial_view_lists_every_living_patient_best_first(env):
    c, data = env["client"], env["data"]
    r = c.get("/trials/NCT00000001/patients").json()
    assert r["living_patients"] == 2
    assert r["rollup_counts"] == {"possible_match": 0, "possible_needs_info": 1, "excluded": 1, "no_rules": 0}
    assert [(p["short_id"], p["rollup"]) for p in r["patients"]] == [("aaaaaaaa", "possible_needs_info"),
                                                                    ("bbbbbbbb", "excluded")]
    for p in r["patients"]:   # each row is the pipeline's own match for that patient and trial
        conds = [x for x in CONDITIONS if x["PATIENT"] == p["patient_id"]]
        _, s = m.match([data.patients[p["patient_id"]]], conds, RULES, data.mapping, COVERAGE, REF)
        assert p["rollup"] == next(x["rollup"] for x in s if x["nct_id"] == "NCT00000001")
    only = c.get("/trials/NCT00000002/patients", params={"rollup": "possible_match"}).json()
    assert [p["short_id"] for p in only["patients"]] == ["aaaaaaaa"] and only["rollup_counts"]["excluded"] == 1
    assert c.get("/trials/NCT00000099/patients").status_code == 409
    assert c.get("/trials/NCT00000001/patients", params={"rollup": "eligible"}).status_code == 422


# ---------------------------------------------------------------- evidence and decisions

def test_evidence_reads_reports_and_lists_missing_ones(env):
    rep = env["reports"]
    (rep / "manifest.json").write_text(json.dumps({"studies_total": 613955, "snapshot_id": "TESTSNAP"}))
    (rep / "reconcile.json").write_text(json.dumps({"checks": [{"pass": True}, {"pass": True}]}))
    (rep / "agreement.csv").write_text("nct_id,field,outcome\nA,age_min,agree\nA,age_max,disagree\n"
                                       "A,sex,both_unrestricted\n")
    r = env["client"].get("/evidence").json()
    got = {e["what_was_checked"]: e["result"] for e in r["evidence"]}
    assert got["Studies downloaded"] == "613,955"
    assert got["Download reconciled against two source counts"] == "2 of 2 checks pass"
    assert got["LLM age and sex rules agree with registry fields"] == "1 of 2 comparable rows"
    assert "reports/audit_flatten.json" in r["not_available"]


def test_decisions_record_who_and_when(env):
    c = env["client"]
    r = c.post("/decisions", json={"patient_id": LIVE_A, "nct_id": "NCT00000001", "decision": "confirm",
                                   "reviewer": "Preksha", "note": "HbA1c checked by phone"})
    assert r.status_code == 201
    row = r.json()
    assert row["decision"] == "confirm" and row["reviewer"] == "Preksha" and row["ts_utc"].endswith("Z")
    sid = _screen(c, patient={"age_years": 50, "sex": "male"}).json()["screen_id"]
    c.post("/decisions", json={"screen_id": sid, "nct_id": "NCT00000002", "decision": "reject", "reviewer": "P"})
    lines = env["settings"]["decisions_path"].read_text().splitlines()
    assert len(lines) == 2 and json.loads(lines[1])["typed_in_patient"]["age_years"] == 50
    assert [d["decision"] for d in c.get("/decisions", params={"nct_id": "NCT00000001"}).json()["decisions"]] == ["confirm"]
    assert len(c.get("/decisions", params={"patient_id": LIVE_A}).json()["decisions"]) == 1
    for bad in ({"patient_id": LIVE_A, "nct_id": "NCT00000001", "decision": "eligible", "reviewer": "P"},
                {"patient_id": LIVE_A, "nct_id": "NCT00000001", "decision": "confirm", "reviewer": ""},
                {"patient_id": LIVE_A, "screen_id": sid, "nct_id": "NCT00000001", "decision": "confirm",
                 "reviewer": "P"}):
        assert c.post("/decisions", json=bad).status_code == 422
    assert c.post("/decisions", json={"patient_id": "nobody", "nct_id": "NCT00000001", "decision": "confirm",
                                      "reviewer": "P"}).status_code == 404


# ---------------------------------------------------------------- live vs reports (real data, skipped in CI)

def test_api_screen_matches_committed_reports_for_real_patients():
    """When the real data is pulled: POST /screen must reproduce reports/match_summary.csv exactly."""
    needed = ("data/rules/20261201T0531Z/rules.parquet", "data/patients/csv/patients.csv",
              "data/flat/20261201T0531Z/trials.parquet", "reports/match_summary.csv")
    if not all((ROOT / n).exists() for n in needed):
        pytest.skip("real rules, patients, flat tables or match_summary.csv not present")
    api.app.dependency_overrides.clear()
    client = TestClient(api.app)
    with open(ROOT / "reports/match_summary.csv", newline="", encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    patient_ids = sorted({r["patient_id"] for r in expected})[:5]
    for pid in patient_ids:
        got = {t["nct_id"]: t["rollup"] for t in client.post("/screen", json={"patient_id": pid}).json()["trials"]}
        assert got == {r["nct_id"]: r["rollup"] for r in expected if r["patient_id"] == pid}
