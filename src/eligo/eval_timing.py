"""Part 10 B5 (#124): screening time with and without Eligo, as fixed in docs/evaluation_plan.md section 11.

Sample (plan section 11, with section 14 item 6: the current reports/match_summary.csv): the first 10 pairs in
md5('b5:' || patient_id || nct_id) order with rollup excluded, possible_needs_info or possible_match, not in B3 or B4:

    B3, 3 December   the 20 pairs checked on 3 December (listed in the plan's B3 query, first 8 characters of the
                     patient id and the trial)
    B3 extended      the 60 pairs the plan's B3 query (section 8, verbatim) draws from the same file
    B4               the 20 pairs of the B4 sheet reports/eval_baseline_check.md

Each filter's count is reported twice: the pool pairs it covers on its own, and the pairs it removes in that order.

The sheet reports/eval_timing_sheet.md has one table row per pair (minutes, my decision, note: empty) and one section
per pair with the patient's age, sex, mapped conditions (codes in patients.match_mapping) and most recent lab values
(LOINCs in patients.lab_mapping, on or before patients.reference_date), and the trial's full criteria text (raw_text of
criteria_lines in line order). Pairs 1 to 5 are the text arm. Pairs 6 to 10 are the Eligo arm: the same facts plus the
app's Screen a patient view. The sheet holds no Eligo output (no rollup, rule, outcome or reason).

A sheet with any filled cell is kept unchanged; delete it to regenerate. When every row has minutes and a decision
and the rows equal the current draw, a rerun writes reports/eval_timing.md: the median minutes per arm and every pair
where the decision differs from Eligo's rollup (the only place a rollup is shown). No target.

Read-only on every input. No LLM calls.

Usage (from the repo root):
    python src/eligo/eval_timing.py            # real snapshot
    python src/eligo/eval_timing.py --fixture  # constructed fixture in tests/fixtures/timing/
"""

import csv
import json
import re
import statistics
import sys
from datetime import date
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.eval_baseline import parse_sheet as parse_b4_sheet  # noqa: E402
from eligo.eval_golden import InputError, dvc_md5, git_info, rel  # noqa: E402
from eligo.match import completed_units, lab_results, load_mapping  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "timing"
SAMPLE_N, TEXT_ARM_N = 10, 5
ROLLUPS = ("excluded", "possible_needs_info", "possible_match")
DECISIONS = {"excluded": "excluded", "needs information": "possible_needs_info", "possible match": "possible_match"}
NO_TARGET = "indicative only, one reader, 10 pairs, different pairs per arm"
APP_VIEW = "1. Screen a patient"
TABLE_COLUMNS = ("#", "arm", "patient (short id in the app)", "trial", "minutes",
                 "my decision (excluded / needs information / possible match)", "note")

# docs/evaluation_plan.md section 8, verbatim (a test checks that it still appears there unchanged)
B3_SQL = """SELECT rollup, k, patient_id, nct_id FROM (
  SELECT rollup, patient_id, nct_id,
         row_number() OVER (PARTITION BY rollup
                            ORDER BY md5(patient_id || nct_id), patient_id, nct_id) AS k
  FROM read_csv('reports/match_summary.csv', all_varchar = true)
  WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
    AND nct_id NOT IN ('NCT05651919', 'NCT07702890')
    AND left(patient_id, 8) || ':' || nct_id NOT IN (
      '922fb35e:NCT07467460', 'dd9da64b:NCT04101669', '144c2edf:NCT07827625', 'd57841fa:NCT07602036',
      '7512bbb4:NCT07881458', '982750f4:NCT07659574', '46976cf7:NCT07827625', 'dde1d9b3:NCT06180837',
      '24660ff1:NCT05000996', '5e7ebf2c:NCT07420023', 'e08cd545:NCT06694155', 'a2fb233f:NCT07083336',
      '24660ff1:NCT07083336', 'd15b23ed:NCT07602036', '9661a432:NCT06694155', 'd3cb6736:NCT04101669',
      '76b20010:NCT07467460', '2c167999:NCT06180837', '144c2edf:NCT02861781', '6f45f2e9:NCT07420023')
) WHERE k <= 20
ORDER BY rollup, k"""
PLAN_SUMMARY = "read_csv('reports/match_summary.csv', all_varchar = true)"
DEC3_KEYS = tuple(re.findall(r"'([0-9a-f]{8}:NCT\d{8})'", B3_SQL))


