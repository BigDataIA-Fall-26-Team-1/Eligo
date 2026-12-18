"""Tests for src/eligo/synthea_expand.py without Java or Synthea: the keep module, the Synthea command and the merge."""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import synthea_expand as se  # noqa: E402

P = {"seed": 42, "clinician_seed": 42, "reference_date": "2026-12-01", "age_range": "18-90", "state": "Massachusetts"}


def _write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def test_keep_module_keeps_any_listed_code_and_follows_synthea_format():
    m = se.keep_module("lung", ["254637007", 254632001])
    assert set(m["states"]) == {"Initial", "Terminal", "Keep"} and m["gmf_version"] == 2
    first, rest = m["states"]["Initial"]["conditional_transition"]
    assert first["transition"] == "Keep" and rest == {"transition": "Terminal"}
    assert first["condition"]["condition_type"] == "Or"
    assert [c["codes"][0]["code"] for c in first["condition"]["conditions"]] == ["254637007", "254632001"]
    assert all(c["condition_type"] == "Active Condition" for c in first["condition"]["conditions"])


def test_command_reuses_the_original_settings_with_the_batch_seed():
    cmd = se.synthea_command(P, {"seed": 4203, "population": 12}, Path("/x/batches/b"), 5000)
    s = " ".join(cmd)
    assert "-s 4203" in s and "-cs 42" in s and "-p 12" in s and "-r 20261201" in s and "-a 18-90" in s
    keep = str(Path("/x/batches/b") / "keep.json")   # backslashes on Windows, slashes elsewhere
    assert f"-k {keep}" in s and "--generate.only_alive_patients=true" in s
    assert "--generate.max_attempts_to_keep_patient=5000" in s and cmd[-1] == "Massachusetts"


def test_merge_appends_batches_keeps_base_and_dedupes_shared_tables(tmp_path):
    base, b1 = tmp_path / "csv_base", tmp_path / "batches" / "b1"
    _write(base / "patients.csv", ["Id", "DEATHDATE"], [["p1", ""], ["p2", "2020-01-01"]])
    _write(b1 / "csv" / "patients.csv", ["Id", "DEATHDATE"], [["p3", ""]])
    _write(base / "organizations.csv", ["Id", "REVENUE"], [["o1", "10"]])
    _write(b1 / "csv" / "organizations.csv", ["Id", "REVENUE"], [["o1", "99"], ["o2", "5"]])
    out = tmp_path / "csv"
    written, problems = se.merge(base, [b1], out)
    assert _read(out / "patients.csv")[1:] == [["p1", ""], ["p2", "2020-01-01"], ["p3", ""]]
    assert _read(out / "organizations.csv")[1:] == [["o1", "10"], ["o2", "5"]]   # first row per Id kept
    assert written == {"organizations.csv": 2, "patients.csv": 3} and problems == []
    assert _read(base / "patients.csv")[1:] == [["p1", ""], ["p2", "2020-01-01"]]  # base untouched
    assert se.merge(base, [b1], out)[0] == written                               # rerun gives the same result


def test_merge_reports_header_changes_and_repeated_patient_ids(tmp_path):
    base, b1 = tmp_path / "csv_base", tmp_path / "batches" / "b1"
    _write(base / "patients.csv", ["Id", "DEATHDATE"], [["p1", ""]])
    _write(b1 / "csv" / "patients.csv", ["Id", "DEATHDATE"], [["p1", ""]])
    _write(base / "conditions.csv", ["PATIENT", "CODE"], [["p1", "44054006"]])
    _write(b1 / "csv" / "conditions.csv", ["PATIENT", "CODE", "EXTRA"], [["p1", "1", "x"]])
    _, problems = se.merge(base, [b1], tmp_path / "csv")
    assert any("conditions.csv: header differs" in p for p in problems)
    assert any("patients.csv: 1 Id(s) come from more than one run" in p for p in problems)


def test_living_with_codes_counts_only_living_patients(tmp_path):
    d = tmp_path / "csv"
    _write(d / "patients.csv", ["Id", "DEATHDATE"], [["p1", ""], ["p2", "2020-01-01"]])
    _write(d / "conditions.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "SYSTEM", "CODE", "DESCRIPTION"],
           [["", "", "p1", "e", "S", "86406008", "HIV"], ["", "", "p2", "e", "S", "86406008", "HIV"]])
    living, have = se.living_with_codes(d, ["86406008"])
    assert living == {"p1"} and have == {"86406008": {"p1"}}


def test_an_id_repeated_within_one_run_is_not_a_problem(tmp_path):
    base, b1 = tmp_path / "csv_base", tmp_path / "batches" / "b1"
    _write(base / "imaging_studies.csv", ["Id", "SERIES"], [["i1", "s1"], ["i1", "s2"]])   # normal in Synthea
    _write(b1 / "csv" / "imaging_studies.csv", ["Id", "SERIES"], [["i2", "s1"], ["i2", "s2"]])
    written, problems = se.merge(base, [b1], tmp_path / "csv")
    assert written == {"imaging_studies.csv": 4} and problems == []


def test_a_batch_can_set_its_own_attempts(monkeypatch, tmp_path, capsys):
    exp = {"max_attempts_to_keep_patient": 5000, "batches": [
        {"name": "a", "seed": 1, "population": 2, "codes": [1]},
        {"name": "b", "seed": 2, "population": 2, "codes": [2], "max_attempts": 20000}]}
    params = {"patients": {**P, "dir": str(tmp_path / "patients" / "csv"), "expansion": exp},
              "paths": {"reports": str(tmp_path)}}
    monkeypatch.setattr(se, "load_params", lambda: params)
    monkeypatch.setattr(sys, "argv", ["synthea_expand.py", "--dry-run"])
    se.main()
    lines = capsys.readouterr().out.strip().splitlines()
    assert "max_attempts_to_keep_patient=5000" in lines[0] and "max_attempts_to_keep_patient=20000" in lines[1]
