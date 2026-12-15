"""Tests for POST and GET /trials/{nct_id}/extract (Part 8, issue #53). The real routing, contract and record/replay
client (extract.py, contract.py, llm_client.py) with a fake Anthropic API, so no key and no network. The data object
is made up; its match() reads data.rules, so a held rule that leaked into matching would change a screen."""

import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import api  # noqa: E402
from eligo.llm_client import TOOL_NAME, LLMClient  # noqa: E402

REF = date(2026, 12, 1)
PATIENT = "aaaaaaaa-0000"
DONE, NEW, EMPTY = "NCT00000001", "NCT00000099", "NCT00000098"   # extracted; in snapshot only; no criteria lines
RULES = [{"nct_id": DONE, "line_no": 2, "rule_index": 0, "section": "inclusion", "field": "age", "op": "gte",
          "value_number": 18.0, "value_text": None, "unit": "years", "item": None, "window": None,
          "source_span": "aged 18", "line_category": "rule"}]


def _line(n, text, kind="item", section="inclusion"):
    return {"nct_id": NEW, "line_no": n, "section": section, "section_qualifier": None, "kind": kind, "depth": 0,
            "parent_line_no": None, "raw_text": text, "clean_text": text}


NEW_LINES = [_line(1, "Inclusion Criteria:", "heading"), _line(2, "Aged 18 years or older"),
             _line(3, "Able to attend monthly study visits in person"),
             _line(4, "Exclusion Criteria:", "heading", "exclusion"), _line(5, "History of stroke", section="exclusion")]
LLM_LINES = 3   # lines 2, 3 and 5 reach the model; the headings are routed in code


class FakeData:
    snapshot_id, ref = "TESTSNAP", REF

    def __init__(self):
        self.rules = list(RULES)
        self.patients = {PATIENT: {"Id": PATIENT, "BIRTHDATE": "1966-06-01", "DEATHDATE": "", "GENDER": "F"}}
        self.conditions = []
        self.load_calls = []

    def trial_exists(self, nct_id):
        return nct_id in (DONE, NEW, EMPTY)

    def is_extracted(self, nct_id):
        return nct_id == DONE

    def _load_lines(self, nct_ids):
        self.load_calls.append(list(nct_ids))
        return {NEW: NEW_LINES} if NEW in nct_ids else {}

    def patient(self, pid):
        return self.patients.get(pid)

    def match(self, patient, conditions, nct_id=None, include_reasons=None):
        trials = sorted({r["nct_id"] for r in self.rules if nct_id in (None, r["nct_id"])})
        out = [{"nct_id": n, "rollup": "possible_match", "n_pass": 1, "n_fail": 0, "n_unknown": 0,
                "rules_evaluated": sum(r["nct_id"] == n for r in self.rules),
                "rule_results": [{"line_no": r["line_no"], "rule_index": r["rule_index"], "outcome": "pass"}
                                 for r in self.rules if r["nct_id"] == n]} for n in trials]
        return {"reference_date": REF.isoformat(), "n_trials": len(out), "rollup_counts": {}, "trials": out}


class FakeAnthropic:
    """messages.create returns a forced tool call, like the real API. fail_on: raise on that call number."""

    def __init__(self, fail_on=None):
        self.calls, self.fail_on = 0, fail_on
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        if self.fail_on == self.calls:
            raise ConnectionError("API unreachable")
        text = kw["messages"][0]["content"]
        if "Aged 18" in text:
            out = {"rules": [{"field": "age", "op": "gte", "value": 18, "unit": "years",
                              "source_span": "Aged 18 years or older", "confidence": 0.95}], "decline": None}
        elif "stroke" in text:
            out = {"rules": [{"field": "condition_present", "op": "present", "value": "stroke",
                              "source_span": "History of stroke", "confidence": 0.9}], "decline": None}
        else:
            out = {"rules": [], "decline": {"reason": "administrative",
                                            "source_span": "Able to attend monthly study visits in person"}}
        block = SimpleNamespace(type="tool_use", name=TOOL_NAME, input=out)
        return SimpleNamespace(content=[block], stop_reason="tool_use",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=20))


@pytest.fixture
def env(tmp_path, monkeypatch):
    data, fake_api = FakeData(), FakeAnthropic()
    settings = {**api.API_DEFAULTS, "agent_mode": "record", "extract_calls_per_day": 10,
                "extract_dir": tmp_path / "extract", "confidence_threshold": 0.7,
                "llm": {"provider": "anthropic", "model": "claude-haiku-5-5", "prompt_version": "v1", "effort": "low",
                        "max_tokens": 4096, "max_retries": 0, "request_delay_s": 0, "cache_dir": "unused",
                        "mode": "replay"}}

    def make_client(s, mode):   # the real LLMClient, with the fake API and a cache under tmp_path
        llm = dict(s["llm"], cache_dir=str(Path(s["extract_dir"]) / "cache"))
        return LLMClient(llm, mode=mode, api=env_state["api"], repo_root=ROOT)

    env_state = {"api": fake_api}
    monkeypatch.setattr(api, "_today", lambda: "2026-12-16")
    api.app.dependency_overrides.update({api.get_data: lambda: data, api.get_settings: lambda: settings,
                                         api.get_extract_client: lambda: make_client,
                                         api.get_screens: lambda: {}})
    yield {"client": TestClient(api.app), "data": data, "settings": settings, "state": env_state,
           "calls_file": tmp_path / "extract" / "calls_per_day.json", "held_dir": tmp_path / "extract" / "held"}
    api.app.dependency_overrides.clear()