# ---------- paths

def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    return {"patients": root / "patients.csv", "conditions": root / "conditions.csv",
            "observations": root / "observations.csv", "criteria": root / "criteria_lines.csv",
            "summary": root / "match_summary.csv", "b4_sheet": root / "eval_baseline_check.md",
            "cond_mapping": root / "conditions_mapping.csv", "lab_mapping": root / "labs_mapping.csv",
            "ref": date(2026, 12, 1), "sheet": root / "out" / "eval_timing_sheet.md",
            "out_md": root / "out" / "eval_timing.md", "fixture": True}


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    manifest = reports / "manifest.json"
    if not manifest.exists():
        raise InputError(f"missing {manifest}; run from a checkout with the reports committed")
    snapshot = json.loads(manifest.read_text())["snapshot_id"]
    pp = params["patients"]
    pdir = REPO_ROOT / pp["dir"]
    return {"patients": pdir / "patients.csv", "conditions": pdir / "conditions.csv",
            "observations": pdir / "observations.csv",
            "criteria": REPO_ROOT / params["paths"]["flat"] / snapshot / "criteria_lines.parquet",
            "summary": reports / "match_summary.csv", "b4_sheet": reports / "eval_baseline_check.md",
            "cond_mapping": REPO_ROOT / pp["match_mapping"], "lab_mapping": REPO_ROOT / pp["lab_mapping"],
            "ref": date.fromisoformat(str(pp["reference_date"])), "sheet": reports / "eval_timing_sheet.md",
            "out_md": reports / "eval_timing.md", "fixture": False}


INPUT_KEYS = ("patients", "conditions", "observations", "criteria", "summary", "b4_sheet", "cond_mapping",
              "lab_mapping")


def require_inputs(paths):
    missing = [rel(paths[k]) for k in INPUT_KEYS if not Path(paths[k]).exists()]
    if missing:
        raise InputError("missing input(s): " + ", ".join(missing))


def _reader(path):
    p = Path(path).as_posix()
    return f"read_parquet('{p}')" if p.endswith(".parquet") else f"read_csv('{p}', header = true)"


def _csv_reader(path):
    return f"read_csv('{Path(path).as_posix()}', all_varchar = true)"


def b3_sql(summary):
    """B3_SQL with its reader pointed at the given file (identical text on the real path)."""
    if PLAN_SUMMARY not in B3_SQL:
        raise AssertionError("plan B3 query changed")
    return B3_SQL.replace(PLAN_SUMMARY, _csv_reader(summary))


def _list(keys):
    return "[" + ", ".join(f"'{k}'" for k in keys) + "]" if keys else "[]::VARCHAR[]"


def b5_sql(summary, b4_keys):
    """The B5 draw: the plan's B3 query is inlined as the b3_extended CTE."""
    indented = "\n".join("  " + ln for ln in b3_sql(summary).splitlines())
    return f"""WITH pool AS (
  SELECT patient_id, nct_id, rollup FROM {_csv_reader(summary)}
  WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
),
b3_first AS (SELECT unnest({_list(DEC3_KEYS)}) AS pair_key),
b3_extended AS (
{indented}
),
b4 AS (SELECT unnest({_list(b4_keys)}) AS pair_key),
flagged AS (
  SELECT patient_id, nct_id, rollup,
         left(patient_id, 8) || ':' || nct_id IN (SELECT pair_key FROM b3_first) AS in_b3_first,
         patient_id || ':' || nct_id IN (SELECT patient_id || ':' || nct_id FROM b3_extended) AS in_b3_extended,
         left(patient_id, 8) || ':' || nct_id IN (SELECT pair_key FROM b4) AS in_b4
  FROM pool
)
SELECT patient_id, nct_id FROM flagged
WHERE NOT in_b3_first AND NOT in_b3_extended AND NOT in_b4
ORDER BY md5('b5:' || patient_id || nct_id), patient_id, nct_id
LIMIT 10"""


