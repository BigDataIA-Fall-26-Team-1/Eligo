"""Tests for the disease-area sample (src/eligo/sample.py).

The fixture tables are rebuilt from the committed raw fixture with flatten.extract_study into a
temp dir, so these tests do not depend on tests/fixtures/out. Constructed cases are labelled.
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.extract import sample_nct_ids  # noqa: E402
from eligo.flatten import extract_study, schemas  # noqa: E402
from eligo.sample import TOP_N, candidates, connect, select_sample  # noqa: E402

FIXTURE_PAGE = ROOT / "tests" / "fixtures" / "raw" / "FIXTURE" / "page_0001.json"


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    import pyarrow as pa
    import pyarrow.parquet as pq
    out = tmp_path_factory.mktemp("flat")
    tables = {"trials": [], "conditions": [], "mesh": []}
    for i, study in enumerate(json.loads(FIXTURE_PAGE.read_text())["studies"]):
        trial, conds, mesh, _, _, _ = extract_study(study, "FIXTURE", FIXTURE_PAGE.name, i)
        tables["trials"].append(trial)
        tables["conditions"] += conds
        tables["mesh"] += mesh
    sch = schemas()
    for name, rows in tables.items():
        pq.write_table(pa.Table.from_pylist(rows, schema=sch[name]), out / f"{name}.parquet")
    return connect(out)


def test_candidates_match_a_direct_count(con):
    rows = candidates(con, "RECRUITING")
    mesh = [r for r in rows if r["source"] == "mesh_condition"]
    text = [r for r in rows if r["source"] == "condition_text"]
    assert 0 < len(mesh) <= TOP_N and 0 < len(text) <= TOP_N
    assert [r["rank"] for r in mesh] == list(range(1, len(mesh) + 1))
    assert [r["recruiting_trials"] for r in mesh] == sorted((r["recruiting_trials"] for r in mesh), reverse=True)
    for r in mesh:
        direct = con.execute("SELECT count(DISTINCT t.nct_id) FROM trials t JOIN mesh m USING (nct_id) "
                             "WHERE t.overall_status = 'RECRUITING' AND m.relation = 'condition' AND m.term = ?",
                             [r["term"]]).fetchone()[0]
        assert r["recruiting_trials"] == direct
    assert {r["term"] for r in mesh} == {"Esophageal Neoplasms", "Recurrence"}   # NCT03183115 (measured)


def test_select_sample_on_a_real_fixture_term(con):
    assert select_sample(con, "Esophageal Neoplasms", "RECRUITING", 30) == (1, ["NCT03183115"])


def test_default_params_select_nothing_on_the_fixture(con):
    # No fixture trial has the MeSH condition term "Diabetes Mellitus, Type 2" (measured).
    assert select_sample(con, "Diabetes Mellitus, Type 2", "RECRUITING", 30) == (0, [])


def test_selection_is_md5_ordered_and_deterministic(tmp_path):
    # Constructed: 5 recruiting trials sharing one term, plus one completed trial with the same term.
    import duckdb
    db = duckdb.connect()
    ids = ["NCT_A", "NCT_B", "NCT_C", "NCT_D", "NCT_E"]
    db.execute("CREATE TABLE trials (nct_id VARCHAR, overall_status VARCHAR)")
    db.execute("CREATE TABLE mesh (nct_id VARCHAR, mesh_id VARCHAR, term VARCHAR, relation VARCHAR)")
    db.executemany("INSERT INTO trials VALUES (?, 'RECRUITING')", [[i] for i in ids])
    db.execute("INSERT INTO trials VALUES ('NCT_Z', 'COMPLETED')")
    db.executemany("INSERT INTO mesh VALUES (?, 'D1', 'Term X', 'condition')", [[i] for i in ids + ["NCT_Z"]])
    db.execute("INSERT INTO mesh VALUES ('NCT_A', 'D1', 'Term X', 'condition')")   # duplicate tag
    expected = sorted(ids, key=lambda i: hashlib.md5(i.encode()).hexdigest())[:3]
    assert select_sample(db, "Term X", "RECRUITING", 3) == (5, expected)
    assert select_sample(db, "Term X", "RECRUITING", 3) == (5, expected)


def test_extract_reads_the_sample_file(tmp_path):
    (tmp_path / "sample.json").write_text(json.dumps({"nct_ids": ["NCT1", "NCT2"]}))
    assert sample_nct_ids(tmp_path) == ["NCT1", "NCT2"]
    with pytest.raises(SystemExit, match="run the sample stage first"):
        sample_nct_ids(tmp_path / "missing")
