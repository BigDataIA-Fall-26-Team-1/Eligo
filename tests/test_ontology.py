"""Tests for src/eligo/ontology.py (Part 3 step 3).

No licensed files are needed. tests/fixtures/umls holds small constructed files in the real RRF layout
(see its README.md); other cases write a few rows to a temporary folder. The direction rule tested here
(in a SNOMED CT isa row, CUI2/AUI2 is the child) was checked on real rows in step 3.1:
C0011849 CHD C0011860 isa, type 2 diabetes is a diabetes mellitus.
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology as on  # noqa: E402

FX_META = ROOT / "tests" / "fixtures" / "umls" / "META"
OUT = ROOT / "tests" / "fixtures" / "out" / "ontology"


def _rel(c1, a1, rel, c2, a2, rela, sab="SNOMEDCT_US", sup="N"):
    return f"{c1}|{a1}|SCUI|{rel}|{c2}|{a2}|SCUI|{rela}|R1||{sab}|{sab}|||{sup}||"


def _write(tmp_path, rows):
    p = tmp_path / "MRREL.RRF"
    p.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return p


@pytest.fixture(scope="module")
def fx():
    aui_code, name, active, cuis, mesh = on.read_mrconso(FX_META / "MRCONSO.RRF")
    edges, unmapped, skipped = on.read_isa(FX_META / "MRREL.RRF", aui_code)
    return {"aui_code": aui_code, "name": name, "active": active, "cuis": cuis, "mesh": mesh,
            "edges": edges, "unmapped": unmapped, "skipped": skipped}


@pytest.fixture(scope="module")
def run():
    p = subprocess.run([sys.executable, "src/eligo/ontology.py", "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout[p.stdout.index("{"):])


# ---------- reading MRREL ----------

def test_isa_row_child_is_cui2(tmp_path):
    aui = {"A1": "73211009", "A2": "44054006"}
    edges, _, _ = on.read_isa(_write(tmp_path, [_rel("C1", "A1", "CHD", "C2", "A2", "isa")]), aui)
    assert edges == {("44054006", "73211009")}          # (child, parent)


def test_mirror_and_other_links_are_skipped(tmp_path):
    aui = {"A1": "73211009", "A2": "44054006"}
    rows = [_rel("C2", "A2", "PAR", "C1", "A1", "inverse_isa"),
            _rel("C2", "A2", "RO", "C1", "A1", "due_to"),
            _rel("C1", "A1", "CHD", "C2", "A2", "isa", sab="MSH"),
            _rel("C1", "A1", "CHD", "C2", "A2", "isa", sup="O")]
    edges, unmapped, skipped = on.read_isa(_write(tmp_path, rows), aui)
    assert edges == set() and unmapped == 0 and skipped == 1


def test_isa_with_unexpected_rel_stops(tmp_path):
    with pytest.raises(on.BuildError, match="expected CHD"):
        on.read_isa(_write(tmp_path, [_rel("C1", "A1", "PAR", "C2", "A2", "isa")]), {"A1": "1", "A2": "2"})


def test_atom_not_in_mrconso_is_counted(tmp_path):
    edges, unmapped, _ = on.read_isa(_write(tmp_path, [_rel("C1", "A1", "CHD", "C2", "A9", "isa")]), {"A1": "1"})
    assert edges == set() and unmapped == 1


def test_wrong_field_count_stops(tmp_path):
    with pytest.raises(on.BuildError, match="fields"):
        on.read_isa(_write(tmp_path, ["C1|A1|SCUI|CHD|C2"]), {})


# ---------- reading MRCONSO ----------

def test_names_and_active_flags(fx):
    assert fx["name"]["44054006"] == "Type 2 diabetes mellitus"          # PT, not the SY or the obsolete IS
    assert "44054006" in fx["active"] and "999999001" not in fx["active"]
    assert fx["name"]["999999001"] == "Constructed inactive concept"      # fallback name for an inactive code


def test_non_english_rows_are_skipped(fx):
    assert fx["name"]["44054006"] != "Diabetes tipo 2"


def test_mesh_main_headings_only(fx):
    assert fx["mesh"]["C0011860"] == {("D003924", "Diabetes Mellitus, Type 2")}   # the ET row is not used


# ---------- the slice ----------

def test_known_pair_direction(fx):
    _, _, parents = on.build_slice({"44054006"}, set(), fx["edges"])
    on.check_known_pair(parents)
    reversed_parents = {"73211009": {"44054006"}}
    with pytest.raises(on.BuildError, match="known pair"):
        on.check_known_pair(reversed_parents)


def test_ancestors_go_up_only(fx):
    in_slice, _, _ = on.build_slice({"44054006"}, set(), fx["edges"])
    assert {"73211009", "362969004", "64572001", "404684003", "138875005"} <= in_slice
    assert "90781000119102" not in in_slice                 # a child is never added by walking up
    assert "230690007" not in in_slice                      # an associated_with link is not "is a"


def test_child_due_to_code_can_be_an_isa_child(fx):
    """In the fixture, as can happen in SNOMED CT, the "due to type 2 diabetes" code is also an isa child
    of 44054006. The ontology alone would let it satisfy a type 2 diabetes rule; the T2D guard
    (conditions_v2.csv, expand = self, step 7) is what keeps it out."""
    _, _, parents = on.build_slice({"90781000119102"}, set(), fx["edges"])
    assert "44054006" in on.ancestors_of(["90781000119102"], parents)


# ---------- the fixture run ----------

def test_fixture_run_summary(run):
    assert run["seeds"] == 7 and run["seeds_synthea"] == 6
    assert run["seeds_missing"] == ["888888888"]
    assert run["seeds_inactive"] == ["999999001"]
    assert run["slice_concepts"] == 11 and run["slice_isa_links"] == 9
    assert run["isa_rows_suppressed_skipped"] == 1
    assert "999999002" not in {r["snomed_code"] for r in csv.DictReader(open(OUT / "slice_concepts.csv"))}


def test_fixture_outputs_are_lf_and_edges_stay_in_the_slice(run):
    for name in ("slice_concepts.csv", "slice_isa.csv", "slice_summary.json"):
        assert b"\r\n" not in (OUT / name).read_bytes()
    with open(OUT / "slice_concepts.csv", newline="", encoding="utf-8") as f:
        codes = {r["snomed_code"] for r in csv.DictReader(f)}
    with open(OUT / "slice_isa.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            assert r["child_code"] in codes and r["parent_code"] in codes
