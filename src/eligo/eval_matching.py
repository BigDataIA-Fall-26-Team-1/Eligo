"""Part 10, B3 extended: write reports/eval_matching.md, a hand check of matching outcomes
(docs/evaluation_plan.md, section 8).

60 patient-trial pairs from reports/match_summary.csv: 20 each of excluded, possible_needs_info and possible_match,
chosen by the plan's selection query (a fresh md5 draw). It leaves out the 20 pairs checked on 3 December
(reports/spot_check_matching.md) and the two inline-cohort trials, and reports how many pairs each filter removes.

For each pair: short patient id, age, sex, every rule from reports/match_results.csv with its outcome and reason
(the reason says what was found in the record), and the full clean_text of each line from criteria_lines. The
'correct? (yes/no)' and 'note' columns are for a person to fill, by the plan's definition of correct:
  excluded            the failing rule states what its line says, and the record really fails that line
  possible_needs_info no rule-category line should have excluded the patient, and each unknown rule really cannot
                      be decided from the record
  possible_match      every rule-category line really passes; declined or triaged lines are not judged

Rerunning keeps filled values, matched by (patient, trial). If a filled pair is no longer selected, the script stops
and writes nothing, so no hand check is lost. When all 20 pairs of an outcome are filled, the summary at the top
counts the yes answers against the target (at least 18 of 20 per outcome).

Not a DVC stage: it reads data/patients and data/flat, which are local DVC data.

Usage (from the repo root):
    python src/eligo/eval_matching.py
"""

import csv
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params  # noqa: E402

OUT_NAME = "eval_matching.md"
OUTCOMES = ("excluded", "possible_needs_info", "possible_match")
PER_OUTCOME = 20
TARGET = 18
JUDGED_BY = "Preksha, 17 December 2026"   # the person who filled correct? and note (the plan names her as B3 judge)
Z95 = 1.959964   # two-sided 95% normal quantile, for the Wilson interval (docs/evaluation_plan.md section 1 rule 5)
COHORT_TRIALS = ("NCT05651919", "NCT07702890")
CHECKED_3_DEC = (   # reports/spot_check_matching.md, as listed in docs/evaluation_plan.md section 8
    "922fb35e:NCT07467460", "dd9da64b:NCT04101669", "144c2edf:NCT07827625", "d57841fa:NCT07602036",
    "7512bbb4:NCT07881458", "982750f4:NCT07659574", "46976cf7:NCT07827625", "dde1d9b3:NCT06180837",
    "24660ff1:NCT05000996", "5e7ebf2c:NCT07420023", "e08cd545:NCT06694155", "a2fb233f:NCT07083336",
    "24660ff1:NCT07083336", "d15b23ed:NCT07602036", "9661a432:NCT06694155", "d3cb6736:NCT04101669",
    "76b20010:NCT07467460", "2c167999:NCT06180837", "144c2edf:NCT02861781", "6f45f2e9:NCT07420023")
CORRECT_MEANS = {
    "excluded": "the failing rule states what its line says, and the patient's record really fails that line",
    "possible_needs_info": "no rule-category line should have excluded the patient, and each unknown rule really "
                           "cannot be decided from the record",
    "possible_match": "every rule-category line really passes for the patient (declined or triaged lines are not "
                      "judged: they go to the coordinator by design)",
}


def _quoted(items):
    return ", ".join(f"'{x}'" for x in items)


# The selection query of docs/evaluation_plan.md section 8, word for word in its logic.
SELECT_SQL = f"""SELECT rollup, k, patient_id, nct_id FROM (
  SELECT rollup, patient_id, nct_id,
         row_number() OVER (PARTITION BY rollup
                            ORDER BY md5(patient_id || nct_id), patient_id, nct_id) AS k
  FROM read_csv('reports/match_summary.csv', all_varchar = true)
  WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
    AND nct_id NOT IN ({_quoted(COHORT_TRIALS)})
    AND left(patient_id, 8) || ':' || nct_id NOT IN (
      {_quoted(CHECKED_3_DEC)})
) WHERE k <= {PER_OUTCOME}
ORDER BY rollup, k"""

