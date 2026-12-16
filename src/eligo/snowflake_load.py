"""Part 2, #58: load the five flat tables into Snowflake and reconcile them against the Parquet files.

For each table (trials, conditions, mesh, sites, criteria_lines) of the current snapshot:
  1. count its rows, distinct nct_ids and largest text value locally with DuckDB
  2. upload the Parquet file to a Snowflake internal stage (PUT), create the table from the file's own schema
     (INFER_SCHEMA), and COPY the rows in
  3. count the same things in Snowflake
A table passes when rows and distinct nct_ids are equal on both sides and every text value fits Snowflake's default
16 MB VARCHAR. The result goes to reports/snowflake_load.json (committed): the reconciliation evidence for #58.

Not a DVC stage: it needs a Snowflake account and network access, so a fresh clone must still reproduce without it.

Credentials come from the environment (or .env, which Git ignores), never from params.yaml:
    SNOWFLAKE_ACCOUNT    account identifier, ORGNAME-ACCOUNTNAME (Snowsight: account menu, "Account details")
    SNOWFLAKE_USER
    SNOWFLAKE_PASSWORD   or SNOWFLAKE_PRIVATE_KEY_PATH for key-pair sign-in
    SNOWFLAKE_ROLE       optional
Settings: params.yaml snowflake (warehouse, database, schema, stage, file_format, report).

Run from the repo root:
    python src/eligo/snowflake_load.py --dry-run    # local counts and the SQL it would run; no connection
    python src/eligo/snowflake_load.py              # load and reconcile
    python src/eligo/snowflake_load.py --fixture    # the same on the committed fixture tables
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import duckdb  # noqa: E402

from eligo.config import load_params, parse_args  # noqa: E402

TABLES = ("trials", "conditions", "mesh", "sites", "criteria_lines")
DEFAULT_VARCHAR_BYTES = 16 * 1024 * 1024   # Snowflake's default VARCHAR length (docs: "Preparing your data files")
DEFAULTS = {"warehouse": "ELIGO_WH", "database": "ELIGO", "schema": "FLAT", "stage": "ELIGO_STAGE",
            "file_format": "ELIGO_PARQUET", "report": "reports/snowflake_load.json"}


def _q(path):
    return str(path).replace("'", "''")


def local_profile(path):
    """Rows, distinct nct_ids and the largest text value (bytes) of one Parquet file."""
    con = duckdb.connect()
    src = f"read_parquet('{_q(path)}')"
    rows, ncts = con.execute(f"SELECT count(*), count(DISTINCT nct_id) FROM {src}").fetchone()
    largest, column = 0, None
    for name, typ, *_ in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall():
        if typ == "VARCHAR" or "[]" in typ or typ.startswith(("STRUCT", "MAP")):
            expr = f'"{name}"' if typ == "VARCHAR" else f'CAST(to_json("{name}") AS VARCHAR)'
            b = con.execute(f"SELECT max(strlen({expr})) FROM {src}").fetchone()[0] or 0
            if b > largest:
                largest, column = int(b), name
    return {"rows": int(rows), "distinct_nct_ids": int(ncts), "largest_text_bytes": largest,
            "largest_text_column": column}


def setup_sql(s):
    return [f"CREATE WAREHOUSE IF NOT EXISTS {s['warehouse']} WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 "
            f"AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE",
            f"USE WAREHOUSE {s['warehouse']}",
            f"CREATE DATABASE IF NOT EXISTS {s['database']}",
            f"CREATE SCHEMA IF NOT EXISTS {s['database']}.{s['schema']}",
            f"USE SCHEMA {s['database']}.{s['schema']}",
            f"CREATE FILE FORMAT IF NOT EXISTS {s['file_format']} TYPE = PARQUET USE_LOGICAL_TYPE = TRUE",
            f"CREATE STAGE IF NOT EXISTS {s['stage']} FILE_FORMAT = {s['file_format']}"]


def table_sql(s, table, path, snapshot_id):
    """The statements that load one table, in order. The stage folder is per snapshot and table."""
    where = f"@{s['stage']}/{snapshot_id}/{table}/"
    return [f"REMOVE {where}",
            f"PUT 'file://{_q(Path(path).resolve())}' {where} AUTO_COMPRESS = FALSE OVERWRITE = TRUE",
            f"CREATE OR REPLACE TABLE {table} USING TEMPLATE (SELECT ARRAY_AGG(OBJECT_CONSTRUCT(*)) "
            f"WITHIN GROUP (ORDER BY ORDER_ID) FROM TABLE(INFER_SCHEMA(LOCATION => '{where}', "
            f"FILE_FORMAT => '{s['file_format']}')))",
            f"COPY INTO {table} FROM {where} FILE_FORMAT = (FORMAT_NAME = '{s['file_format']}') "
            f"MATCH_BY_COLUMN_NAME = CASE_SENSITIVE ON_ERROR = ABORT_STATEMENT"]


def count_sql(table):
    return f'SELECT count(*), count(DISTINCT "nct_id") FROM {table}'


def connect(s):
    """A Snowflake connection from environment variables (.env is read if present)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(REPO_ROOT / ".env")
    except ImportError:
        pass
    missing = [k for k in ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER") if not os.environ.get(k)]
    if not (os.environ.get("SNOWFLAKE_PASSWORD") or os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")):
        missing.append("SNOWFLAKE_PASSWORD or SNOWFLAKE_PRIVATE_KEY_PATH")
    if missing:
        sys.exit("missing in .env or the environment: " + ", ".join(missing))
    import snowflake.connector
    kw = {"account": os.environ["SNOWFLAKE_ACCOUNT"], "user": os.environ["SNOWFLAKE_USER"],
          "application": "eligo", "login_timeout": 60}
    if os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH"):
        kw["private_key_file"] = os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"]
    else:
        kw["password"] = os.environ["SNOWFLAKE_PASSWORD"]
    if os.environ.get("SNOWFLAKE_ROLE"):
        kw["role"] = os.environ["SNOWFLAKE_ROLE"]
    return snowflake.connector.connect(**kw)


def run(conn, sql):
    cur = conn.cursor()
    try:
        cur.execute(sql)
        return cur.fetchall()
    finally:
        cur.close()


def load(conn, s, flat_dir, snapshot_id, log=print):
    """Load and reconcile every table. conn needs only cursor().execute/fetchall/close (tests pass a fake)."""
    for sql in setup_sql(s):
        run(conn, sql)
    out = []
    for table in TABLES:
        path = Path(flat_dir) / f"{table}.parquet"
        local = local_profile(path)
        log(f"{table}: {local['rows']:,} rows locally; loading")
        copied = 0
        for sql in table_sql(s, table, path, snapshot_id):
            result = run(conn, sql)
            if sql.startswith("COPY INTO"):   # one row per file: file, status, rows_parsed, rows_loaded, ...
                copied = sum(int(r[3]) for r in result if len(r) > 3 and r[3] is not None)
        sf_rows, sf_ncts = run(conn, count_sql(table))[0]
        checks = {"rows_equal": int(sf_rows) == local["rows"],
                  "distinct_nct_ids_equal": int(sf_ncts) == local["distinct_nct_ids"],
                  "rows_loaded_equal": copied == local["rows"],
                  "fits_default_varchar": local["largest_text_bytes"] <= DEFAULT_VARCHAR_BYTES}
        row = {"table": table, "parquet": str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT)
               else str(path), "local": local,
               "snowflake": {"rows": int(sf_rows), "distinct_nct_ids": int(sf_ncts), "rows_loaded": copied},
               "checks": checks, "pass": all(checks.values())}
        log(f"{table}: Snowflake {int(sf_rows):,} rows, {int(sf_ncts):,} trials; "
            f"{'pass' if row['pass'] else 'FAIL ' + str([k for k, v in checks.items() if not v])}")
        out.append(row)
    return out


def main():
    args = parse_args(lambda ap: ap.add_argument("--dry-run", action="store_true",
                                                 help="local counts and the SQL only; no connection"))
    params = load_params(args.fixture)
    s = {**DEFAULTS, **(params.get("snowflake") or {})}
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat_dir = REPO_ROOT / params["paths"]["flat"] / snapshot_id

    if args.dry_run:
        for sql in setup_sql(s):
            print(sql + ";")
        for table in TABLES:
            path = flat_dir / f"{table}.parquet"
            print(f"-- {table}: {json.dumps(local_profile(path))}")
            for sql in table_sql(s, table, path, snapshot_id) + [count_sql(table)]:
                print(sql + ";")
        return

    conn = connect(s)
    try:
        account = run(conn, "SELECT CURRENT_REGION(), CURRENT_VERSION()")[0]
        tables = load(conn, s, flat_dir, snapshot_id)
    finally:
        conn.close()
    report = {"snapshot_id": snapshot_id, "loaded_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "snowflake": {"region": account[0], "version": account[1], "warehouse": s["warehouse"],
                            "database": s["database"], "schema": s["schema"]},
              "default_varchar_bytes": DEFAULT_VARCHAR_BYTES, "tables": tables,
              "tables_passing": sum(t["pass"] for t in tables), "tables_total": len(tables),
              "pass": all(t["pass"] for t in tables)}
    out = REPO_ROOT / (s["report"] if not args.fixture else Path(params["paths"]["reports"]) / "snowflake_load.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['tables_passing']} of {report['tables_total']} tables reconcile. Written: "
          f"{out.relative_to(REPO_ROOT)}")
    sys.exit(0 if report["pass"] else 1)


if __name__ == "__main__":
    main()
