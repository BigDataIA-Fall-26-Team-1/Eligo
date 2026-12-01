"""Part 2: audit the flattened tables with DuckDB.

Reads data/flat/<snapshot_id>/*.parquet, reports/manifest.json and
reports/flatten_stats.json, then writes reports/audit_flatten.json and
reports/audit_flatten.md. Exits with code 1 if any check fails.

Usage (from the repo root):
    python src/eligo/audit_flatten.py
"""

import json
import sys
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.flatten import schemas  # noqa: E402
from eligo.config import load_params, parse_args  # noqa: E402

TABLES = ["trials", "conditions", "mesh", "criteria_lines", "sites"]
MODULES_READ = {"identificationModule", "statusModule", "designModule", "eligibilityModule",
                "conditionsModule", "contactsLocationsModule"}


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    reports = REPO_ROOT / params["paths"]["reports"]
    manifest = json.loads((reports / "manifest.json").read_text())
    stats = json.loads((reports / "flatten_stats.json").read_text())
    snap = manifest["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snap

    con = duckdb.connect()
    for t in TABLES:
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{flat / (t + '.parquet')}')")

    def one(sql):
        return con.execute(sql).fetchone()[0]

    def rows(sql):
        return con.execute(sql).fetchall()

    checks = []

    def check(name, ok, **detail):
        checks.append({"check": name, "pass": bool(ok), **detail})

    # Table profiles: rows, bytes, column types, nulls per column
    expected = schemas()
    tables = {}
    for t in TABLES:
        desc = rows(f"DESCRIBE {t}")
        cols = [d[0] for d in desc]
        nulls_sql = ", ".join(f'count(*) - count("{c}")' for c in cols)
        null_counts = con.execute(f"SELECT {nulls_sql} FROM {t}").fetchone()
        tables[t] = {
            "rows": one(f"SELECT count(*) FROM {t}"),
            "bytes": (flat / f"{t}.parquet").stat().st_size,
            "columns": {d[0]: d[1] for d in desc},
            "nulls": dict(zip(cols, null_counts)),
        }
        check(f"schema_{t}", cols == expected[t].names, columns=cols)
        check(f"rows_match_flatten_stats_{t}", tables[t]["rows"] == stats["rows"].get(t),
              audit_rows=tables[t]["rows"], flatten_rows=stats["rows"].get(t))
        check(f"no_null_nct_id_{t}", tables[t]["nulls"]["nct_id"] == 0,
              null_nct_id=tables[t]["nulls"]["nct_id"])

    # Reconciliation and integrity
    check("raw_to_flat_trials", tables["trials"]["rows"] == manifest["studies_total"],
          flat_trials=tables["trials"]["rows"], raw_studies=manifest["studies_total"])
    dup = one("SELECT count(*) - count(DISTINCT nct_id) FROM trials")
    check("unique_nct_id_trials", dup == 0, duplicates=dup)
    for t in TABLES[1:]:
        orphans = one(f"SELECT count(*) FROM {t} c ANTI JOIN trials USING (nct_id)")
        check(f"no_orphans_{t}", orphans == 0, orphan_rows=orphans)
    dup_lines = one("SELECT count(*) FROM (SELECT nct_id, line_no FROM criteria_lines "
                    "GROUP BY 1, 2 HAVING count(*) > 1)")
    check("unique_line_per_trial", dup_lines == 0, duplicate_keys=dup_lines)
    no_lines = one("SELECT count(*) FROM trials t WHERE has_criteria AND NOT EXISTS "
                   "(SELECT 1 FROM criteria_lines c WHERE c.nct_id = t.nct_id)")
    check("criteria_trials_have_lines", no_lines == 0, trials_without_lines=no_lines)
    bad_sections = rows("SELECT section, count(*) FROM criteria_lines "
                        "WHERE section NOT IN ('inclusion', 'exclusion', 'none') GROUP BY 1 ORDER BY 1")
    check("section_values_valid", not bad_sections, unexpected=bad_sections)
    check("lossless_split", stats["lossless_failures"] == 0,
          failures=stats["lossless_failures"], examples=stats["lossless_failure_examples"])

    # EDA (descriptive, not pass/fail)
    def dist(sql):
        return {str(k): v for k, v in rows(sql)}

    n = tables["trials"]["rows"]
    eda = {
        "overall_status": dist("SELECT overall_status, count(*) FROM trials GROUP BY 1 ORDER BY 2 DESC, 1"),
        "study_type": dist("SELECT study_type, count(*) FROM trials GROUP BY 1 ORDER BY 2 DESC, 1"),
        "sex": dist("SELECT sex, count(*) FROM trials GROUP BY 1 ORDER BY 2 DESC, 1"),
        "has_criteria": dist("SELECT has_criteria, count(*) FROM trials GROUP BY 1 ORDER BY 1"),
        "max_age_unbounded": dist("SELECT max_age_unbounded, count(*) FROM trials GROUP BY 1 ORDER BY 1"),
        "max_age_unbounded": dist("SELECT max_age_unbounded, count(*) FROM trials GROUP BY 1"),
        "age_units": stats["age_units"],
        "line_kind": dist("SELECT kind, count(*) FROM criteria_lines GROUP BY 1 ORDER BY 2 DESC, 1"),
        "line_section": dist("SELECT section, count(*) FROM criteria_lines GROUP BY 1 ORDER BY 2 DESC, 1"),
        "trials_with_criteria_but_no_heading": one(
            "SELECT count(DISTINCT nct_id) FROM criteria_lines WHERE nct_id NOT IN "
            "(SELECT nct_id FROM criteria_lines WHERE kind = 'heading')"),
        "heading_qualifiers_top": dist(
            "SELECT section_qualifier, count(*) FROM criteria_lines WHERE kind = 'heading' "
            "AND section_qualifier IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 15"),    
        "lines_with_backslash": one("SELECT count(*) FROM criteria_lines WHERE contains(raw_text, '\\')"),
        "trials_with_mesh_condition": one(
            "SELECT count(DISTINCT nct_id) FROM mesh WHERE relation = 'condition'"),
        "trials_with_sites": one("SELECT count(DISTINCT nct_id) FROM sites"),
        "longest_criteria": rows(
            "SELECT nct_id, count(*) AS lines FROM criteria_lines GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 3"),
        "protocol_modules_not_mapped": {m: c for m, c in stats["protocol_modules_seen"].items()
                                        if m not in MODULES_READ},
        "trials_total": n,
    }

    result = {"snapshot_id": snap, "all_pass": all(c["pass"] for c in checks),
              "checks": checks, "tables": tables, "eda": eda}
    (reports / "audit_flatten.json").write_text(json.dumps(result, indent=2, default=str))

    md = [f"# Flatten audit: snapshot {snap}", "",
          "Generated by `src/eligo/audit_flatten.py`. Every number below is computed from the Parquet files.", "",
          "## Checks", "", "| Check | Result | Detail |", "| --- | --- | --- |"]
    for c in checks:
        detail = {k: v for k, v in c.items() if k not in ("check", "pass", "columns")}
        md.append(f"| {c['check']} | {'PASS' if c['pass'] else 'FAIL'} | {json.dumps(detail, default=str)} |")
    md += ["", "## Tables", "", "| Table | Rows | Bytes | Columns with nulls |", "| --- | --- | --- | --- |"]
    for t, info in tables.items():
        nz = {c: v for c, v in info["nulls"].items() if v}
        md.append(f"| {t} | {info['rows']:,} | {info['bytes']:,} | {json.dumps(nz)} |")
    md += ["", "## Exploratory profile", ""]
    for k, v in eda.items():
        md.append(f"- **{k}:** {json.dumps(v, default=str)}")
    (reports / "audit_flatten.md").write_text("\n".join(md) + "\n")

    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["check"])
    print("all_pass:", result["all_pass"])
    sys.exit(0 if result["all_pass"] else 1)


if __name__ == "__main__":
    main()