def _screen_without_id(c, **body):
    r = c.post("/screen", json=body)
    out = r.json()
    if isinstance(out, dict):
        out.pop("screen_id", None)
    return r.status_code, out


def test_held_rules_change_no_match(env):
    """#53: rules from a new trial are held for review and change no screening result."""
    c, data = env["client"], env["data"]
    before = _screen_without_id(c, patient_id=PATIENT)
    assert before[0] == 200 and [t["nct_id"] for t in before[1]["trials"]] == [DONE]
    r = c.post(f"/trials/{NEW}/extract")
    assert r.status_code == 200
    held = r.json()
    assert held["status"] == "held_for_review" and held["balanced"] is True
    assert held["lines_in"] == held["lines_accounted"] == 5
    assert held["categories"] == {"decline:administrative": 1, "not_a_criterion": 2, "rule": 2}
    assert [(x["field"], x["value_text"]) for x in held["rules"]] == [("age", None), ("condition_present", "stroke")]
    assert held["rules"][0]["value_years"] == 18 and held["rules"][0]["line_category"] == "rule"
    assert held["llm_calls"] == LLM_LINES and env["state"]["api"].calls == LLM_LINES

    assert _screen_without_id(c, patient_id=PATIENT) == before        # every screen unchanged
    assert data.rules == RULES                                        # nothing added to matching
    assert c.post("/screen", json={"patient_id": PATIENT, "nct_id": NEW}).json()["detail"]["code"] == "not_extracted"
    assert c.get(f"/trials/{NEW}/extract").json() == held             # the held copy on disk
    assert json.loads((env["held_dir"] / f"{NEW}.json").read_text())["status"] == "held_for_review"


def test_daily_cap_blocks_before_any_call(env):
    c, s = env["client"], env["settings"]
    env["calls_file"].parent.mkdir(parents=True)
    env["calls_file"].write_text(json.dumps({"2026-12-15": 99, "2026-12-16": 8}))   # yesterday does not count
    r = c.post(f"/trials/{NEW}/extract")
    assert r.status_code == 429
    d = r.json()["detail"]
    assert (d["code"], d["calls_needed"], d["calls_used_today"], d["calls_per_day"]) == ("daily_cap", 3, 8, 10)
    assert env["state"]["api"].calls == 0 and not (env["held_dir"] / f"{NEW}.json").exists()

    s["extract_calls_per_day"] = 11   # exactly enough
    assert c.post(f"/trials/{NEW}/extract").status_code == 200
    assert json.loads(env["calls_file"].read_text()) == {"2026-12-15": 99, "2026-12-16": 11}

    again = c.post(f"/trials/{NEW}/extract")   # every line is cached now: no call, so the full cap does not block it
    assert again.status_code == 200 and again.json()["llm_calls"] == 0 and env["state"]["api"].calls == 3


def test_cap_of_zero_means_no_live_extraction(env):
    env["settings"]["extract_calls_per_day"] = 0
    assert env["client"].post(f"/trials/{NEW}/extract").json()["detail"]["code"] == "daily_cap"
    assert env["state"]["api"].calls == 0


def test_replay_mode_makes_no_call(env):
    env["settings"]["agent_mode"] = "replay"
    r = env["client"].post(f"/trials/{NEW}/extract").json()
    assert r["categories"] == {"not_a_criterion": 2, "not_recorded": 3} and r["rules"] == []
    assert r["llm_calls"] == 0 and env["state"]["api"].calls == 0 and not env["calls_file"].exists()


def test_api_failure_keeps_saved_responses_and_counts_calls(env):
    c = env["client"]
    env["state"]["api"] = FakeAnthropic(fail_on=2)
    r = c.post(f"/trials/{NEW}/extract")
    assert r.status_code == 502 and r.json()["detail"]["code"] == "llm_error"
    assert json.loads(env["calls_file"].read_text()) == {"2026-12-16": 1}   # the one call that succeeded
    env["state"]["api"] = FakeAnthropic()
    r = c.post(f"/trials/{NEW}/extract")
    assert r.status_code == 200 and r.json()["llm_calls"] == 2              # the saved response was not repeated


@pytest.mark.parametrize("nct_id,status,code", [
    ("NCT99999999", 404, "trial_not_found"), (DONE, 409, "already_extracted"), (EMPTY, 409, "no_criteria"),
    ("NCT1", 422, None)])
def test_extract_refusals(env, nct_id, status, code):
    r = env["client"].post(f"/trials/{nct_id}/extract")
    assert r.status_code == status
    if code:
        assert r.json()["detail"]["code"] == code
    assert env["state"]["api"].calls == 0


def test_get_held_before_any_extraction(env):
    r = env["client"].get(f"/trials/{NEW}/extract")
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_held"
