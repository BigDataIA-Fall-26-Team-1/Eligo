"""Part 5: write reports/spot_check_matching.md, a hand check of 20 excluded patient-trial pairs.

Pairs come from reports/match_summary.csv (rollup 'excluded'), chosen deterministically by
ORDER BY md5(patient_id || nct_id), leaving out NCT05651919 and NCT07702890 (inline-cohort known
limit). For each pair: short patient id, age, sex, every failing rule from reports/match_results.csv
(section, line, field, reason, source_span) and the full clean_text of each failing line from
criteria_lines. The 'correct? (yes/no)' and 'note' columns are for a person to fill.

Rerunning keeps any filled 'correct?' and 'note' values, matched by (patient, trial). If a filled
pair is no longer selected, the script stops and writes nothing, so no hand check is lost.

Not a DVC stage: it reads data/patients and data/flat, which are local DVC data.

Usage (from the repo root):
    python src/eligo/spot_check.py
"""

import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params  # noqa: E402
from eligo.match import completed_units  # noqa: E402

OUT_NAME = "spot_check_matching.md"
FILTER = "WHERE rollup = 'excluded' AND nct_id NOT IN ('NCT05651919', 'NCT07702890')"
SELECT_SQL = ("SELECT patient_id, nct_id\n"
              "FROM read_csv('reports/match_summary.csv', all_varchar = true)\n"
              f"{FILTER}\n"
              "ORDER BY md5(patient_id || nct_id), patient_id, nct_id\n"
              "LIMIT 20")
COUNT_SQL = f"SELECT count(*) FROM read_csv('reports/match_summary.csv', all_varchar = true) {FILTER}"
HEADER = ("| # | patient | age | sex | trial | failing rule(s): section, line, field, reason, source_span "
          "| clean_text of the line(s) | correct? (yes/no) | note |")
UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")


def esc(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def read_filled(path):
    """(patient, trial) -> (correct, note) for table rows where either column is filled."""
    if not path.exists():
        return {}
    filled = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith(("| # ", "|---")):
            continue
        cells = [c.strip() for c in UNESCAPED_PIPE.split(line)[1:-1]]
        if len(cells) < 9:
            continue
        correct, note = cells[7], " | ".join(cells[8:])   # an unescaped "|" typed in a note is kept
        if correct or note:
            filled[(cells[1], cells[4])] = (correct, note)
    return filled


def main():
    import duckdb
    params = load_params()
    pp = params["patients"]
    reports = REPO_ROOT / params["paths"]["reports"]
    snap = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    ref = date.fromisoformat(str(pp["reference_date"]))
    out_path = reports / OUT_NAME

    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{REPO_ROOT}'")   # the documented query uses repo-relative paths
    eligible = con.execute(COUNT_SQL).fetchone()[0]
    pairs = con.execute(SELECT_SQL).fetchall()

    fails = {}
    with open(reports / "match_results.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["outcome"] == "fail":
                fails.setdefault((r["patient_id"], r["nct_id"]), []).append(r)
    with open(REPO_ROOT / pp["dir"] / "patients.csv", newline="", encoding="utf-8") as f:
        pts = {p["Id"]: p for p in csv.DictReader(f)}
    alive = [i for i, p in pts.items() if not p["DEATHDATE"]]
    if len({i[:8] for i in alive}) != len(alive):
        sys.exit("8-character patient ids are not unique among living patients")

    ids = sorted({n for _, n in pairs})
    lines = {}
    if ids:
        q = (f"SELECT nct_id, line_no, section, clean_text FROM read_parquet(?) "
             f"WHERE nct_id IN ({', '.join('?' * len(ids))})")
        path = str(REPO_ROOT / params["paths"]["flat"] / snap / "criteria_lines.parquet")
        for n, ln, s, t in con.execute(q, [path] + ids).fetchall():
            lines[(n, ln)] = (s, t)

    filled = read_filled(out_path)
    selected = {(pid[:8], nct) for pid, nct in pairs}
    lost = sorted(k for k in filled if k not in selected)
    if lost:
        sys.exit(f"{out_path.relative_to(REPO_ROOT)} has filled rows for pairs no longer selected: "
                 f"{lost}; nothing written")

    out = ["# Spot check: excluded patient-trial pairs", "",
           "For a hand check of the matcher (Part 5 prototype). Fill in `correct? (yes/no)` and `note` for each "
           "pair. Rerunning `python src/eligo/spot_check.py` keeps filled values.", "",
           f"- Snapshot {snap}; patients from `{pp['dir']}` (Synthea seed {pp['seed']}); mapping "
           f"`{pp['conditions_mapping']}`.",
           "- Pairs from `reports/match_summary.csv` (rollup `excluded`); failing rules (outcome `fail`) from "
           "`reports/match_results.csv`; criteria text is `clean_text` from "
           f"`{params['paths']['flat']}/{snap}/criteria_lines.parquet`.",
           f"- Age is completed years at `patients.reference_date` {ref.isoformat()}; sex is Synthea `GENDER`. "
           f"Patient ids are the first 8 characters (unique among the {len(alive)} living patients).",
           "- NCT05651919 and NCT07702890 are left out (inline-cohort known limit, see `docs/status.md`).",
           f"- Measured: {eligible} excluded pairs remain after that filter; the first {len(pairs)} in md5 order "
           "are shown.", "",
           "Selection query (DuckDB, run from the repo root):", "", "```sql", SELECT_SQL, "```", "",
           HEADER, "|---|---|---|---|---|---|---|---|---|"]
    for i, (pid, nct) in enumerate(pairs, 1):
        p = pts[pid]
        age = completed_units(date.fromisoformat(p["BIRTHDATE"]), ref, "years")
        fr = sorted(fails[(pid, nct)], key=lambda r: (int(r["line_no"]), int(r["rule_index"])))
        rules = "<br>".join(f"{lines[(nct, int(r['line_no']))][0]}, line {r['line_no']}, {r['field']}: "
                            f"{esc(r['reason'])}; span \"{esc(r['source_span'])}\"" for r in fr)
        texts = "<br>".join(f"line {ln}: {esc(lines[(nct, ln)][1])}"
                            for ln in sorted({int(r["line_no"]) for r in fr}))
        correct, note = filled.get((pid[:8], nct), ("", ""))
        out.append(f"| {i} | {pid[:8]} | {age} | {p['GENDER']} | {nct} | {rules} | {texts} | {correct} | {note} |")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(json.dumps({"eligible": eligible, "selected": len(pairs), "filled_kept": len(filled)}, indent=2))


if __name__ == "__main__":
    main()