FLAGGED_END = "\nSELECT patient_id, nct_id FROM flagged"


# ---------- drawing

def b4_keys(path):
    """left(patient_id, 8):nct_id of every numbered row of the B4 sheet."""
    rows = parse_b4_sheet(Path(path).read_text(encoding="utf-8"))
    if not rows:
        raise InputError(f"no pairs found in {rel(path)}")
    return [f"{p[:8]}:{t}" for _, p, t, _, _ in rows]


def check_short_ids(con, summary):
    """The 3 December and B4 lists name a patient by the first 8 characters of the id: they must be unique."""
    n, n8 = con.execute(f"SELECT count(DISTINCT patient_id), count(DISTINCT left(patient_id, 8)) "
                        f"FROM {_csv_reader(summary)}").fetchone()
    if n != n8:
        raise InputError(f"first 8 characters of patient_id are not unique in {rel(summary)} ({n} ids, {n8} short)")


def filter_counts(con, sql, summary):
    base = sql.split(FLAGGED_END)[0]
    total, by_rollup = con.execute(f"""
        SELECT count(*), count(*) FILTER (WHERE rollup NOT IN {ROLLUPS}) FROM {_csv_reader(summary)}""").fetchone()
    row = con.execute(base + """
        SELECT count(*),
               count(*) FILTER (WHERE in_b3_first),
               count(*) FILTER (WHERE in_b3_extended),
               count(*) FILTER (WHERE in_b4),
               count(*) FILTER (WHERE in_b3_extended AND NOT in_b3_first),
               count(*) FILTER (WHERE in_b4 AND NOT in_b3_first AND NOT in_b3_extended),
               count(*) FILTER (WHERE NOT in_b3_first AND NOT in_b3_extended AND NOT in_b4)
        FROM flagged""").fetchone()
    b3n = con.execute(f"SELECT count(*) FROM ({b3_sql(summary)})").fetchone()[0]
    keys = ("pool", "b3_first_in_pool", "b3_extended_in_pool", "b4_in_pool", "removed_b3_extended",
            "removed_b4", "eligible")
    out = {"summary_rows": total, "removed_rollup": by_rollup, **dict(zip(keys, row)), "b3_extended_drawn": b3n}
    out["removed_b3_first"] = out["b3_first_in_pool"]
    return out


def draw(con, sql):
    return [tuple(r) for r in con.execute(sql).fetchall()]


# ---------- patient and trial facts

def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def patient_facts(paths, pids):
    """patient_id -> {'age', 'sex', 'conditions': [(description, code, status)], 'labs': [(name, loinc, text)]}."""
    ref, wanted = paths["ref"], set(pids)
    people = {p["Id"]: p for p in _read_csv(paths["patients"]) if p["Id"] in wanted}
    mapped = set().union(*(m["codes"] for m in load_mapping(paths["cond_mapping"]).values()))
    conds = {}
    for c in _read_csv(paths["conditions"]):
        if c["PATIENT"] in wanted and c["CODE"] in mapped:
            d = conds.setdefault(c["PATIENT"], {}).setdefault(c["CODE"], {"desc": c["DESCRIPTION"], "active": False,
                                                                           "stop": ""})
            if not c.get("STOP"):
                d["active"] = True
            else:
                d["stop"] = max(d["stop"], c["STOP"][:10])
    labmap = {}
    for r in _read_csv(paths["lab_mapping"]):
        labmap.setdefault(r["loinc"].strip(), r["synthea_description"].strip())
    with open(paths["observations"], newline="", encoding="utf-8") as f:
        obs = lab_results((o for o in csv.DictReader(f) if o["PATIENT"] in wanted), set(labmap), ref)
    out = {}
    for pid in pids:
        p = people.get(pid)
        if p is None:
            raise InputError(f"patient {pid} not in {rel(paths['patients'])}")
        cl = sorted(((d["desc"], code, "active" if d["active"] else f"resolved {d['stop']}")
                     for code, d in conds.get(pid, {}).items()), key=lambda x: (x[0].lower(), x[1]))
        labs = []
        for loinc, (ts, values, unit) in sorted(obs.get(pid, {}).items(), key=lambda kv: labmap[kv[0]].lower()):
            vals = " / ".join(f"{v:g}" for v in values)
            labs.append((labmap[loinc], loinc, f"{vals} {unit} on {ts[:10]}".replace("  ", " ")))
        out[pid] = {"age": completed_units(date.fromisoformat(p["BIRTHDATE"][:10]), ref, "years"),
                    "sex": p["GENDER"], "conditions": cl, "labs": labs}
    return out