FILTER_COUNTS_SQL = f"""SELECT rollup,
       count(*) AS pairs,
       count(*) FILTER (WHERE nct_id IN ({_quoted(COHORT_TRIALS)})) AS cohort_removed,
       count(*) FILTER (WHERE nct_id NOT IN ({_quoted(COHORT_TRIALS)})
                        AND left(patient_id, 8) || ':' || nct_id IN ({_quoted(CHECKED_3_DEC)})) AS checked_removed
FROM read_csv('reports/match_summary.csv', all_varchar = true)
WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
GROUP BY rollup ORDER BY rollup"""

HEADER = ("| # | patient | age | sex | trial | rule(s): section, line, field, outcome, reason, source_span "
          "| clean_text of the line(s) | correct? (yes/no) | note |")
UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")


def esc(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def completed_years(birth, ref):
    return ref.year - birth.year - ((ref.month, ref.day) < (birth.month, birth.day))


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
        correct, note = cells[7], " | ".join(cells[8:])
        if correct or note:
            filled[(cells[1], cells[4])] = (correct, note)
    return filled


def pair_row(i, pid, nct, patient, ref, rules, lines, filled):
    """One table row: every rule of the pair (sorted by line) and the clean_text of each line they come from."""
    age = completed_years(date.fromisoformat(patient["BIRTHDATE"]), ref)
    rs = sorted(rules, key=lambda r: (int(r["line_no"]), int(r["rule_index"])))
    shown = "<br>".join(
        f"{lines.get((nct, int(r['line_no'])), ('?', ''))[0]}, line {r['line_no']}, {r['field']}, "
        f"**{r['outcome']}**: {esc(r['reason'])}; span \"{esc(r['source_span'])}\"" for r in rs)
    texts = "<br>".join(f"line {ln}: {esc(lines.get((nct, ln), ('', ''))[1])}"
                        for ln in sorted({int(r["line_no"]) for r in rs}))
    correct, note = filled.get((pid[:8], nct), ("", ""))
    return f"| {i} | {pid[:8]} | {age} | {patient['GENDER']} | {nct} | {shown} | {texts} | {correct} | {note} |"


def wilson(k, n, z=Z95):
    """95% Wilson score interval for k successes out of n, as (low, high)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def outcome_summary(outcome, keys, filled):
    """'excluded: 19 of 20 correct (target at least 18): met' once all are filled; progress before that."""
    answers = [filled.get(k, ("", ""))[0].strip().lower() for k in keys]
    done = [a for a in answers if a in ("yes", "no")]
    if len(keys) < PER_OUTCOME:
        return f"- **{outcome}**: only {len(keys)} pairs available (fewer than {PER_OUTCOME}); not scored."
    if len(done) < len(keys):
        return f"- **{outcome}**: {len(done)} of {len(keys)} pairs judged so far; not scored yet."
    yes = done.count("yes")
    verdict = "met" if yes >= TARGET else "missed"
    lo, hi = wilson(yes, len(keys))
    return (f"- **{outcome}**: {yes} of {len(keys)} correct (95% Wilson interval {lo:.3f} to {hi:.3f}; "
            f"target at least {TARGET} of {PER_OUTCOME}): **{verdict}**.")


def git_commit():
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                             text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "reports/match_summary.csv",
                                "reports/match_results.csv"], cwd=REPO_ROOT, capture_output=True,
                               text=True).stdout.strip()
        return sha + (" (match files differ from this commit)" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main():
    import duckdb
    params = load_params()
    pp = params["patients"]
    reports = REPO_ROOT / params["paths"]["reports"]
    snap = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    ref = date.fromisoformat(str(pp["reference_date"]))
    out_path = reports / OUT_NAME

    con = duckdb.connect()
    # The documented query uses a repo-relative path; run it with the absolute path, so the result never depends on
    # the folder the script is started from (a relative path is resolved against the working directory first).
    summary = str((reports / "match_summary.csv").resolve()).replace("'", "''")
    picked = con.execute(SELECT_SQL.replace("'reports/match_summary.csv'", f"'{summary}'")).fetchall()
    counts = {r: (p, c, d) for r, p, c, d in
              con.execute(FILTER_COUNTS_SQL.replace("'reports/match_summary.csv'", f"'{summary}'")).fetchall()}

    wanted = {(pid, nct) for _, _, pid, nct in picked}
    rules = {}
    with open(reports / "match_results.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["patient_id"], r["nct_id"]) in wanted:
                rules.setdefault((r["patient_id"], r["nct_id"]), []).append(r)
    with open(REPO_ROOT / pp["dir"] / "patients.csv", newline="", encoding="utf-8") as f:
        pts = {p["Id"]: p for p in csv.DictReader(f)}
    alive = [i for i, p in pts.items() if not p["DEATHDATE"]]
    if len({i[:8] for i in alive}) != len(alive):
        sys.exit("8-character patient ids are not unique among living patients")

    ids = sorted({n for _, _, _, n in picked})
    lines = {}
    if ids:
        q = (f"SELECT nct_id, line_no, section, clean_text FROM read_parquet(?) "
             f"WHERE nct_id IN ({', '.join('?' * len(ids))})")
        path = str(REPO_ROOT / params["paths"]["flat"] / snap / "criteria_lines.parquet")
        for n, ln, s, t in con.execute(q, [path] + ids).fetchall():
            lines[(n, ln)] = (s, t)

    filled = read_filled(out_path)
    selected = {(pid[:8], nct) for _, _, pid, nct in picked}
    lost = sorted(k for k in filled if k not in selected)
    if lost:
        sys.exit(f"{out_path.relative_to(REPO_ROOT)} has filled rows for pairs no longer selected: "
                 f"{lost}; nothing written")

    by_outcome = {o: [(pid, nct) for r, _, pid, nct in picked if r == o] for o in OUTCOMES}
    out = ["# B3: matching hand check (extended)", "",
           "Is each matching outcome right for a patient and trial pair, given the trial's criteria lines and the "
           "patient's record? `docs/evaluation_plan.md`, section 8. Fill in `correct? (yes/no)` and `note` for "
           "each pair. Rerunning `python src/eligo/eval_matching.py` keeps filled values.", "",
           "## Result", "",
           f"Judged by {JUDGED_BY}, by the plan's definition of correct for each outcome; a pair with several failing "
           "rules counts as correct only if every failing rule is right (section 14, item 5).", ""]
    out += [outcome_summary(o, [(pid[:8], nct) for pid, nct in by_outcome[o]], filled) for o in OUTCOMES]
    out += ["", "First measurement, kept as is: 19 of 20 exclusions correct (`reports/spot_check_matching.md`, "
            "3 December 2026).", "",
            "## How the pairs were chosen", "",
            f"- Commit {git_commit()}; snapshot {snap}; patients from `{pp['dir']}`; matching mapping "
            f"`{pp.get('match_mapping', pp.get('conditions_mapping'))}`.",
            "- Pairs from `reports/match_summary.csv`; rules with their outcome and reason from "
            "`reports/match_results.csv`; criteria text is `clean_text` from "
            f"`{params['paths']['flat']}/{snap}/criteria_lines.parquet`.",
            f"- Age is completed years at `patients.reference_date` {ref.isoformat()}; sex is Synthea `GENDER`. "
            f"Patient ids are the first 8 characters (unique among the {len(alive)} living patients).",
            "- \"Not in record\" counts as absent because Synthea records are complete for the conditions it models; "
            "with real records it would be unknown (see `docs/status.md`).", "",
            "| outcome | pairs | removed: inline-cohort trials | removed: checked on 3 Dec | selected |",
            "|---|---|---|---|---|"]
    for o in OUTCOMES:
        p, c, d = counts.get(o, (0, 0, 0))
        out.append(f"| {o} | {p} | {c} | {d} | {len(by_outcome[o])} |")
    out += ["", "Selection query (DuckDB, run from the repo root):", "", "```sql", SELECT_SQL, "```"]
    for o in OUTCOMES:
        out += ["", f"## {o} ({len(by_outcome[o])})", "", f"Correct means: {CORRECT_MEANS[o]}.", "",
                HEADER, "|---|---|---|---|---|---|---|---|---|"]
        for i, (pid, nct) in enumerate(by_outcome[o], 1):
            out.append(pair_row(i, pid, nct, pts[pid], ref, rules.get((pid, nct), []), lines, filled))
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(json.dumps({"selected": {o: len(v) for o, v in by_outcome.items()}, "filled_kept": len(filled),
                      "living_patients": len(alive)}, indent=2))


if __name__ == "__main__":
    main()
