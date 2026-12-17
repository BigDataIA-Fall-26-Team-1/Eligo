"""Part 10 B4 (#123): the registry-only baseline, as fixed in docs/evaluation_plan.md section 9.

A pair is excluded by the registry when the patient's completed age at 2026-12-01 is below min_age_years or above
max_age_years, or the trial's sex is FEMALE or MALE and the patient is the other sex (trials.parquet). The plan's
query (PLAN_SQL, verbatim) draws the sample; its CTEs also give the counts:

    both exclude      Eligo rollup excluded and registry_excludes
    Eligo-only        Eligo rollup excluded and not registry_excludes
    registry-only     registry_excludes and Eligo rollup not excluded, broken down by the registry field that
                      excludes (min age, max age, sex) and Eligo rollup, with a check count: registry-only pairs
                      where Eligo does have a rule result (any outcome) for that field in match_results
    neither           the rest, so the four counts add up to the joined pairs

Inputs (decided 17 December 2026, option c): the sample, the score and the main counts come from the current
reports/match_summary.csv and reports/match_results.csv. The plan's original input, the frozen match_summary.csv of
commit 77c2b80 (#145 rerun), is read with `git show` and gives a second counts table with no sample.

The hand-check sheet reports/eval_baseline_check.md has one row per drawn pair: the patient's age and sex, every
failing rule (match_results outcome fail) with section, line, field, reason and source_span, the clean_text of its
line(s), and the empty columns "correct? (yes/no)" and "note". A sheet with any filled judgment is kept unchanged
(sex_disagreement.write_check); delete it to regenerate. When every row says yes or no and the rows equal the
current draw, a rerun scores it: k of n with a 95% Wilson interval, target at least 18 of 20 (met or missed). A
pair with several failing rules is correct only if every failing rule is right.

Writes reports/eval_baseline.md, reports/eval_baseline.json and the sheet (with --fixture: tests/fixtures/baseline/out/).
Read-only on every input. No LLM calls.

Usage (from the repo root):
    python src/eligo/eval_baseline.py            # real snapshot
    python src/eligo/eval_baseline.py --fixture  # constructed fixture in tests/fixtures/baseline/
"""

import csv
import json
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.eval_golden import InputError, dvc_md5, fmt, git_info, rel, verdict  # noqa: E402
from eligo.sex_disagreement import _CELL_SPLIT_RE, _ROW_RE, judged_rows, write_check  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "baseline"
FREEZE_COMMIT = "77c2b80"
INLINE_COHORT = ("NCT05651919", "NCT07702890")
TARGET_K, TARGET_N = 18, 20
SAMPLE_N = 20
CORRECT_B3 = ("the failing rule states what its line says, and the patient's record really fails that line.")
SEVERAL_RULES = "A pair with several failing rules is correct only if every failing rule is right."
YES_NO = ("yes", "no")

# docs/evaluation_plan.md section 9, verbatim (tests check that it still appears there unchanged)
PLAN_SQL = """WITH p AS (
  SELECT Id AS patient_id, GENDER AS gender,
         date_sub('year', CAST(BIRTHDATE AS DATE), DATE '2026-12-01') AS age_years
  FROM read_csv('data/patients/csv/patients.csv', all_varchar = true)
  WHERE DEATHDATE IS NULL OR DEATHDATE = ''
),
t AS (
  SELECT nct_id, sex, min_age_years, max_age_years
  FROM read_parquet('data/flat/20261201T0531Z/trials.parquet')
),
pairs AS (
  SELECT s.patient_id, s.nct_id, s.rollup,
         coalesce(p.age_years < t.min_age_years, false)
      OR coalesce(p.age_years > t.max_age_years, false)
      OR (t.sex = 'FEMALE' AND p.gender = 'M')
      OR (t.sex = 'MALE' AND p.gender = 'F') AS registry_excludes
  FROM read_csv('reports/match_summary.csv', all_varchar = true) s
  JOIN p USING (patient_id) JOIN t USING (nct_id)
)
SELECT patient_id, nct_id FROM pairs
WHERE rollup = 'excluded' AND NOT registry_excludes
  AND nct_id NOT IN ('NCT05651919', 'NCT07702890')
ORDER BY md5('b4:' || patient_id || nct_id), patient_id, nct_id
LIMIT 20"""
PLAN_PATIENTS = "read_csv('data/patients/csv/patients.csv', all_varchar = true)"
PLAN_TRIALS = "read_parquet('data/flat/20261201T0531Z/trials.parquet')"
PLAN_SUMMARY = "read_csv('reports/match_summary.csv', all_varchar = true)"
CTE_END = "\nSELECT patient_id, nct_id FROM pairs"
SHEET_COLUMNS = ("#", "patient", "age", "sex", "trial",
                 "failing rule(s): section, line, field, reason, source_span", "clean_text of the line(s)",
                 "correct? (yes/no)", "note")