def criteria_text(con, path, ncts):
    """nct_id -> the raw_text lines in line order (the full criteria text as published)."""
    rows = con.execute(f"""
        SELECT nct_id, CAST(line_no AS INTEGER) AS ln, coalesce(raw_text, '') FROM {_reader(path)}
        WHERE nct_id IN (SELECT unnest({_list(sorted(ncts))})) ORDER BY nct_id, ln""").fetchall()
    out = {}
    for nct, _, text in rows:
        out.setdefault(nct, []).append(text)
    missing = sorted(set(ncts) - set(out))
    if missing:
        raise InputError(f"no criteria lines for {', '.join(missing)} in {rel(path)}")
    return out


# ---------- the sheet

def _cell(s):
    return " ".join(str(s if s is not None else "").split()).replace("|", "\\|")


def arm(k):
    return "text" if k <= TEXT_ARM_N else "Eligo"


def _filter_lines(c, summary_src, b4_src):
    return ["| step | pairs | source |", "|---|---|---|",
            f"| rows in match_summary.csv | {c['summary_rows']:,} | measured, {summary_src} |",
            f"| rollup not excluded, possible_needs_info or possible_match (removed) | {c['removed_rollup']:,} "
            f"| measured, {summary_src} |",
            f"| pool (the three rollups) | {c['pool']:,} | measured, {summary_src} |",
            f"| B3, 3 December: in the pool / removed | {c['b3_first_in_pool']:,} of {len(DEC3_KEYS)} / "
            f"{c['removed_b3_first']:,} | measured, the plan's 3 December list |",
            f"| B3 extended (the plan's B3 query, {c['b3_extended_drawn']:,} pairs drawn): in the pool / removed "
            f"| {c['b3_extended_in_pool']:,} / {c['removed_b3_extended']:,} | measured, {summary_src} |",
            f"| B4: in the pool / removed | {c['b4_in_pool']:,} / {c['removed_b4']:,} | measured, {b4_src} |",
            f"| eligible after the three filters | {c['eligible']:,} | measured |", "",
            "\"In the pool\" counts the pairs a filter covers on its own; \"removed\" counts what it removes after "
            "the filters above it.", ""]


