"""Part 10: build the B1 labelling sheets (docs/evaluation_plan.md, sections 4 and 4a).

Two sheets, each drawn by md5 order with the SQL below (the only copy; the plan quotes it and
tests/test_golden_sheet.py checks the plan still matches):

    reports/golden_sheet.csv            B1: 120 lines that went to the LLM, 30 from the 30-trial sample and 90
                                        from the wide sample without the 30 diabetes trials; first 10 + first 30
                                        marked as the B2 overlap. No AI output in it: no category, cache key,
                                        rule, span or confidence. Four empty columns for the labeller.
    reports/golden_precision_sheet.csv  B1-P: 60 wide-sample lines with category 'rule', not in the B1 sheet,
                                        one row per rule-category AI rule on them. Shows the AI rule on purpose
                                        (the judge checks it); three empty columns for the judge.

The B1-P sheet reads the B1 sheet, so B1 is built first. Read-only on every other input.

Usage (from the repo root, real snapshot only):
    python src/eligo/golden_sheet.py              # writes both sheets
    python src/eligo/golden_sheet.py --print-sql  # prints both queries with repo-relative paths
"""

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

B1_DIABETES, B1_WIDE, B1_OVERLAP_DIABETES, B1_OVERLAP_WIDE = 30, 90, 10, 30
B1P_LINES = 60

B1_SQL = """WITH llm AS (
  SELECT nct_id, CAST(line_no AS INTEGER) AS line_no, 'diabetes30' AS sample
  FROM read_csv('{reports}/coverage.csv', all_varchar = true)
  WHERE category IN ('rule', 'low_confidence', 'not_recorded')
     OR category LIKE 'decline:%' OR category LIKE 'schema_refused:%'
  UNION ALL
  SELECT nct_id, CAST(line_no AS INTEGER), 'wide'
  FROM read_csv('{reports}/coverage_wide.csv', all_varchar = true)
  WHERE (category IN ('rule', 'low_confidence', 'not_recorded')
     OR category LIKE 'decline:%' OR category LIKE 'schema_refused:%')
    AND nct_id NOT IN (SELECT nct_id FROM read_csv('{reports}/coverage.csv', all_varchar = true))
),
ranked AS (
  SELECT *, row_number() OVER (
    PARTITION BY sample
    ORDER BY md5(nct_id || ':' || CAST(line_no AS VARCHAR)), nct_id, line_no) AS draw_rank
  FROM llm
),
picked AS (
  SELECT * FROM ranked
  WHERE (sample = 'diabetes30' AND draw_rank <= 30) OR (sample = 'wide' AND draw_rank <= 90)
)
SELECT p.sample, p.draw_rank,
       CASE WHEN (p.sample = 'diabetes30' AND p.draw_rank <= 10)
              OR (p.sample = 'wide' AND p.draw_rank <= 30) THEN 'yes' ELSE 'no' END AS overlap,
       p.nct_id, p.line_no, c.section, c.section_qualifier, c.depth,
       CASE WHEN c.depth = 1 THEN par.clean_text END AS parent_text,
       c.clean_text
FROM picked p
JOIN read_parquet('{flat}/criteria_lines.parquet') c
  ON c.nct_id = p.nct_id AND c.line_no = p.line_no
LEFT JOIN read_parquet('{flat}/criteria_lines.parquet') par
  ON par.nct_id = c.nct_id AND par.line_no = c.parent_line_no
ORDER BY p.sample = 'wide', p.draw_rank"""

B1P_SQL = """WITH cand AS (
  SELECT nct_id, CAST(line_no AS INTEGER) AS line_no
  FROM read_csv('{reports}/coverage_wide.csv', all_varchar = true)
  WHERE category = 'rule'
    AND nct_id || ':' || line_no NOT IN (
      SELECT nct_id || ':' || line_no FROM read_csv('{reports}/golden_sheet.csv', all_varchar = true))
),
picked AS (
  SELECT *, row_number() OVER (
    ORDER BY md5('b1p:' || nct_id || ':' || CAST(line_no AS VARCHAR)), nct_id, line_no) AS draw_rank
  FROM cand
  QUALIFY draw_rank <= 60
)
SELECT p.draw_rank, p.nct_id, p.line_no, r.rule_index, c.section,
       CASE WHEN c.depth = 1 THEN par.clean_text END AS parent_text,
       c.clean_text, r.field, r.op, r.value_number, r.value_text, r.unit, r.item, r.window, r.source_span
FROM picked p
JOIN read_parquet('{flat}/criteria_lines.parquet') c
  ON c.nct_id = p.nct_id AND c.line_no = p.line_no
LEFT JOIN read_parquet('{flat}/criteria_lines.parquet') par
  ON par.nct_id = c.nct_id AND par.line_no = c.parent_line_no
JOIN read_parquet('{rules_wide}/rules.parquet') r
  ON r.nct_id = p.nct_id AND r.line_no = p.line_no AND r.line_category = 'rule'
ORDER BY p.draw_rank, r.rule_index"""

