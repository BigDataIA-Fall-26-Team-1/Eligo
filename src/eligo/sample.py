"""Part 4: choose the disease-area sample that extract's real run processes.

Writes:
    reports/disease_area_candidates.csv  the top 30 terms among recruiting trials, by distinct trial
                                         count, once by MeSH condition term (mesh.relation 'condition')
                                         and once by free-text condition (lower-cased, trimmed)
    reports/sample.json                  the chosen area, the exact query and its bound values, the
                                         eligible count before LIMIT, and the selected nct_ids

Selection is deterministic: ORDER BY md5(nct_id) LIMIT n, with nct_id as a tiebreak.
Values are bound as DuckDB parameters, never formatted into the SQL.

Usage (from the repo root):
    python src/eligo/sample.py            # real snapshot
    python src/eligo/sample.py --fixture  # committed fixture (selects 0 trials: no type 2 diabetes)
"""

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

SUPPORTED_SELECTION = "ORDER BY md5(nct_id) LIMIT n"
TOP_N = 30

SELECT_SQL = ("SELECT nct_id FROM trials WHERE overall_status = ? "
              "AND nct_id IN (SELECT nct_id FROM mesh WHERE relation = 'condition' AND term = ?) "
              "ORDER BY md5(nct_id), nct_id LIMIT ?")
ELIGIBLE_SQL = ("SELECT count(*) FROM trials WHERE overall_status = ? "
                "AND nct_id IN (SELECT nct_id FROM mesh WHERE relation = 'condition' AND term = ?)")
CANDIDATE_SQL = {
    "mesh_condition": ("SELECT m.term AS term, count(DISTINCT t.nct_id) AS n FROM trials t "
                       "JOIN mesh m USING (nct_id) WHERE t.overall_status = ? AND m.relation = 'condition' "
                       "GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT ?"),
    "condition_text": ("SELECT lower(trim(c.condition)) AS term, count(DISTINCT t.nct_id) AS n FROM trials t "
                       "JOIN conditions c USING (nct_id) WHERE t.overall_status = ? "
                       "GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT ?"),
}


def connect(flat):
    import duckdb
    con = duckdb.connect()
    for t in ("trials", "conditions", "mesh"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{Path(flat) / (t + '.parquet')}')")
    return con


def candidates(con, status, top_n=TOP_N):
    rows = []
    for source, sql in CANDIDATE_SQL.items():
        for rank, (term, n) in enumerate(con.execute(sql, [status, top_n]).fetchall(), start=1):
            rows.append({"source": source, "rank": rank, "term": term, "recruiting_trials": n})
    return rows


def select_sample(con, mesh_term, status, n):
    """-> (eligible count before LIMIT, selected nct_ids in md5 order)."""
    eligible = con.execute(ELIGIBLE_SQL, [status, mesh_term]).fetchone()[0]
    ids = [r[0] for r in con.execute(SELECT_SQL, [status, mesh_term, int(n)]).fetchall()]
    return eligible, ids


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    s = params["sample"]
    if s["selection"] != SUPPORTED_SELECTION:
        sys.exit(f"sample.selection must be {SUPPORTED_SELECTION!r}, not {s['selection']!r}")
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    con = connect(REPO_ROOT / params["paths"]["flat"] / snapshot_id)

    cands = candidates(con, s["status"])
    with open(reports / "disease_area_candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source", "rank", "term", "recruiting_trials"], lineterminator="\n")
        w.writeheader()
        w.writerows(cands)

    eligible, ids = select_sample(con, s["mesh_term"], s["status"], s["n"])
    out = {"snapshot_id": snapshot_id, "area_name": s["area_name"], "mesh_term": s["mesh_term"],
           "status": s["status"], "n": s["n"], "selection": s["selection"], "eligible": eligible,
           "selected": len(ids), "query": SELECT_SQL, "query_params": [s["status"], s["mesh_term"], s["n"]],
           "nct_ids": ids}
    (reports / "sample.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("area_name", "mesh_term", "eligible", "selected")}, indent=2))


if __name__ == "__main__":
    main()
