"""Tests for src/eligo/crosswalk_sample.py (Part 3 step 11).

Unit tests on small constructed slice rows, and the fixture run on the constructed files in tests/fixtures/umls
(no licensed files, no network).
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import crosswalk_sample as cw  # noqa: E402


def _concept(code, mesh_codes="", mesh_names=""):
    return {"snomed_code": code, "name": f"name {code}", "mesh_codes": mesh_codes, "mesh_names": mesh_names}


CONCEPTS = [_concept("1", "D1 | D2", "Heading one | Heading two"), _concept("2", "D3", "Heading three"),
            _concept("3")] + [_concept(str(100 + i), f"D{100 + i}", f"Heading {i}") for i in range(30)]


def test_pairs_split_joined_headings_and_skip_codes_without_mesh():
    pairs = cw.crosswalk_pairs(CONCEPTS)
    assert len(pairs) == 33
    assert {(p["snomed_code"], p["mesh_code"], p["mesh_heading"]) for p in pairs if p["snomed_code"] == "1"} == \
        {("1", "D1", "Heading one"), ("1", "D2", "Heading two")}


def test_mismatched_codes_and_names_stop():
    with pytest.raises(cw.CrosswalkError, match="2 MeSH codes but 1 MeSH names"):
        cw.crosswalk_pairs([_concept("1", "D1 | D2", "Only one")])


def test_selection_is_20_and_reproducible():
    a, b = cw.select(cw.crosswalk_pairs(CONCEPTS)), cw.select(list(reversed(cw.crosswalk_pairs(CONCEPTS))))
    assert len(a) == 20 and a == b and [r["rank"] for r in a] == list(range(1, 21))


def test_rerun_keeps_marks_and_stops_if_a_marked_pair_is_lost():
    sel = cw.select(cw.crosswalk_pairs(CONCEPTS))
    old = [{**sel[0], "verdict": "same", "note": "kept"}]
    kept = cw.merge_marks([dict(r) for r in sel], old)
    assert (kept[0]["verdict"], kept[0]["note"]) == ("same", "kept") and kept[1]["verdict"] == ""
    with pytest.raises(cw.CrosswalkError, match="no longer selected"):
        cw.merge_marks([dict(r) for r in sel], [{"snomed_code": "x", "mesh_code": "Dx", "verdict": "wrong", "note": ""}])


def test_summary_counts_and_states_who_marked():
    rows = [{"rank": i, "verdict": v} for i, v in enumerate(["same"] * 17 + ["broader", "narrower", "wrong"], start=1)]
    s = cw.summarize(rows, 33, "Verdicts by Claude (LLM), not reviewed by a person.")
    assert s["verdict_counts"] == {"same": 17, "broader": 1, "narrower": 1, "wrong": 1}
    assert s["precision_same"] == 0.85 and s["precision_same_text"] == "17 of 20 pairs same, on a 20-pair sample"
    assert s["verdicts_marked_by"] == "Verdicts by Claude (LLM), not reviewed by a person."


def test_report_needs_every_verdict_and_a_marker():
    with pytest.raises(cw.CrosswalkError, match="rank 2"):
        cw.summarize([{"rank": 1, "verdict": "same"}, {"rank": 2, "verdict": ""}], 2, "someone")
    with pytest.raises(cw.CrosswalkError, match="--marked-by is required"):
        cw.summarize([{"rank": 1, "verdict": "same"}], 1, " ")


def test_fixture_run_sheet_then_report():
    out = ROOT / "tests" / "fixtures" / "out"
    p = subprocess.run([sys.executable, "src/eligo/ontology.py", "--fixture"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    sheet = out / "ontology" / "crosswalk_review.csv"
    sheet.unlink(missing_ok=True)
    run = [sys.executable, "src/eligo/crosswalk_sample.py", "--fixture"]
    p = subprocess.run(run, cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    with open(sheet, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert {(r["snomed_code"], r["mesh_code"]) for r in rows} == {("44054006", "D003924"), ("73211009", "D003920")}
    p = subprocess.run(run + ["--report", "--marked-by", "test"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode != 0 and "without a valid verdict" in p.stdout + p.stderr       # nothing marked yet
    for r in rows:
        r["verdict"], r["note"] = "same", "constructed"
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cw.SHEET_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    p = subprocess.run(run + ["--report", "--marked-by", "test"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    report = json.loads((out / "reports" / "crosswalk_precision.json").read_text(encoding="utf-8"))
    assert report["population_pairs"] == 2 and report["verdict_counts"]["same"] == 2
    csv_text = (out / "reports" / "crosswalk_precision.csv").read_text(encoding="utf-8")
    assert "Type 2 diabetes mellitus" not in csv_text and "snomed_name" not in csv_text      # no SNOMED CT names
