"""Tests for src/eligo/synthea_codes.py (Part 3 step 2).

No real jar is needed: every test builds a tiny jar (a zip) in memory, either from small
constructed modules written here or from tests/fixtures/synthea/modules (constructed excerpts that
use real Synthea state names, codes and displays). Patients come from tests/fixtures/patients.
"""

import csv
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import synthea_codes as sc  # noqa: E402

FX_MODULES = ROOT / "tests" / "fixtures" / "synthea" / "modules"
FX_PATIENTS = ROOT / "tests" / "fixtures" / "patients"


def _cond(code, display, system="SNOMED-CT"):
    return {"type": "ConditionOnset", "codes": [{"system": system, "code": code, "display": display}]}


def _jar(files):
    """files: {path inside the jar: dict (written as JSON) or bytes}."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content if isinstance(content, bytes) else json.dumps(content))
    buf.seek(0)
    return zipfile.ZipFile(buf)


def _csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------- reading the jar ----------

def test_only_condition_onset_states_are_collected():
    zf = _jar({"modules/a.json": {"states": {
        "Onset": _cond("111", "Thing one (disorder)"),
        "Died": {"type": "Death", "codes": [{"system": "SNOMED-CT", "code": "222", "display": "cause"}]},
        "Check": {"type": "Simple", "conditional_transition": [{"condition": {
            "condition_type": "Active Condition", "codes": [{"system": "SNOMED-CT", "code": "333"}]}}]},
        "Proc": {"type": "Procedure", "codes": [{"system": "SNOMED-CT", "code": "444", "display": "p"}]},
    }}})
    assert set(sc.condition_codes(zf)) == {"111"}


def test_non_snomed_codes_are_skipped():
    zf = _jar({"modules/a.json": {"states": {"A": _cond("111", "x"), "B": _cond("E11", "y", system="ICD-10")}}})
    assert set(sc.condition_codes(zf)) == {"111"}


def test_files_outside_modules_and_non_json_are_ignored():
    zf = _jar({"modules/a.json": {"states": {"A": _cond("111", "x")}},
               "modules/lookup_tables/t.csv": b"code\n999\n",
               "templates/b.json": {"states": {"B": _cond("555", "y")}}})
    assert sc.module_names(zf) == ["modules/a.json"]
    assert set(sc.condition_codes(zf)) == {"111"}


def test_submodules_in_subfolders_are_read_and_named():
    zf = _jar({"modules/metabolic_syndrome/kidney_conditions.json": {"states": {"A": _cond("111", "x")}}})
    assert sc.condition_codes(zf)["111"]["modules"] == {"modules/metabolic_syndrome/kidney_conditions.json"}


def test_same_code_in_two_modules_is_one_row():
    zf = _jar({"modules/stroke.json": {"states": {"A": _cond("230690007", "Cerebrovascular accident (disorder)")}},
               "modules/heart/avrr/outcomes.json": {"states": {"A": _cond("230690007",
                                                                          "Cerebrovascular accident (disorder)")}}})
    v = sc.condition_codes(zf)["230690007"]
    assert v["states"] == 2
    assert v["modules"] == {"modules/stroke.json", "modules/heart/avrr/outcomes.json"}


def test_module_without_states_is_fine():
    zf = _jar({"modules/a.json": {"name": "no states"}, "modules/b.json": {"states": {"A": _cond("111", "x")}}})
    assert set(sc.condition_codes(zf)) == {"111"}


# ---------- patients ----------

def test_living_patients_counts_distinct_living_only():
    patients = [{"Id": "p1", "DEATHDATE": ""}, {"Id": "p2", "DEATHDATE": ""}, {"Id": "dead", "DEATHDATE": "2026-01-01"}]
    conditions = [{"PATIENT": "p1", "CODE": "111"}, {"PATIENT": "p1", "CODE": "111"},   # two records, one patient
                  {"PATIENT": "p2", "CODE": "111"}, {"PATIENT": "dead", "CODE": "111"},
                  {"PATIENT": "dead", "CODE": "222"}]
    assert sc.living_patients_per_code(patients, conditions) == {"111": 2}


def test_rows_are_sorted_by_code_and_hold_no_patient_ids():
    codes = {"90781000119102": {"descriptions": {"b"}, "modules": {"modules/k.json"}, "states": 1},
             "44054006": {"descriptions": {"a"}, "modules": {"modules/m.json", "modules/a.json"}, "states": 2}}
    rows = sc.rows_for_csv(codes, {"44054006": 3})
    assert [r["snomed_code"] for r in rows] == ["44054006", "90781000119102"]
    assert rows[0]["modules"] == "modules/a.json | modules/m.json"
    assert [r["living_patients"] for r in rows] == [3, 0]
    assert list(rows[0]) == sc.COLUMNS


# ---------- the committed fixture modules ----------

def test_fixture_modules_give_the_expected_codes():
    with zipfile.ZipFile(sc.fixture_jar(FX_MODULES)) as zf:
        codes = sc.condition_codes(zf)
    assert set(codes) == {"26929004", "44054006", "230690007", "714628002", "90781000119102"}
    assert codes["230690007"]["states"] == 2          # stroke.json and heart/avrr/outcomes.json; the Death state is not counted
    assert codes["44054006"]["descriptions"] == {"Diabetes mellitus type 2 (disorder)"}


def test_fixture_patients_are_all_in_the_fixture_list():
    with zipfile.ZipFile(sc.fixture_jar(FX_MODULES)) as zf:
        codes = sc.condition_codes(zf)
    living = sc.living_patients_per_code(_csv(FX_PATIENTS / "patients.csv"), _csv(FX_PATIENTS / "conditions.csv"))
    assert set(living) <= set(codes)
    assert living == {"26929004": 1, "44054006": 1}   # the constructed deceased record is left out


def test_fixture_run_writes_an_lf_csv():
    p = subprocess.run([sys.executable, "src/eligo/synthea_codes.py", "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    summary = json.loads(p.stdout)
    assert summary["distinct_codes"] == 5 and summary["patient_codes_not_in_list"] == []
    out = ROOT / "tests" / "fixtures" / "out" / "synthea_condition_codes.csv"
    assert b"\r\n" not in out.read_bytes()
    assert [r["snomed_code"] for r in _csv(out)] == ["26929004", "44054006", "230690007", "714628002",
                                                     "90781000119102"]


@pytest.mark.parametrize("code", ["714628002", "90781000119102"])
def test_codes_never_mapped_to_t2d_are_still_listed(code):
    """Prediabetes and a kidney code are generated by Synthea, so they belong in the list.
    Being in this list does not map them to anything; conditions_v1.csv is unchanged."""
    with zipfile.ZipFile(sc.fixture_jar(FX_MODULES)) as zf:
        assert code in sc.condition_codes(zf)
