"""Tests for the crosscheck (src/eligo/crosscheck.py).

Real cases use real fixture rules: the raw fixture lines are routed with extract.run_extraction
and the real LLMClient in replay, so the rules come from the committed outputs/cache (no network,
no key), and the registry fields come from flatten.extract_study. Constructed cases are labelled.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.config import load_params  # noqa: E402
from eligo.contract import AGE_UNIT_KEY  # noqa: E402
from eligo.crosscheck import OUTCOMES, age_bounds, crosscheck, summarize  # noqa: E402
from eligo.extract import run_extraction  # noqa: E402
from eligo.flatten import AGE_UNITS, extract_study  # noqa: E402
from eligo.llm_client import LLMClient  # noqa: E402

FIXTURE_PAGE = ROOT / "tests" / "fixtures" / "raw" / "FIXTURE" / "page_0001.json"


@pytest.fixture(scope="module")
def real():
    trials, lines = [], []
    for i, study in enumerate(json.loads(FIXTURE_PAGE.read_text())["studies"]):
        out = extract_study(study, "FIXTURE", FIXTURE_PAGE.name, i)
        trials.append(out[0])
        lines += out[3]
    params = load_params(fixture=True)
    _, rules, _ = run_extraction(lines, LLMClient(params["llm"]), params["review"]["confidence_threshold"])
    rows, _ = crosscheck(trials, rules)
    return {(r["nct_id"], r["field"]): r for r in rows}


def test_real_range_agrees(real):
    assert real[("NCT07060235", "age_min")]["outcome"] == "agree"
    assert real[("NCT07060235", "age_max")]["outcome"] == "agree"
    assert real[("NCT07060235", "age_min")]["source_spans"] == "between the ages of 20-55"


def test_real_over_75_is_boundary(real):
    row = real[("NCT05893030", "age_min")]
    assert row["outcome"] == "boundary" and row["llm_bound"] == "> 75 years" and row["registry_value"] == "75 years"
    assert real[("NCT05893030", "age_max")]["outcome"] == "both_unrestricted"


def test_real_patient_age_disagrees_with_registry(real):
    # Registry 18 covers the caregivers too; the patient criterion (line 5) says 50 or older.
    row = real[("NCT00052104", "age_min")]
    assert row["outcome"] == "disagree" and row["line_nos"] == "5"
    assert real[("NCT00052104", "age_max")]["outcome"] == "structured_only"


def test_real_declined_age_line_is_structured_only(real):
    assert real[("NCT05367635", "age_min")]["outcome"] == "structured_only"
    assert real[("NCT05367635", "age_max")]["outcome"] == "structured_only"


def test_real_sex_is_both_unrestricted(real):
    assert {r["outcome"] for (n, f), r in real.items() if f == "sex"} == {"both_unrestricted"}
    assert len(real) == 21 and {r["outcome"] for r in real.values()} <= set(OUTCOMES)


# ---------- constructed cases ----------

def _rule(section, op, value, unit="years", line_no=1, category="rule", field="age", value_text=None):
    years = round(value * AGE_UNITS[AGE_UNIT_KEY[unit]], 4) if field == "age" else None
    return {"nct_id": "NCT_C", "line_no": line_no, "rule_index": 0, "section": section, "field": field,
            "op": op, "value_years": years, "unit": unit if field == "age" else None,
            "value_text": value_text, "source_span": f"span {line_no}", "line_category": category}


def _trial(min_y=18.0, max_y=None, sex="ALL"):
    return {"nct_id": "NCT_C", "sex": sex, "min_age_raw": None if min_y is None else f"{min_y:g} Years",
            "max_age_raw": None if max_y is None else f"{max_y:g} Years", "min_age_years": min_y,
            "max_age_years": max_y, "max_age_unbounded": max_y is None}


def _outcomes(trial, rules):
    rows, _ = crosscheck([trial], rules)
    return {r["field"]: r["outcome"] for r in rows}


def test_constructed_exclusion_flips_to_bounds():
    out = _outcomes(_trial(18.0, 80.0), [_rule("exclusion", "lt", 18), _rule("exclusion", "gt", 80, line_no=2)])
    assert out["age_min"] == "agree" and out["age_max"] == "agree"


def test_constructed_exclusion_lte_17_is_boundary():
    assert _outcomes(_trial(18.0), [_rule("exclusion", "lte", 17)])["age_min"] == "boundary"


def test_constructed_unbounded_with_llm_upper_bound_disagrees():
    assert _outcomes(_trial(18.0, None), [_rule("inclusion", "lte", 65)])["age_max"] == "disagree"


def test_constructed_months():
    assert _outcomes(_trial(0.5), [_rule("inclusion", "gte", 6, unit="months")])["age_min"] == "agree"


def test_constructed_tightest_bound_and_every_line_listed():
    trial = _trial(21.0)
    rows, _ = crosscheck([trial], [_rule("inclusion", "gte", 18, line_no=3), _rule("inclusion", "gte", 21, line_no=7)])
    row = rows[0]
    assert row["outcome"] == "agree" and row["llm_bound"] == ">= 21 years" and row["line_nos"] == "3 | 7"
    bounds, _ = age_bounds([_rule("inclusion", "lte", 65), _rule("exclusion", "gte", 65, line_no=2)])
    assert bounds["upper"].inclusive is False   # at equal value the strict bound is tighter


def test_constructed_min_null():
    assert _outcomes(_trial(None), [_rule("inclusion", "gte", 18)])["age_min"] == "llm_only"
    assert _outcomes(_trial(None), [])["age_min"] == "both_unrestricted"


@pytest.mark.parametrize("registry,rules,outcome", [
    ("ALL", [("inclusion", "female")], "disagree"),
    ("FEMALE", [("inclusion", "female")], "agree"),
    ("FEMALE", [("exclusion", "male")], "agree"),
    ("FEMALE", [("inclusion", "male")], "disagree"),
    (None, [("inclusion", "female")], "llm_only"),
    ("FEMALE", [], "structured_only"),
    ("ALL", [], "both_unrestricted"),
    ("FEMALE", [("inclusion", "female"), ("inclusion", "male")], "disagree"),
])
def test_constructed_sex(registry, rules, outcome):
    rs = [_rule(s, "eq", None, field="sex", value_text=v, line_no=i) for i, (s, v) in enumerate(rules)]
    assert _outcomes(_trial(sex=registry), rs)["sex"] == outcome


def test_constructed_low_confidence_is_included_and_shown():
    rows, _ = crosscheck([_trial(18.0)], [_rule("inclusion", "gte", 18, category="low_confidence")])
    assert rows[0]["outcome"] == "agree" and rows[0]["line_categories"] == "low_confidence"


def test_constructed_exclusion_eq_is_unused_not_compared():
    rows, unused = crosscheck([_trial(18.0)], [_rule("exclusion", "eq", 30)])
    assert rows[0]["outcome"] == "structured_only" and len(unused) == 1


def test_rate_excludes_structured_only_and_both_unrestricted(real):
    counts, rates = summarize(list(real.values()))
    assert rates["age_min"] == {"agree": 2, "llm_rule_rows": 4, "rate": 0.5}
    assert rates["sex"]["rate"] is None and counts["sex"]["both_unrestricted"] == 7