def render_sheet(rows, facts, texts, counts, paths, today):
    summary_src, b4_src = f"`{rel(paths['summary'])}`", f"`{rel(paths['b4_sheet'])}`"
    shared = {r["patient_id"] for r in rows if arm(r["k"]) == "text"} & \
             {r["patient_id"] for r in rows if arm(r["k"]) == "Eligo"}
    shared_t = {r["nct_id"] for r in rows if arm(r["k"]) == "text"} & \
               {r["nct_id"] for r in rows if arm(r["k"]) == "Eligo"}
    L = ["# B5 timing sheet: screening with and without Eligo (Part 10, #124)", "",
         f"Drawn {today.isoformat()} by `src/eligo/eval_timing.py`, as fixed in `docs/evaluation_plan.md` section 11, "
         f"with section 14 item 6 (input: the current {summary_src}). The draw query is in "
         f"`{rel(paths['out_md'])}` once the sheet is filled. This file holds no Eligo output.", "",
         f"**Sample.** The first {SAMPLE_N} pairs in `md5('b5:' || patient_id || nct_id)` order, rollup excluded, "
         "possible_needs_info or possible_match, not in B3 or B4. Drawn: "
         f"{len(rows)} of {counts['eligible']:,} eligible.", ""]
    L += _filter_lines(counts, summary_src, b4_src)
    L += ["**How to fill it.**",
          f"- Do pairs 1 to {TEXT_ARM_N} first (text arm): decide from this file only, the patient facts and the "
          "trial's criteria text. Do not open the app, the API, the MCP tools or `reports/match_*.csv` for them.",
          f"- Then pairs {TEXT_ARM_N + 1} to {SAMPLE_N} (Eligo arm): the same facts, plus the app's Screen a patient "
          f"view (tab \"{APP_VIEW}\"): pick the patient by short id, then the trial.",
          "- minutes: from opening the pair to your decision, a number (decimals allowed).",
          "- my decision: excluded, needs information or possible match.",
          "- note: optional.",
          "- Once any cell is filled, a rerun keeps this file unchanged. When every row has minutes and a decision, "
          f"a rerun writes `{rel(paths['out_md'])}`.",
          f"- Patients in both arms: {len(shared)}; trials in both arms: {len(shared_t)}"
          + (f" ({', '.join(sorted(shared_t))})" if shared_t else "") + ".", "",
          "**Facts shown.** Age in completed years at " + paths["ref"].isoformat() + "; sex is Synthea `GENDER`. "
          "Mapped conditions: the patient's conditions whose SNOMED CT code is in `" + rel(paths["cond_mapping"])
          + "` (other conditions are not shown), active (no stop date) or resolved. Recent "
          "lab values: the most recent numeric result on or before the reference date for each LOINC in `"
          + rel(paths["lab_mapping"]) + "`. Criteria text: `raw_text` of `" + rel(paths["criteria"])
          + "` in line order.", "",
          "| " + " | ".join(TABLE_COLUMNS) + " |", "|" + "---|" * len(TABLE_COLUMNS)]
    for r in rows:
        L.append(f"| {r['k']} | {arm(r['k'])} | {r['patient']} | {r['nct_id']} |  |  |  |")
    L.append("")
    for r in rows:
        f = facts[r["patient_id"]]
        L += [f"## Pair {r['k']} ({arm(r['k'])} arm): patient {r['patient']}, {r['nct_id']}", ""]
        if arm(r["k"]) == "Eligo":
            L += [f"**Use the app's Screen a patient view** (tab \"{APP_VIEW}\"): patient `{r['patient']}`, "
                  f"trial {r['nct_id']}.", ""]
        L += [f"- Patient id: `{r['patient_id']}`", f"- Age: {f['age']}; sex: {f['sex']}",
              "- Mapped conditions:" + (" none" if not f["conditions"] else "")]
        L += [f"  - {_cell(d)} ({c}), {s}" for d, c, s in f["conditions"]]
        L.append("- Recent lab values:" + (" none" if not f["labs"] else ""))
        L += [f"  - {_cell(n)} ({lo}): {t}" for n, lo, t in f["labs"]]
        L += ["", f"### Criteria text of {r['nct_id']}", ""]
        L += texts[r["nct_id"]]
        L += ["", "---", ""]
    return "\n".join(L)


def parse_table(text):
    """-> list of dicts (k, arm, patient, trial, minutes, decision, note) from the sheet's pair table only."""
    head = "| " + " | ".join(TABLE_COLUMNS) + " |"
    lines = text.splitlines()
    try:
        i = lines.index(head)
    except ValueError:
        return []
    out = []
    for line in lines[i + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) != len(TABLE_COLUMNS) or not cells[0].isdigit():
            continue
        out.append({"k": int(cells[0]), "arm": cells[1], "patient": cells[2], "nct_id": cells[3],
                    "minutes": cells[4], "decision": cells[5], "note": cells[6]})
    return out


