"""Tests for the extraction stage (src/eligo/extract.py): every routing rule, the balance
check and the low_confidence flag.

Lines are real fixture lines, split from the committed raw fixture with flatten.extract_study
(no dependence on tests/fixtures/out). A fake client stands in for LLMClient: no network,
no cache, no API key.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.extract import balance, qualifier_group, route_line, run_extraction  # noqa: E402
from eligo.flatten import extract_study, split_criteria  # noqa: E402
from eligo.llm_client import CacheMissError, Result, cache_key  # noqa: E402

FIXTURE_PAGE = ROOT / "tests" / "fixtures" / "raw" / "FIXTURE" / "page_0001.json"
THRESHOLD = 0.7


def _fixture_lines():
    studies = json.loads(FIXTURE_PAGE.read_text())["studies"]
    rows = []
    for i, study in enumerate(studies):
        rows += extract_study(study, "FIXTURE", FIXTURE_PAGE.name, i)[3]
    return rows


LINES = _fixture_lines()
BY_KEY = {(r["nct_id"], r["line_no"]): r for r in LINES}


def _line(nct_id, line_no):
    return BY_KEY[(nct_id, line_no)]


class FakeClient:
    """Answers every extract() with `answer` (a dict, or a function of the text), or misses."""

    prompt_version, model_id, mode = "v1", "claude-haiku-5-5", "replay"

    def __init__(self, answer=None, miss=False):
        self.answer, self.miss, self.calls = answer, miss, []

    def key_for(self, text, parent_text=None):
        return cache_key(self.prompt_version, self.model_id, "low", text, parent_text)

    def extract(self, text, parent_text=None):
        self.calls.append((text, parent_text))
        if self.miss:
            raise CacheMissError(f"no cached response for {text!r}")
        answer = self.answer(text) if callable(self.answer) else self.answer
        entry = {"usage": {"input_tokens": 1000, "output_tokens": 50}}
        return Result(self.key_for(text, parent_text), json.dumps(answer), entry, True)


def _route(row, client, parent=None):
    return route_line(row, parent, client, THRESHOLD)


def _age_gte(value, span, confidence):
    return {"rules": [{"field": "age", "op": "gte", "value": value, "unit": "years",
                       "source_span": span, "confidence": confidence}], "decline": None}


def _decline(span):
    return {"rules": [], "decline": {"reason": "administrative", "source_span": span}}


def test_not_a_criterion_for_heading_and_blank():
    client = FakeClient(miss=True)
    assert _line("NCT00052104", 1)["kind"] == "heading" and _line("NCT00052104", 2)["kind"] == "blank"
    assert _route(_line("NCT00052104", 1), client).category == "not_a_criterion"
    assert _route(_line("NCT00052104", 2), client).category == "not_a_criterion"
    assert client.calls == []


def test_none_declared_statement():
    client = FakeClient(miss=True)
    row = _line("NCT06610045", 13)
    assert row["raw_text"] == "No exclusion criteria" and row["kind"] == "heading"
    assert _route(row, client).category == "none_declared" and client.calls == []


def test_caregiver_lines_are_non_patient_population():
    client = FakeClient(miss=True)
    rows = [_line("NCT00052104", n) for n in (10, 11, 12, 13, 14, 22, 23)]
    assert {r["section_qualifier"] for r in rows} == {"caregiver"}
    assert {_route(r, client).category for r in rows} == {"non_patient_population"}
    assert client.calls == []


def test_cohort_lines_are_cohort_specific():
    client = FakeClient(miss=True)
    row = _line("NCT05367635", 7)
    assert row["section_qualifier"] == "phase ib (combination)"
    assert _route(row, client).category == "cohort_specific" and client.calls == []


def test_no_section_heading_never_guesses():
    # Constructed text: every fixture line has a heading (measured), so no real line has section none.
    rows = split_criteria("NCT_CONSTRUCTED", "Adults aged 18 years or older\nNo prior chemotherapy")
    client = FakeClient(miss=True)
    assert {_route(r, client).category for r in rows} == {"no_section_heading"} and client.calls == []


def test_patient_line_becomes_rule():
    row = _line("NCT00052104", 5)
    assert row["clean_text"] == "50 years old or older" and row["section_qualifier"] == "patient"
    routed = _route(row, FakeClient(_age_gte(50, "50 years old or older", 0.9)))
    assert routed.category == "rule" and routed.rules[0].value_years == 50.0 and routed.cache_key


def test_low_confidence_flag():
    row = _line("NCT00052104", 5)
    routed = _route(row, FakeClient(_age_gte(50, "50 years old or older", 0.5)))
    assert routed.category == "low_confidence" and len(routed.rules) == 1


def test_decline_refused_and_not_recorded():
    row = _line("NCT06610045", 8)   # "Ability to read and understand English or French;" (qualifier null)
    span = "Ability to read and understand English or French"
    declined = _route(row, FakeClient(_decline(span)))
    assert declined.category == "decline:administrative" and declined.detail == span

    refused = _route(row, FakeClient(_decline("Ability to speak English")))
    assert refused.category == "schema_refused:span_not_found" and "not in clean_text" in refused.detail

    missing = _route(row, FakeClient(miss=True))
    assert missing.category == "not_recorded" and missing.cache_key == FakeClient().key_for(row["clean_text"])


def test_nested_line_sends_parent_text():
    # Constructed: all 12 nested fixture lines sit under NCT05893030's disjunctive parent
    # (measured) and are triaged as inclusion_disjunction, so none of them reaches the LLM.
    rows = split_criteria("NCT_CONSTRUCTED",
                          "Inclusion Criteria:\n* Adequate organ function:\n  * creatinine below 1.5 mg/dL")
    assert rows[-1]["depth"] == 1
    client = FakeClient(miss=True)
    run_extraction(rows, client, THRESHOLD)
    assert ("creatinine below 1.5 mg/dL", "Adequate organ function:") in client.calls


@pytest.mark.parametrize("qualifier,group", [
    (None, "patient"), ("key", "patient"), ("main", "patient"), ("general", "patient"),
    ("patient", "patient"), ("non-inclusion", "patient"), ("for patients", "patient"),
    ("for all participants", "patient"), ("major", "patient"), ("other", "patient"), ("clinical", "patient"),
    ("donor", "non_patient"), ("for healthy controls", "non_patient"), ("for healthy volunteers", "non_patient"),
    ("caregiver", "non_patient"), ("angiographic", "cohort"), ("phase ib (combination)", "cohort"),
])
def test_qualifier_groups(qualifier, group):
    assert qualifier_group(qualifier) == group


def test_balance_over_the_whole_fixture():
    client = FakeClient(lambda text: _decline(text) if text else None)
    coverage, rules, stats = run_extraction(LINES, client, THRESHOLD)
    assert stats["lines_in"] == stats["lines_accounted"] == len(LINES) == 150
    assert stats["balanced"] and balance(LINES, coverage)
    assert stats["tokens"]["input_tokens"] == 1000 * stats["unique_cache_keys_used"]
    assert not balance(LINES, coverage[1:])                    # a line dropped
    assert not balance(LINES, coverage + coverage[:1])         # a line counted twice


def test_inclusion_items_under_a_disjunctive_parent_are_triaged():
    parent = _line("NCT05893030", 6)
    items = [_line("NCT05893030", n) for n in range(8, 20)]
    assert "at least one of" in parent["clean_text"]
    assert all(r["depth"] == 1 and r["parent_line_no"] == 6 and r["section"] == "inclusion" for r in items)
    client = FakeClient(miss=True)
    coverage, _, _ = run_extraction([parent] + items, client, THRESHOLD)
    by_line = {c["line_no"]: c for c in coverage}
    assert {by_line[n]["category"] for n in range(8, 20)} == {"inclusion_disjunction"}
    assert by_line[8]["detail"] == "at least one of"
    assert client.calls == [(parent["clean_text"], None)]    # only the parent line reaches the LLM


def test_exclusion_items_still_reach_the_llm():
    # NCT05893030 lines 25 to 36 are depth 0 under the non-inclusion heading: unchanged by the new rule.
    items = [_line("NCT05893030", n) for n in range(25, 37)]
    assert all(r["section"] == "exclusion" and r["depth"] == 0 for r in items)
    client = FakeClient(miss=True)
    coverage, _, _ = run_extraction(items, client, THRESHOLD)
    assert {c["category"] for c in coverage} == {"not_recorded"} and len(client.calls) == 12
    # Constructed: a nested exclusion item under a disjunctive parent excludes on its own.
    rows = split_criteria("NCT_CONSTRUCTED", "Exclusion Criteria:\n* Any of the following:\n  * septic shock")
    client = FakeClient(miss=True)
    coverage, _, _ = run_extraction(rows, client, THRESHOLD)
    assert coverage[-1]["category"] == "not_recorded" and client.calls[-1] == ("septic shock",
                                                                                 "Any of the following:")


@pytest.mark.parametrize("parent,hit", [
    ("patients over 75 years of age with at least one of the following postoperative risk factors:", True),
    ("Any of the following:", True), ("One or more of:", True), ("Either:", True),
    ("at least 1 of the following", True), ("Any one of these conditions", True),
    ("Adequate organ function, defined as:", False), ("All of the following:", False),
])
def test_disjunction_markers(parent, hit):
    from eligo.extract import DISJUNCTION_RE
    assert bool(DISJUNCTION_RE.search(parent)) is hit
