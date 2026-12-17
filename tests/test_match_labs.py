"""Tests for lab_range matching in src/eligo/match.py (#116).

Every patient, observation and rule here is constructed (labelled per test); the one real input is
mappings/labs_v1.csv, read by the last two tests. LOINC codes and units follow Synthea's
observations.csv (4548-4 HbA1c in %, 39156-5 BMI in kg/m2).
"""

import csv
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.match import evaluate, lab_results, load_lab_mapping, load_labs, match  # noqa: E402

REF = date(2026, 12, 1)   # patients.reference_date in params.yaml
P = {"Id": "p1", "BIRTHDATE": "1970-01-01", "DEATHDATE": "", "GENDER": "F"}
MAPPING_CSV = ("rule_item,loinc,synthea_description,unit,rule_unit_spellings,note\n"
               "hba1c,4548-4,Hemoglobin A1c,%,percentage,\n"
               "bmi,39156-5,Body mass index,kg/m2,kg/m^2|kg/m²,\n")


def _obs(code, value, day, units, patient="p1", time="10:00:00", type_="numeric"):
    return {"DATE": f"{day}T{time}Z", "PATIENT": patient, "CODE": code, "VALUE": str(value),
            "UNITS": units, "TYPE": type_}


def _rule(item, op, value, unit, section="inclusion", **kw):
    r = {"nct_id": "NCT00000001", "line_no": 1, "rule_index": 0, "field": "lab_range", "section": section,
         "op": op, "item": item, "unit": unit, "value_number": value, "value_text": None,
         "line_category": "rule", "source_span": f"{item} {op} {value} {unit}"}
    r.update(kw)
    return r


@pytest.fixture(scope="module")
def mapping(tmp_path_factory):
    path = tmp_path_factory.mktemp("labs") / "labs.csv"
    path.write_text(MAPPING_CSV, encoding="utf-8")
    return load_lab_mapping(path)


def _labs(mapping, observations, max_age_days=365):
    wanted = {m["loinc"] for m in mapping.values()}
    return {"mapping": mapping, "results": lab_results(observations, wanted, REF), "max_age_days": max_age_days}


def _eval(rule, labs):
    return evaluate(rule, P, {}, {}, REF, labs)


