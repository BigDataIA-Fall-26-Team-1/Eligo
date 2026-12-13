"""Tests for the wide sample (src/eligo/sample_wide.py) on small in-memory tables."""
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eligo.sample_wide import NO_MESH, md5_order, select_wide  # noqa: E402


def make_con():
    con = duckdb.connect()
    con.execute("CREATE TABLE trials (nct_id VARCHAR, overall_status VARCHAR)")
    con.execute("CREATE TABLE mesh (nct_id VARCHAR, mesh_id VARCHAR, term VARCHAR, relation VARCHAR)")
    trials = [(f"NCT{i:08d}", "RECRUITING") for i in range(1, 13)] + [("NCT99999999", "COMPLETED")]
    con.executemany("INSERT INTO trials VALUES (?, ?)", trials)
    mesh = []
    for i in range(1, 7):                       # six cancer trials, one rare condition
        n = f"NCT{i:08d}"
        mesh.append((n, "D1", "Neoplasms", "ancestor"))
        mesh.append((n, "D2", "Rare Tumor" if i == 6 else "Breast Neoplasms", "condition"))
    for i in range(7, 10):                      # three heart trials
        n = f"NCT{i:08d}"
        mesh.append((n, "D3", "Cardiovascular Diseases", "ancestor"))
        mesh.append((n, "D4", "Heart Failure", "condition"))
    mesh.append(("NCT00000010", "D1", "Neoplasms", "condition"))   # top-level term used as a condition
    mesh.append(("NCT99999999", "D1", "Neoplasms", "ancestor"))    # not recruiting
    con.executemany("INSERT INTO mesh VALUES (?, ?, ?, ?)", mesh)  # NCT11, NCT12: no MeSH term
    return con


def test_every_condition_covered_and_counts():
    res = select_wide(make_con(), ["Neoplasms", "Cardiovascular Diseases"], "RECRUITING", 2)
    assert res["conditions_covered"] == res["conditions_total"] == 4
    areas = {r["area"]: r for r in res["areas"]}
    assert areas["Neoplasms"]["recruiting_trials"] == 7          # 6 ancestor + 1 condition, not the completed one
    assert areas["Cardiovascular Diseases"]["recruiting_trials"] == 3
    assert areas[NO_MESH]["recruiting_trials"] == 2
    assert all(r["selected_by_area"] == 2 for r in res["areas"])
    assert "NCT99999999" not in res["nct_ids"]


def test_rare_condition_added_by_topup():
    res = select_wide(make_con(), ["Neoplasms"], "RECRUITING", 1)
    assert "NCT00000006" in res["nct_ids"]                       # the only Rare Tumor trial
    assert res["trials_added_by_topup"] <= res["uncovered_conditions_before_topup"]
    assert res["conditions_covered"] == res["conditions_total"]


def test_deterministic_and_no_duplicates():
    a = select_wide(make_con(), ["Neoplasms", "Cardiovascular Diseases"], "RECRUITING", 2)
    b = select_wide(make_con(), ["Neoplasms", "Cardiovascular Diseases"], "RECRUITING", 2)
    assert a["nct_ids"] == b["nct_ids"]
    assert len(a["nct_ids"]) == len(set(a["nct_ids"]))
    assert a["nct_ids"] == md5_order(a["nct_ids"])


def test_unknown_area_reports_zero_not_crash():
    res = select_wide(make_con(), ["Not A Real Area"], "RECRUITING", 2)
    assert res["areas"][0]["recruiting_trials"] == 0


def test_python_md5_order_matches_duckdb():
    con = make_con()
    db = [r[0] for r in con.execute("SELECT nct_id FROM trials ORDER BY md5(nct_id), nct_id").fetchall()]
    assert md5_order(db) == db
