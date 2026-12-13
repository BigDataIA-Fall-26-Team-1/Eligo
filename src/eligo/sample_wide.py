"""Wide sample: recruiting trials across every disease area, plus every condition at least once.

Rule 1 (by area): for each area in params sample_wide.areas, the first per_area recruiting trials in
md5(nct_id) order that carry that MeSH term (relation 'ancestor' or 'condition'). One extra group holds
recruiting trials with no MeSH term at all, so they are not left out.
Rule 2 (top-up by condition): for each MeSH condition term among recruiting trials that no trial from
rule 1 carries, add its first trial in md5(nct_id) order. Every condition is then covered at least once.

A trial can sit in several areas; it is selected once. Values are bound as DuckDB parameters.
The type 2 diabetes sample (sample.py, reports/sample.json) is left unchanged.

Writes:
    reports/sample_wide.json       settings, counts, condition coverage, selected nct_ids
    reports/sample_wide_areas.csv  one row per area: recruiting trials, selected by rule 1, in the final sample

Usage (from the repo root):
    python src/eligo/sample_wide.py
    python src/eligo/sample_wide.py --fixture
"""

import csv
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.sample import connect  # noqa: E402

SUPPORTED_SELECTION = "ORDER BY md5(nct_id) LIMIT per_area, then one trial per uncovered condition"
NO_MESH = "No MeSH term"

REC = "SELECT nct_id FROM trials WHERE overall_status = ?"
AREA_ELIGIBLE_SQL = (f"SELECT count(DISTINCT nct_id) FROM mesh WHERE relation IN ('ancestor', 'condition') "
                     f"AND term = ? AND nct_id IN ({REC})")
AREA_SELECT_SQL = (f"SELECT DISTINCT nct_id, md5(nct_id) AS h FROM mesh WHERE relation IN ('ancestor', 'condition') "
                   f"AND term = ? AND nct_id IN ({REC}) ORDER BY h, nct_id LIMIT ?")
NO_MESH_ELIGIBLE_SQL = f"SELECT count(*) FROM ({REC}) r WHERE nct_id NOT IN (SELECT nct_id FROM mesh)"
NO_MESH_SELECT_SQL = (f"SELECT nct_id FROM ({REC}) r WHERE nct_id NOT IN (SELECT nct_id FROM mesh) "
                      f"ORDER BY md5(nct_id), nct_id LIMIT ?")
CONDITIONS_SQL = (f"SELECT count(DISTINCT term) FROM mesh WHERE relation = 'condition' AND nct_id IN ({REC})")
TOPUP_SQL = (f"WITH c AS (SELECT DISTINCT term, nct_id FROM mesh WHERE relation = 'condition' "
             f"AND nct_id IN ({REC})), "
             f"uncovered AS (SELECT term FROM c GROUP BY term HAVING count(*) FILTER (WHERE nct_id IN "
             f"(SELECT nct_id FROM sel)) = 0), "
             f"ranked AS (SELECT c.term, c.nct_id, row_number() OVER (PARTITION BY c.term "
             f"ORDER BY md5(c.nct_id), c.nct_id) AS k FROM c JOIN uncovered USING (term)) "
             f"SELECT term, nct_id FROM ranked WHERE k = 1")
COVERED_SQL = ("SELECT count(DISTINCT term) FROM mesh WHERE relation = 'condition' "
               "AND nct_id IN (SELECT nct_id FROM sel)")
IN_SAMPLE_SQL = ("SELECT count(DISTINCT nct_id) FROM mesh WHERE relation IN ('ancestor', 'condition') "
                 "AND term = ? AND nct_id IN (SELECT nct_id FROM sel)")


def md5_order(ids):
    return sorted(set(ids), key=lambda i: (hashlib.md5(i.encode()).hexdigest(), i))


def _set_selection(con, ids):
    con.execute("CREATE OR REPLACE TEMP TABLE sel (nct_id VARCHAR)")
    if ids:
        con.executemany("INSERT INTO sel VALUES (?)", [[i] for i in ids])


def select_wide(con, areas, status, per_area):
    """-> dict with per-area rows, top-up counts, condition coverage and the final nct_ids."""
    per_area = int(per_area)
    rows, chosen = [], set()
    for term in areas:
        eligible = con.execute(AREA_ELIGIBLE_SQL, [term, status]).fetchone()[0]
        ids = [r[0] for r in con.execute(AREA_SELECT_SQL, [term, status, per_area]).fetchall()]
        rows.append({"area": term, "recruiting_trials": eligible, "selected_by_area": len(ids)})
        chosen.update(ids)
    eligible = con.execute(NO_MESH_ELIGIBLE_SQL, [status]).fetchone()[0]
    ids = [r[0] for r in con.execute(NO_MESH_SELECT_SQL, [status, per_area]).fetchall()]
    rows.append({"area": NO_MESH, "recruiting_trials": eligible, "selected_by_area": len(ids)})
    chosen.update(ids)
    by_area = len(chosen)

    _set_selection(con, chosen)
    topup = con.execute(TOPUP_SQL, [status]).fetchall()
    uncovered_terms = len(topup)
    chosen.update(r[1] for r in topup)
    _set_selection(con, chosen)

    for row in rows:
        if row["area"] == NO_MESH:
            row["in_final_sample"] = con.execute(
                "SELECT count(*) FROM sel WHERE nct_id NOT IN (SELECT nct_id FROM mesh)").fetchone()[0]
        else:
            row["in_final_sample"] = con.execute(IN_SAMPLE_SQL, [row["area"]]).fetchone()[0]

    return {"areas": rows, "trials_by_area": by_area, "uncovered_conditions_before_topup": uncovered_terms,
            "trials_added_by_topup": len(chosen) - by_area,
            "conditions_total": con.execute(CONDITIONS_SQL, [status]).fetchone()[0],
            "conditions_covered": con.execute(COVERED_SQL).fetchone()[0],
            "nct_ids": md5_order(chosen)}


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    s = params["sample_wide"]
    if s["selection"] != SUPPORTED_SELECTION:
        sys.exit(f"sample_wide.selection must be {SUPPORTED_SELECTION!r}, not {s['selection']!r}")
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    con = connect(REPO_ROOT / params["paths"]["flat"] / snapshot_id)

    res = select_wide(con, s["areas"], s["status"], s["per_area"])
    with open(reports / "sample_wide_areas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["area", "recruiting_trials", "selected_by_area", "in_final_sample"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(res["areas"])
    out = {"snapshot_id": snapshot_id, "status": s["status"], "per_area": s["per_area"],
           "selection": s["selection"], "areas_configured": len(s["areas"]),
           "areas_with_no_recruiting_trials": [r["area"] for r in res["areas"] if r["recruiting_trials"] == 0],
           "trials_by_area": res["trials_by_area"],
           "uncovered_conditions_before_topup": res["uncovered_conditions_before_topup"],
           "trials_added_by_topup": res["trials_added_by_topup"],
           "conditions_total": res["conditions_total"], "conditions_covered": res["conditions_covered"],
           "selected": len(res["nct_ids"]), "nct_ids": res["nct_ids"]}
    (reports / "sample_wide.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "nct_ids"}, indent=2))


if __name__ == "__main__":
    main()