# ---------- paths

def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    out = root / "out"
    return {"patients": root / "patients.csv", "trials": root / "trials.csv",
            "criteria": root / "criteria_lines.csv", "summary": root / "match_summary.csv",
            "results": root / "match_results.csv", "freeze": root / "match_summary_freeze.csv",
            "out_md": out / "eval_baseline.md", "out_json": out / "eval_baseline.json",
            "sheet": out / "eval_baseline_check.md", "fixture": True}


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    manifest = reports / "manifest.json"
    if not manifest.exists():
        raise InputError(f"missing {manifest}; run from a checkout with the reports committed")
    snapshot = json.loads(manifest.read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot
    return {"patients": REPO_ROOT / "data" / "patients" / "csv" / "patients.csv",
            "trials": flat / "trials.parquet", "criteria": flat / "criteria_lines.parquet",
            "summary": reports / "match_summary.csv", "results": reports / "match_results.csv",
            "freeze": (FREEZE_COMMIT, "reports/match_summary.csv"),
            "out_md": reports / "eval_baseline.md", "out_json": reports / "eval_baseline.json",
            "sheet": reports / "eval_baseline_check.md", "fixture": False}


def _reader(path):
    p = Path(path).as_posix()
    if p.endswith(".parquet"):
        return f"read_parquet('{p}')"
    return f"read_csv('{p}', header = true)"


def _csv_reader(path):
    return f"read_csv('{Path(path).as_posix()}', all_varchar = true)"


def plan_sql(patients, trials, summary):
    """PLAN_SQL with the three input readers pointed at the given files (identical text on the real paths)."""
    sql = PLAN_SQL
    for old, new in ((PLAN_PATIENTS, _csv_reader(patients)), (PLAN_TRIALS, _reader(trials)),
                     (PLAN_SUMMARY, _csv_reader(summary))):
        if old not in sql:
            raise AssertionError(f"plan query changed: {old}")
        sql = sql.replace(old, new)
    return sql


def cte(sql):
    return sql.split(CTE_END)[0]


def require_inputs(paths):
    missing = [rel(paths[k]) for k in ("patients", "trials", "criteria", "summary", "results")
               if not Path(paths[k]).exists()]
    if isinstance(paths["freeze"], Path) and not paths["freeze"].exists():
        missing.append(rel(paths["freeze"]))
    if missing:
        raise InputError("missing input(s): " + ", ".join(missing))


def freeze_file(spec, tmpdir):
    """The plan's original match_summary.csv: a Path (fixture) or (commit, path) read with git show."""
    if isinstance(spec, Path):
        return spec
    commit, path = spec
    try:
        text = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=REPO_ROOT, capture_output=True, text=True,
                              check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        raise InputError(f"cannot read {commit}:{path} with git show ({e})")
    out = Path(tmpdir) / "match_summary_freeze.csv"
    out.write_text(text, encoding="utf-8")
    return out


# ---------- measuring

def check_registry_fields(con, trials, summary):
    """Stop if a matched trial has an empty max_age_years that is not max_age_unbounded (or the reverse):
    the plan's coalesce reads an empty bound as no limit."""
    rows = con.execute(f"""
        SELECT nct_id, max_age_years, max_age_unbounded FROM {_reader(trials)}
        WHERE nct_id IN (SELECT DISTINCT nct_id FROM {_csv_reader(summary)})
          AND ((max_age_years IS NULL) <> coalesce(max_age_unbounded, false))
        ORDER BY nct_id""").fetchall()
    if rows:
        raise InputError("registry max age empty but not unbounded (or the reverse): "
                         + ", ".join(f"{r[0]} ({r[1]}, {r[2]})" for r in rows))


def counts(con, sql, summary):
    """Both, Eligo-only, registry-only and neither, from the plan's CTEs on one match_summary file."""
    base = cte(sql)
    row = con.execute(base + f"""
        SELECT (SELECT count(*) FROM {_csv_reader(summary)}), count(*), count(DISTINCT patient_id),
               count(DISTINCT nct_id),
               count(*) FILTER (WHERE rollup = 'excluded' AND registry_excludes),
               count(*) FILTER (WHERE rollup = 'excluded' AND NOT registry_excludes),
               count(*) FILTER (WHERE rollup <> 'excluded' AND registry_excludes),
               count(*) FILTER (WHERE rollup <> 'excluded' AND NOT registry_excludes)
        FROM pairs""").fetchone()
    keys = ("summary_rows", "joined_pairs", "patients", "trials", "both", "eligo_only", "registry_only", "neither")
    out = dict(zip(keys, row))
    removed = con.execute(base + f"""
        SELECT nct_id, count(*) FROM pairs
        WHERE rollup = 'excluded' AND NOT registry_excludes AND nct_id IN {INLINE_COHORT}
        GROUP BY nct_id ORDER BY nct_id""").fetchall()
    out["inline_removed"] = {n: c for n, c in removed}
    out["eligo_only_after_filter"] = out["eligo_only"] - sum(out["inline_removed"].values())
    return out


def registry_only_breakdown(con, sql, paths):
    """Registry-only pairs by the registry field(s) that exclude and the Eligo rollup, with the check count."""
    base = cte(sql)
    rows = con.execute(base + f""",
        reg AS (
          SELECT s.patient_id, s.nct_id, s.rollup,
                 coalesce(p.age_years < t.min_age_years, false) AS by_min,
                 coalesce(p.age_years > t.max_age_years, false) AS by_max,
                 (t.sex = 'FEMALE' AND p.gender = 'M') OR (t.sex = 'MALE' AND p.gender = 'F') AS by_sex
          FROM pairs s JOIN p USING (patient_id) JOIN t USING (nct_id)
          WHERE s.registry_excludes AND s.rollup <> 'excluded'
        ),
        res AS (
          SELECT patient_id, nct_id, bool_or(field = 'age') AS has_age, bool_or(field = 'sex') AS has_sex
          FROM {_csv_reader(paths['results'])} GROUP BY patient_id, nct_id
        )
        SELECT by_min, by_max, by_sex, rollup, count(*),
               count(*) FILTER (WHERE ((by_min OR by_max) AND coalesce(has_age, false))
                                   OR (by_sex AND coalesce(has_sex, false)))
        FROM reg LEFT JOIN res USING (patient_id, nct_id)
        GROUP BY ALL ORDER BY count(*) DESC, by_min, by_max, by_sex, rollup""").fetchall()
    out = []
    for by_min, by_max, by_sex, rollup, n, with_rule in rows:
        names = [nm for nm, b in (("min age", by_min), ("max age", by_max), ("sex", by_sex)) if b]
        out.append({"registry_field": " and ".join(names), "rollup": rollup, "pairs": n,
                    "eligo_has_rule_for_field": with_rule})
    return out


def draw(con, sql):
    return [tuple(r) for r in con.execute(sql).fetchall()]


def sheet_rows(con, sql, sample, paths):
    """One dict per drawn pair, in draw order, with the patient's facts, failing rules and line texts."""
    if not sample:
        return []
    con.execute("CREATE OR REPLACE TEMP TABLE drawn(k INTEGER, patient_id VARCHAR, nct_id VARCHAR)")
    con.executemany("INSERT INTO drawn VALUES (?, ?, ?)", [(i, p, n) for i, (p, n) in enumerate(sample, 1)])
    facts = {r[0]: (r[1], r[2]) for r in con.execute(cte(sql) + """
        SELECT patient_id, age_years, gender FROM p WHERE patient_id IN (SELECT patient_id FROM drawn)""").fetchall()}
    fails = con.execute(f"""
        SELECT d.k, CAST(m.line_no AS INTEGER) AS line_no, CAST(m.rule_index AS INTEGER) AS rule_index, m.field,
               m.reason, m.source_span, c.section, c.clean_text
        FROM drawn d
        JOIN {_csv_reader(paths['results'])} m ON m.patient_id = d.patient_id AND m.nct_id = d.nct_id
        LEFT JOIN {_reader(paths['criteria'])} c
          ON c.nct_id = m.nct_id AND CAST(c.line_no AS INTEGER) = CAST(m.line_no AS INTEGER)
        WHERE m.outcome = 'fail'
        ORDER BY d.k, line_no, rule_index""").fetchall()
    by_k = {}
    for k, line_no, _, fld, reason, span, section, text in fails:
        by_k.setdefault(k, []).append({"line_no": line_no, "field": fld, "reason": reason, "source_span": span,
                                       "section": section, "clean_text": text})
    short = {p[:8] for p, _ in sample}
    use_short = len(short) == len({p for p, _ in sample}) and _short_ids_unique(con, sql)
    out = []
    for k, (pid, nct) in enumerate(sample, 1):
        age, sex = facts.get(pid, (None, None))
        out.append({"k": k, "patient_id": pid, "patient": pid[:8] if use_short else pid, "nct_id": nct,
                    "age": age, "sex": sex, "failing": by_k.get(k, [])})
    return out


def _short_ids_unique(con, sql):
    n, n8 = con.execute(cte(sql) + "SELECT count(DISTINCT patient_id), count(DISTINCT left(patient_id, 8)) FROM p"
                        ).fetchone()
    return n == n8


# ---------- the sheet

def _cell(s):
    return " ".join(str(s if s is not None else "").split()).replace("|", "\\|")


def render_sheet(rows, n_available, paths, today):
    L = ["# B4 hand check: Eligo-only exclusions (Part 10, #123)", "",
         f"Drawn {today.isoformat()} by `src/eligo/eval_baseline.py` with the query in "
         "`docs/evaluation_plan.md` section 9 (copied in `reports/eval_baseline.md`).",
         f"{len(rows)} of {n_available:,} Eligo-only exclusions after the inline-cohort filter (measured, "
         f"`{rel(paths['summary'])}`).", "",
         "- Pairs: rollup `excluded` in `" + rel(paths["summary"]) + "` that the registry fields do not exclude.",
         "- Failing rules: outcome `fail` in `" + rel(paths["results"]) + "`; section and `clean_text` from `"
         + rel(paths["criteria"]) + "`.",
         "- Age: completed years at 2026-12-01; sex: Synthea `GENDER`.",
         "- \"Not in record\" counts as absent (Synthea records are complete for the conditions it models).", "",
         f"**Correct** (plan section 9, \"as for B3 excluded\"): {CORRECT_B3}", "",
         f"**{SEVERAL_RULES}**", "",
         "Fill `correct? (yes/no)` with yes or no for every row; `note` is optional. Once any cell is filled, a "
         "rerun keeps this file unchanged and scores it when every row is judged.", "",
         "| " + " | ".join(SHEET_COLUMNS) + " |", "|" + "---|" * len(SHEET_COLUMNS)]
    for r in rows:
        rules = "<br>".join(
            _cell(f"{f['section']}, line {f['line_no']}, {f['field']}: {f['reason']}; span \"{f['source_span']}\"")
            for f in r["failing"]) or "(no failing rule found)"
        seen, lines = set(), []
        for f in r["failing"]:
            if f["line_no"] not in seen:
                seen.add(f["line_no"])
                lines.append(_cell(f"line {f['line_no']}: {f['clean_text']}"))
        cells = [str(r["k"]), r["patient"], "" if r["age"] is None else str(r["age"]), r["sex"] or "",
                 r["nct_id"], rules, "<br>".join(lines), "", ""]
        L.append("| " + " | ".join(cells) + " |")
    L.append("")
    return "\n".join(L)


def parse_sheet(text):
    """-> list of (k, patient, trial, correct, note) from the numbered rows of a check sheet."""
    out = []
    for line in text.splitlines():
        if _ROW_RE.match(line):
            cells = [c.strip() for c in _CELL_SPLIT_RE.split(line.strip())[1:-1]]
            out.append((int(cells[0]), cells[1], cells[4], cells[-2], cells[-1]))
    return out


def score_sheet(text, rows):
    """Score a sheet against the current draw. -> dict with status scored, not_scored or mismatch."""
    parsed = parse_sheet(text)
    expected = [(r["k"], r["patient"], r["nct_id"]) for r in rows]
    if [(k, p, t) for k, p, t, _, _ in parsed] != expected:
        return {"status": "mismatch", "judged": judged_rows(text), "n": len(rows),
                "message": "the sheet's pairs differ from the current draw; it was not scored"}
    invalid = [(k, c) for k, _, _, c, _ in parsed if c and c.lower() not in YES_NO]
    filled = [c.lower() for _, _, _, c, _ in parsed if c.lower() in YES_NO]
    res = {"n": len(rows), "judged": len(filled), "invalid": [{"row": k, "value": c} for k, c in invalid]}
    if invalid or len(filled) < len(rows) or not rows:
        return {**res, "status": "not_scored"}
    k = filled.count("yes")
    return {**res, "status": "scored", "correct": k, "proportion": fmt(k, len(rows)),
            "verdict": verdict(k, len(rows), TARGET_K / TARGET_N),
            "rows": [{"row": kk, "patient": p, "nct_id": t, "correct": c.lower(), "note": nt}
                     for kk, p, t, c, nt in parsed]}


# ---------- report

def provenance(paths):
    if paths["fixture"]:
        return "constructed fixture", []
    head, rows = git_info([paths["summary"], paths["results"]])
    pmd5 = "unknown"
    dvc_file = REPO_ROOT / "data" / "patients.dvc"
    if dvc_file.exists():
        for line in dvc_file.read_text().splitlines():
            if line.strip().startswith("- md5:"):
                pmd5 = line.split(":", 1)[1].strip()
    return head, rows + [("data/patients (DVC, data/patients.dvc)", pmd5, "md5"),
                         ("data/flat (DVC, dvc.lock)", dvc_md5("data/flat"), "md5")]


def _counts_table(c, src):
    total = c["both"] + c["eligo_only"] + c["registry_only"] + c["neither"]
    L = ["| count | pairs | source |", "|---|---|---|",
         f"| rows in match_summary.csv | {c['summary_rows']:,} | measured, {src} |",
         f"| pairs joined to a living patient and a trial (the plan's query) | {c['joined_pairs']:,} "
         f"({c['patients']:,} patients x {c['trials']:,} trials) | measured, {src} |",
         f"| both exclude | {c['both']:,} | measured, {src} |",
         f"| Eligo-only exclusions | {c['eligo_only']:,} | measured, {src} |",
         f"| Eligo-only exclusions after the inline-cohort filter | {c['eligo_only_after_filter']:,} "
         f"| measured, {src} |",
         f"| registry-only exclusions | {c['registry_only']:,} | measured, {src} |",
         f"| neither excludes | {c['neither']:,} | measured, {src} |", ""]
    removed = ", ".join(f"{n} {k:,}" for n, k in c["inline_removed"].items()) or "none"
    L.append(f"The inline-cohort filter ({', '.join(INLINE_COHORT)}) removes "
             f"{sum(c['inline_removed'].values()):,} Eligo-only pairs ({removed}).")
    check = "the joined pairs" if total == c["joined_pairs"] else f"NOT the joined pairs ({c['joined_pairs']:,})"
    L.append(f"Both + Eligo-only + registry-only + neither = {total:,}, equal to {check}.")
    if c["summary_rows"] != c["joined_pairs"]:
        L.append(f"{c['summary_rows'] - c['joined_pairs']:,} match_summary rows did not join (patient not living "
                 "in patients.csv, or trial not in trials).")
    L.append("")
    return L


def render(res, paths, sql, today):
    src = f"`{rel(paths['summary'])}`"
    freeze_src = (f"`{rel(paths['freeze'])}`" if isinstance(paths["freeze"], Path)
                  else f"`git show {paths['freeze'][0]}:{paths['freeze'][1]}`")
    head, prov = provenance(paths)
    L = ["# B4: registry-only baseline (Part 10, #123)", "",
         f"Measured {today.isoformat()} by `src/eligo/eval_baseline.py`, as fixed in `docs/evaluation_plan.md` "
         "section 9. No LLM calls.", "",
         "**Question (plan).** The registry already gives minimum age, maximum age and sex. Which exclusions does "
         "Eligo add beyond those, and are they right?", "",
         "**Baseline (plan).** A pair is excluded by the registry when the patient's completed age at 2026-12-01 "
         "is below `min_age_years` or above `max_age_years`, or the trial's sex is FEMALE or MALE and the patient "
         "is the other sex.", "",
         "**Inputs.** The sample, the score and the main counts use the current match outputs ("
         + ("constructed fixture" if paths["fixture"] else
            f"{res['counts']['patients']:,} living patients, lab matching #116, the #145 sex and pregnancy fixes, "
            "the #142 mapping")
         + f"). The plan named the frozen match_summary.csv of commit {FREEZE_COMMIT}; its counts are a second "
         "table, with no sample.", "",
         "## Result", ""]
    s = res["score"]
    if s["status"] == "scored":
        L.append(f"**{s['proportion']} Eligo-only exclusions correct. Target at least {TARGET_K} of {TARGET_N}: "
                 f"{s['verdict']}.** (measured, `{rel(paths['sheet'])}`)")
    elif s["status"] == "mismatch":
        L.append(f"**Not scored:** {s['message']} (`{rel(paths['sheet'])}`).")
    else:
        L.append(f"**Not scored yet:** {s['judged']} of {s['n']} rows judged in `{rel(paths['sheet'])}`. "
                 f"Target at least {TARGET_K} of {TARGET_N} Eligo-only exclusions correct (target).")
        for i in s.get("invalid", []):
            L.append(f"- row {i['row']}: \"{i['value']}\" is not yes or no")
    L += ["", f"## Counts on the current input ({src})", ""] + _counts_table(res["counts"], src)
    L += ["### Registry-only exclusions by the registry field that excludes", "",
          "| registry field | Eligo rollup | pairs | of which Eligo has a rule result for that field |",
          "|---|---|---|---|"]
    for b in res["registry_only"]:
        L.append(f"| {b['registry_field']} | {b['rollup']} | {b['pairs']:,} | {b['eligo_has_rule_for_field']:,} |")
    with_rule = sum(b["eligo_has_rule_for_field"] for b in res["registry_only"])
    L += ["", f"Registry-only pairs where Eligo has an age rule result (min or max age) or a sex rule result (sex) "
          f"in `{rel(paths['results'])}`: {with_rule:,} of {res['counts']['registry_only']:,} (measured). The "
          "plan describes registry-only exclusions as pairs \"where Eligo lacks an age or sex rule\".", ""]
    L += [f"## Counts on the plan's original input ({freeze_src}, no sample)", ""]
    L += _counts_table(res["freeze_counts"], freeze_src)
    L += ["## Sample", "",
          f"The first {SAMPLE_N} Eligo-only exclusions in md5 order, the two inline-cohort trials left out. Drawn: "
          f"{len(res['sample'])} of {res['counts']['eligo_only_after_filter']:,} (measured, {src}).", "",
          f"**Correct** (as for B3 excluded): {CORRECT_B3} {SEVERAL_RULES}", "",
          "Selection query (DuckDB, repo root; `docs/evaluation_plan.md` section 9, verbatim):", "", "```sql",
          PLAN_SQL, "```", ""]
    L += ["| # | patient | trial |", "|---|---|---|"]
    for r in res["sheet"]:
        L.append(f"| {r['k']} | {r['patient']} | {r['nct_id']} |")
    L.append("")
    if s["status"] == "scored":
        L += ["### Judged rows (copied from the sheet)", "", "| # | patient | trial | correct | note |",
              "|---|---|---|---|---|"]
        for r in s["rows"]:
            L.append(f"| {r['row']} | {r['patient']} | {r['nct_id']} | {r['correct']} | {r['note']} |")
        L.append("")
    L += ["## Provenance", "", f"Git HEAD when measured: {head}.", ""]
    if prov:
        L += ["| input | last commit or hash | state |", "|---|---|---|"]
        L += [f"| {a} | {b} | {c} |" for a, b, c in prov]
        L.append("")
    if res.get("sheet_message"):
        L += [res["sheet_message"], ""]
    return "\n".join(L)


def run(paths, today=None):
    """Measure, write or keep the sheet, score it. -> (result dict, report markdown)."""
    today = today or date.today()
    require_inputs(paths)
    con = duckdb.connect()
    sql = plan_sql(paths["patients"], paths["trials"], paths["summary"])
    check_registry_fields(con, paths["trials"], paths["summary"])
    with tempfile.TemporaryDirectory() as tmp:
        freeze = freeze_file(paths["freeze"], tmp)
        check_registry_fields(con, paths["trials"], freeze)
        freeze_counts = counts(con, plan_sql(paths["patients"], paths["trials"], freeze), freeze)
    res = {"counts": counts(con, sql, paths["summary"]), "freeze_counts": freeze_counts,
           "registry_only": registry_only_breakdown(con, sql, paths)}
    sample = draw(con, sql)
    rows = sheet_rows(con, sql, sample, paths)
    res["sample"] = [{"k": i, "patient_id": p, "nct_id": n} for i, (p, n) in enumerate(sample, 1)]
    res["sheet"] = rows
    sheet = Path(paths["sheet"])
    sheet.parent.mkdir(parents=True, exist_ok=True)
    res["sheet_message"] = write_check(sheet, render_sheet(rows, res["counts"]["eligo_only_after_filter"],
                                                           paths, today))
    res["score"] = score_sheet(sheet.read_text(encoding="utf-8"), rows)
    return res, render(res, paths, sql, today)


def write_outputs(paths, res, md):
    out = Path(paths["out_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")
    data = {k: v for k, v in res.items() if k != "sheet_message"}
    data["target"] = f"at least {TARGET_K} of {TARGET_N} Eligo-only exclusions correct"
    data["freeze_input"] = (rel(paths["freeze"]) if isinstance(paths["freeze"], Path)
                            else f"git show {paths['freeze'][0]}:{paths['freeze'][1]}")
    Path(paths["out_json"]).write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")


def main():
    args = parse_args()
    try:
        paths = fixture_paths() if args.fixture else real_paths(load_params())
        res, md = run(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    write_outputs(paths, res, md)
    if res["sheet_message"]:
        print(res["sheet_message"])
    c, s = res["counts"], res["score"]
    print(f"both {c['both']:,}, Eligo-only {c['eligo_only']:,} ({c['eligo_only_after_filter']:,} after the filter), "
          f"registry-only {c['registry_only']:,}; sample {len(res['sample'])}; sheet {s['status']} "
          f"({s.get('judged', 0)} of {s['n']} judged)")
    print(f"wrote {rel(paths['out_md'])}, {rel(paths['out_json'])} and {rel(paths['sheet'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