def test_inclusion_pass_and_fail(mapping):
    """Constructed: HbA1c 7.4 % on 2026-09-14."""
    labs = _labs(mapping, [_obs("4548-4", 7.4, "2026-09-14", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs) == ("pass", "4548-4 7.4 % on 2026-09-14, rule > 7 %")
    assert _eval(_rule("HbA1c", "lte", 7.0, "%"), labs) == ("fail", "4548-4 7.4 % on 2026-09-14, rule <= 7 %")


def test_exclusion_polarity_is_literal(mapping):
    """Constructed: an exclusion rule the value satisfies fails; one it does not satisfy passes."""
    labs = _labs(mapping, [_obs("4548-4", 11.2, "2026-10-01", "%")])
    assert _eval(_rule("hba1c", "gt", 10.0, "%", section="exclusion"), labs)[0] == "fail"
    assert _eval(_rule("hba1c", "lt", 6.5, "%", section="exclusion"), labs)[0] == "pass"


def test_eq_and_boundaries(mapping):
    """Constructed: gte and lte include the bound, gt and lt do not, eq matches the same number."""
    labs = _labs(mapping, [_obs("39156-5", 30.0, "2026-11-01", "kg/m2")])
    assert _eval(_rule("BMI", "gte", 30.0, "kg/m2"), labs)[0] == "pass"
    assert _eval(_rule("BMI", "gt", 30.0, "kg/m2"), labs)[0] == "fail"
    assert _eval(_rule("BMI", "lte", 30.0, "kg/m2"), labs)[0] == "pass"
    assert _eval(_rule("BMI", "lt", 30.0, "kg/m2"), labs)[0] == "fail"
    assert _eval(_rule("BMI", "eq", 30.0, "kg/m2"), labs)[0] == "pass"


def test_unit_mismatch_is_unknown_and_never_converted(mapping):
    """Constructed: an HbA1c rule in mmol/mol against a result in %."""
    labs = _labs(mapping, [_obs("4548-4", 7.4, "2026-09-14", "%")])
    assert _eval(_rule("HbA1c", "gt", 53, "mmol/mol"), labs) == (
        "unknown", "rule unit 'mmol/mol' differs from the recorded unit '%' (4548-4); no conversion")


def test_listed_spelling_and_case_and_spaces_are_accepted(mapping):
    """Constructed: kg/m^2 and kg/m² are listed spellings of kg/m2; 'KG / M2' differs only in case and spaces."""
    labs = _labs(mapping, [_obs("39156-5", 32.1, "2026-11-01", "kg/m2")])
    for unit in ("kg/m^2", "kg/m²", "KG / M2"):
        assert _eval(_rule("BMI", "gte", 30, unit), labs) == ("pass", f"39156-5 32.1 kg/m2 on 2026-11-01, rule >= 30 {unit}")


def test_result_recorded_in_another_unit_is_unknown(mapping):
    """Constructed: the patient's latest HbA1c is recorded in mmol/mol, not the mapped %."""
    labs = _labs(mapping, [_obs("4548-4", 57, "2026-09-14", "mmol/mol")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs) == (
        "unknown", "latest 4548-4 is recorded in 'mmol/mol', not '%'; no conversion")


def test_no_result_is_unknown(mapping):
    """Constructed: the patient has a BMI but no HbA1c; another patient's HbA1c is not used."""
    labs = _labs(mapping, [_obs("39156-5", 25, "2026-11-01", "kg/m2"), _obs("4548-4", 8, "2026-11-01", "%", patient="p2")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs) == ("unknown", "no 4548-4 result on or before 2026-12-01")


def test_too_old_is_unknown_and_365_days_is_not(mapping):
    """Constructed: 366 days before the reference date is too old; exactly 365 days is used."""
    old = _labs(mapping, [_obs("4548-4", 7.4, "2025-11-30", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), old) == (
        "unknown", "latest 4548-4 is 7.4 % on 2025-11-30, older than 365 days")
    edge = _labs(mapping, [_obs("4548-4", 7.4, "2025-12-01", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), edge)[0] == "pass"


def test_unmapped_item_is_unknown(mapping):
    """Constructed: eGFR is not in the mapping, so no result is looked up."""
    labs = _labs(mapping, [_obs("4548-4", 7.4, "2026-09-14", "%")])
    assert _eval(_rule("eGFR", "gte", 60, "mL/min/1.73 m2"), labs) == ("unknown", "lab item 'egfr' not mapped")


def test_latest_wins_and_future_results_are_ignored(mapping):
    """Constructed: three HbA1c results; the one after the reference date is ignored, the latest before it is used."""
    labs = _labs(mapping, [_obs("4548-4", 9.0, "2026-03-01", "%"), _obs("4548-4", 6.1, "2026-10-20", "%"),
                           _obs("4548-4", 12.0, "2026-12-05", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs) == ("fail", "4548-4 6.1 % on 2026-10-20, rule > 7 %")


def test_same_timestamp_conflict_is_unknown(mapping):
    """Constructed: two different HbA1c values at the same latest timestamp; the same value twice is no conflict."""
    labs = _labs(mapping, [_obs("4548-4", 7.4, "2026-09-14", "%"), _obs("4548-4", 6.0, "2026-09-14", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs) == ("unknown", "latest 4548-4 has 2 different values on 2026-09-14")
    same = _labs(mapping, [_obs("4548-4", 7.4, "2026-09-14", "%"), _obs("4548-4", 7.4, "2026-09-14", "%")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), same)[0] == "pass"


def test_text_and_non_numeric_values_are_skipped(mapping):
    """Constructed: a text-typed row and an unparseable value are not results."""
    labs = _labs(mapping, [_obs("4548-4", "high", "2026-11-01", "%"), _obs("4548-4", 7.9, "2026-11-02", "%", type_="text")])
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), labs)[0] == "unknown"


def test_labs_none_keeps_the_prototype_reason():
    assert _eval(_rule("HbA1c", "gt", 7.0, "%"), None) == ("unknown", "lab_range not matched in prototype")


def test_match_passes_labs_through_and_rolls_up(mapping):
    """Constructed: one inclusion HbA1c rule; the patient with a high value matches, the one without a result needs info."""
    labs = _labs(mapping, [_obs("4548-4", 8.2, "2026-11-01", "%")])
    p2 = dict(P, Id="p2")
    results, summary = match([P, p2], [], [_rule("HbA1c", "gte", 7.5, "%")], {}, [], REF, labs)
    assert [(r["patient_id"], r["outcome"]) for r in results] == [("p1", "pass"), ("p2", "unknown")]
    assert [s["rollup"] for s in summary] == ["possible_match", "possible_needs_info"]
    _, summary = match([P], [], [_rule("HbA1c", "gte", 7.5, "%")], {}, [], REF)
    assert summary[0]["rollup"] == "possible_needs_info"


def test_real_mapping_file_loads():
    """mappings/labs_v1.csv: 23 rows, one LOINC per item, units as Synthea records them."""
    mp = load_lab_mapping(ROOT / "mappings" / "labs_v1.csv")
    with open(ROOT / "mappings" / "labs_v1.csv", newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 23 == len(mp)
    assert {m["loinc"]: m["unit"] for m in mp.values()} == {
        "4548-4": "%", "39156-5": "kg/m2", "29463-7": "kg", "718-7": "g/dL", "4544-3": "%", "2571-8": "mg/dL"}
    assert {"kg/m^2", "kg/m²"} <= mp["body mass index (bmi)"]["units"]


def test_load_labs_is_none_without_observations(tmp_path):
    """The test fixture has no observations.csv, so match.py --fixture keeps the prototype behaviour."""
    assert load_labs(ROOT / "mappings" / "labs_v1.csv", tmp_path / "observations.csv", REF, 365) is None