def filled_rows(text):
    return sum(1 for r in parse_table(text) if r["minutes"] or r["decision"] or r["note"])


def write_sheet(path, text):
    """Write the sheet unless the existing one has a filled cell. -> None if written, else a one-line message."""
    path = Path(path)
    if path.exists():
        n = filled_rows(path.read_text(encoding="utf-8"))
        if n:
            return f"kept {path.name}: {n} row(s) already filled; delete it to regenerate"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return None


def _minutes(s):
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v > 0 else None


def read_sheet(text, rows):
    """Check a sheet against the current draw. -> dict with status complete, incomplete or mismatch."""
    parsed = parse_table(text)
    expected = [(r["k"], r["patient"], r["nct_id"]) for r in rows]
    if [(p["k"], p["patient"], p["nct_id"]) for p in parsed] != expected:
        return {"status": "mismatch", "message": "the sheet's pairs differ from the current draw; no report written"}
    invalid, done = [], 0
    for p in parsed:
        bad = []
        if p["minutes"] and _minutes(p["minutes"]) is None:
            bad.append(f"minutes \"{p['minutes']}\" is not a positive number")
        if p["decision"] and p["decision"].lower() not in DECISIONS:
            bad.append(f"decision \"{p['decision']}\" is not excluded, needs information or possible match")
        if bad:
            invalid.append({"row": p["k"], "problems": bad})
        elif p["minutes"] and p["decision"]:
            done += 1
    status = "complete" if done == len(rows) and rows and not invalid else "incomplete"
    return {"status": status, "filled": done, "n": len(rows), "invalid": invalid, "rows": parsed}


# ---------- report

def provenance(paths):
    if paths["fixture"]:
        return "constructed fixture", []
    head, rows = git_info([paths["summary"], paths["b4_sheet"], paths["sheet"]])
    pmd5 = "unknown"
    dvc_file = REPO_ROOT / "data" / "patients.dvc"
    if dvc_file.exists():
        for line in dvc_file.read_text().splitlines():
            if line.strip().startswith("- md5:"):
                pmd5 = line.split(":", 1)[1].strip()
    return head, rows + [("data/patients (DVC, data/patients.dvc)", pmd5, "md5"),
                         ("data/flat (DVC, dvc.lock)", dvc_md5("data/flat"), "md5")]