B1_QUERY_COLUMNS = ["sample", "draw_rank", "overlap", "nct_id", "line_no", "section", "section_qualifier",
                    "depth", "parent_text", "clean_text"]
B1_COLUMNS = ["sheet_id"] + B1_QUERY_COLUMNS + ["labeller", "rules", "decline_reason", "note"]
B1P_COLUMNS = ["sheet_id", "draw_rank", "nct_id", "line_no", "rule_index", "section", "parent_text", "clean_text",
               "field", "op", "value", "unit", "item", "window", "source_span", "judge", "correct", "note"]


def render_sql(template, snapshot_id, root=""):
    """The query with paths filled in: repo-relative when root is "" (as quoted in the plan), else under root."""
    pre = f"{root}/" if root else ""
    return template.format(reports=f"{pre}reports", flat=f"{pre}data/flat/{snapshot_id}",
                           rules_wide=f"{pre}data/rules_wide/{snapshot_id}")


def number_text(x):
    """18.0 -> '18', 7.5 -> '7.5', None -> ''."""
    if x is None:
        return ""
    return str(int(x)) if float(x).is_integer() else repr(float(x))


def golden_rows(records):
    """records: tuples in B1_QUERY_COLUMNS order -> sheet rows: G001..., None as '', four empty label columns."""
    return [[f"G{i:03d}", *("" if v is None else v for v in rec), "", "", "", ""]
            for i, rec in enumerate(records, 1)]


def precision_rows(records):
    """records: dicts from B1P_SQL -> sheet rows in B1P_COLUMNS order, P001..., one per AI rule.
    value is the number when the rule has one, else the text term."""
    out = []
    for i, r in enumerate(records, 1):
        value = number_text(r["value_number"]) if r["value_number"] is not None else (r["value_text"] or "")
        out.append([f"P{i:03d}", r["draw_rank"], r["nct_id"], r["line_no"], r["rule_index"], r["section"] or "",
                    r["parent_text"] or "", r["clean_text"] or "", r["field"], r["op"], value, r["unit"] or "",
                    r["item"] or "", number_text(r["window"]), r["source_span"] or "", "", "", ""])
    return out


def _write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    args = parse_args(lambda ap: ap.add_argument("--print-sql", action="store_true",
                                                 help="print both queries with repo-relative paths and stop"))
    params = load_params(fixture=args.fixture)
    if params["data"]["use_fixture"]:
        sys.exit("golden_sheet runs on the real snapshot only")
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    if args.print_sql:
        print(render_sql(B1_SQL, snapshot_id) + "\n\n" + render_sql(B1P_SQL, snapshot_id))
        return
    import duckdb
    root = REPO_ROOT.as_posix()
    b1 = duckdb.connect().execute(render_sql(B1_SQL, snapshot_id, root)).fetchall()
    if len(b1) != B1_DIABETES + B1_WIDE:
        sys.exit(f"B1 draw returned {len(b1)} lines, expected {B1_DIABETES + B1_WIDE}")
    _write(reports / "golden_sheet.csv", B1_COLUMNS, golden_rows(b1))

    cur = duckdb.connect().execute(render_sql(B1P_SQL, snapshot_id, root))
    cols = [d[0] for d in cur.description]
    b1p = [dict(zip(cols, r)) for r in cur.fetchall()]
    lines = {(r["nct_id"], r["line_no"]) for r in b1p}
    if len(lines) != B1P_LINES:
        sys.exit(f"B1-P draw has rules on {len(lines)} lines, expected {B1P_LINES}")
    _write(reports / "golden_precision_sheet.csv", B1P_COLUMNS, precision_rows(b1p))
    print(json.dumps({"b1_lines": len(b1), "b1p_lines": len(lines), "b1p_rules": len(b1p)}))


if __name__ == "__main__":
    main()
