"""Tests for the rule contract (src/eligo/contract.py): one test per refusal code plus a valid case.

Every line is a real criteria line from the committed fixture, split with flatten.split_criteria,
so these tests need no Parquet output, no network and no LLM.
"""

import json
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.contract import Accepted, Refused, validate_output  # noqa: E402
from eligo.flatten import extract_study  # noqa: E402

FIXTURE_PAGE = ROOT / "tests" / "fixtures" / "raw" / "FIXTURE" / "page_0001.json"


@lru_cache(maxsize=1)
def _all_lines():
    studies = json.loads(FIXTURE_PAGE.read_text())["studies"]
    lines = {}
    for i, study in enumerate(studies):
        for row in extract_study(study, "FIXTURE", FIXTURE_PAGE.name, i)[3]:
            lines[(row["nct_id"], row["line_no"])] = row["clean_text"]
    return lines


def _clean(nct_id, line_no):
    return _all_lines()[(nct_id, line_no)]


def _age(op, value, span, unit="years"):
    return {"field": "age", "op": op, "value": value, "unit": unit, "source_span": span, "confidence": 0.9}


def _run(output, clean_text):
    raw = output if isinstance(output, str) else json.dumps(output)
    return validate_output(raw, clean_text)


def test_valid_age_range_becomes_two_rules():
    text = _clean("NCT07060235", 13)
    assert text == "participants is between the ages of 20-55,"
    span = "between the ages of 20-55"
    res = _run({"rules": [_age("gte", 20, span), _age("lte", 55, span)], "decline": None}, text)
    assert isinstance(res, Accepted)
    assert [(r.op, r.value_years) for r in res.rules] == [("gte", 20.0), ("lte", 55.0)]
    assert res.decline is None


def test_unknown_field():
    text = _clean("NCT03183115", 13)
    assert text == "Poor performance status (ECOG>2)."
    rule = {"field": "ecog", "op": "gt", "value": 2, "unit": None, "source_span": "ECOG>2",
            "confidence": 0.9}
    res = _run({"rules": [rule], "decline": None}, text)
    assert isinstance(res, Refused) and res.code == "unknown_field"


def test_bad_unit():
    text = _clean("NCT06610045", 3)
    assert text == "18 years of age or older;"
    res = _run({"rules": [_age("gte", 18, "18 years of age or older", unit="kg")], "decline": None}, text)
    assert isinstance(res, Refused) and res.code == "bad_unit"


def test_span_not_found():
    # The span is real, but it is from line 3 of the same trial, not from line 7.
    text = _clean("NCT05367635", 7)
    assert text == "Age 18 to 80 years old (including boundary values);"
    span = "aged 18 to 80 years"
    assert span in _clean("NCT05367635", 3)
    res = _run({"rules": [_age("gte", 18, span), _age("lte", 80, span)], "decline": None}, text)
    assert isinstance(res, Refused) and res.code == "span_not_found"


def test_both_rule_and_decline():
    text = _clean("NCT07584135", 4)
    assert text.startswith("Age ≥18 years (including), male and female.")
    output = {
        "rules": [_age("gte", 18, "Age ≥18 years")],
        "decline": {"reason": "out_of_catalog",
                    "source_span": "Eastern Cooperative Oncology Group (ECOG) performance status of 0 or 1"},
    }
    res = _run(output, text)
    assert isinstance(res, Refused) and res.code == "both_rule_and_decline"


def test_malformed_truncated_json():
    text = _clean("NCT05367635", 7)
    span = "Age 18 to 80 years old"
    raw = json.dumps({"rules": [_age("gte", 18, span), _age("lte", 80, span)], "decline": None})
    res = _run(raw[:-10], text)
    assert isinstance(res, Refused) and res.code == "malformed"


def test_malformed_no_rules_and_no_decline():
    res = _run({"rules": [], "decline": None}, _clean("NCT05367635", 7))
    assert isinstance(res, Refused) and res.code == "malformed"


def test_medication_within_is_literal_present():
    # A real exclusion line that states receipt: encoded literally as present, not inverted.
    text = _clean("NCT05367635", 22)
    assert text.startswith("Received systemic use of corticosteroids")
    rule = {"field": "medication_within", "op": "present", "value": "systemic corticosteroids",
            "unit": "days", "window": 14, "confidence": 0.8,
            "source_span": "Received systemic use of corticosteroids or other immunosuppressants for "
                           "immunosuppressive effects within 14 days"}
    res = _run({"rules": [rule], "decline": None}, text)
    assert isinstance(res, Accepted) and res.rules[0].window == 14.0


def test_old_absent_within_name_is_unknown_field():
    text = _clean("NCT05367635", 22)
    rule = {"field": "medication_absent_within", "op": "absent", "value": "corticosteroids",
            "unit": "days", "window": 14, "confidence": 0.8, "source_span": "within 14 days"}
    res = _run({"rules": [rule], "decline": None}, text)
    assert isinstance(res, Refused) and res.code == "unknown_field"