def render_report(res, paths, today):
    s, rows = res["sheet_state"], res["sheet"]
    rollup = {(r["patient"], r["nct_id"]): r["rollup"] for r in rows}
    by_arm = {a: [_minutes(p["minutes"]) for p in s["rows"] if p["arm"] == a] for a in ("text", "Eligo")}
    differ = [p for p in s["rows"] if DECISIONS[p["decision"].lower()] != rollup[(p["patient"], p["nct_id"])]]
    summary_src = f"`{rel(paths['summary'])}`"
    L = ["# B5: screening time with and without Eligo (Part 10, #124)", "",
         f"Written {today.isoformat()} by `src/eligo/eval_timing.py` from the filled `{rel(paths['sheet'])}`, as "
         "fixed in `docs/evaluation_plan.md` section 11, with section 14 item 6 (the current match outputs). No LLM "
         "calls.", "",
         f"**No target:** {NO_TARGET}. The plan adds that the reader knows the system; this is not a study.", "",
         "## Result", "",
         "| arm | pairs | median minutes per pair | minutes |", "|---|---|---|---|"]
    for a, label in (("text", f"text (pairs 1 to {TEXT_ARM_N}, criteria text and patient facts)"),
                     ("Eligo", f"Eligo (pairs {TEXT_ARM_N + 1} to {SAMPLE_N}, plus the app's Screen a patient view)")):
        m = by_arm[a]
        L.append(f"| {label} | {len(m)} | {statistics.median(m):g} | {', '.join(f'{x:g}' for x in m)} |")
    L += ["", f"Measured: minutes and decisions from `{rel(paths['sheet'])}` (one reader, Pradyumna).", "",
          f"### Pairs where my decision differs from Eligo's rollup ({len(differ)} of {len(s['rows'])})", ""]
    if differ:
        L += ["| # | arm | patient | trial | my decision | Eligo rollup | note |", "|---|---|---|---|---|---|---|"]
        L += [f"| {p['k']} | {p['arm']} | {p['patient']} | {p['nct_id']} | {p['decision']} | "
              f"{rollup[(p['patient'], p['nct_id'])]} | {p['note']} |" for p in differ]
    else:
        L.append("None.")
    L += ["", "### All pairs (copied from the sheet)", "",
          "| # | arm | patient | trial | minutes | my decision | note |", "|---|---|---|---|---|---|---|"]
    L += [f"| {p['k']} | {p['arm']} | {p['patient']} | {p['nct_id']} | {p['minutes']} | {p['decision']} | "
          f"{p['note']} |" for p in s["rows"]]
    L += ["", "## Sample", ""] + _filter_lines(res["counts"], summary_src, f"`{rel(paths['b4_sheet'])}`")
    L += ["Draw query (DuckDB, repo root). The plan gives no B5 query; this one applies section 11's three "
          "conditions, with the plan's B3 query (section 8, verbatim) as the `b3_extended` CTE and the B4 pairs read "
          f"from `{rel(paths['b4_sheet'])}`:", "", "```sql", res["sql"], "```", ""]
    head, prov = provenance(paths)
    L += ["## Provenance", "", f"Git HEAD when written: {head}.", ""]
    if prov:
        L += ["| input | last commit or hash | state |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in prov]
        L.append("")
    return "\n".join(L)


def run(paths, today=None):
    """Draw, write or keep the sheet, report when filled. -> result dict (report markdown in res['report'])."""
    today = today or date.today()
    require_inputs(paths)
    con = duckdb.connect()
    check_short_ids(con, paths["summary"])
    keys = b4_keys(paths["b4_sheet"])
    sql = b5_sql(paths["summary"], keys)
    counts = filter_counts(con, sql, paths["summary"])
    sample = draw(con, sql)
    rollups = dict(((p, n), r) for p, n, r in con.execute(
        f"SELECT patient_id, nct_id, rollup FROM {_csv_reader(paths['summary'])}").fetchall())
    rows = [{"k": k, "patient_id": p, "patient": p[:8], "nct_id": n, "rollup": rollups[(p, n)]}
            for k, (p, n) in enumerate(sample, 1)]
    res = {"counts": counts, "sql": sql, "sheet": rows, "b4_keys": keys, "report": None}
    facts = patient_facts(paths, [r["patient_id"] for r in rows])
    texts = criteria_text(con, paths["criteria"], {r["nct_id"] for r in rows})
    res["sheet_message"] = write_sheet(paths["sheet"], render_sheet(rows, facts, texts, counts, paths, today))
    res["sheet_state"] = read_sheet(Path(paths["sheet"]).read_text(encoding="utf-8"), rows)
    if res["sheet_state"]["status"] == "complete":
        res["report"] = render_report(res, paths, today)
    return res


def main():
    args = parse_args()
    try:
        paths = fixture_paths() if args.fixture else real_paths(load_params())
        res = run(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    c, s = res["counts"], res["sheet_state"]
    print(f"pool {c['pool']:,}; removed: B3 3 December {c['removed_b3_first']}, B3 extended "
          f"{c['removed_b3_extended']}, B4 {c['removed_b4']}; eligible {c['eligible']:,}; drawn {len(res['sheet'])}")
    if res["sheet_message"]:
        print(res["sheet_message"])
    if s["status"] == "mismatch":
        print(s["message"])
        return 1
    if res["report"]:
        out = Path(paths["out_md"])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(res["report"], encoding="utf-8", newline="\n")
        print(f"wrote {rel(out)}")
    else:
        print(f"sheet {rel(paths['sheet'])}: {s['filled']} of {s['n']} rows filled; "
              f"{rel(paths['out_md'])} is written once every row has minutes and a decision")
        for i in s["invalid"]:
            print(f"  row {i['row']}: " + "; ".join(i["problems"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
