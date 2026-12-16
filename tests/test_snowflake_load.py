"""Tests for src/eligo/snowflake_load.py (#58) with a fake Snowflake connection: no account, no network."""

import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import snowflake_load as sl  # noqa: E402

S = dict(sl.DEFAULTS)


def _make_flat(d):
    con = duckdb.connect()
    con.execute(f"COPY (SELECT 'NCT0000000' || i AS nct_id, 'Trial ' || i AS brief_title, ['PHASE2'] AS phases "
                f"FROM range(1, 4) t(i)) TO '{d / 'trials.parquet'}' (FORMAT parquet)")
    con.execute(f"COPY (SELECT 'NCT00000001' AS nct_id, 'Sjögren Syndrome' AS condition UNION ALL "
                f"SELECT 'NCT00000002', 'Type 2 diabetes') TO '{d / 'conditions.parquet'}' (FORMAT parquet)")
    for t in ("mesh", "sites"):
        con.execute(f"COPY (SELECT 'NCT00000001' AS nct_id, 'x' AS term) TO '{d / (t + '.parquet')}' (FORMAT parquet)")
    con.execute(f"COPY (SELECT 'NCT0000000' || (i % 3 + 1) AS nct_id, i AS line_no, repeat('a', i * 2) AS raw_text "
                f"FROM range(1, 11) t(i)) TO '{d / 'criteria_lines.parquet'}' (FORMAT parquet)")


class FakeSnowflake:
    """Answers the loader's SQL the way Snowflake would for a correct load; `drop` loses rows from one table."""

    def __init__(self, flat, drop=None):
        self.flat, self.drop, self.sql = flat, drop or {}, []

    def cursor(self):
        return self

    def execute(self, sql):
        self.sql.append(sql)
        self._result = []
        table = next((t for t in sl.TABLES if f"INTO {t} " in sql or sql.endswith(f"FROM {t}")), None)
        if table:
            con = duckdb.connect()
            src = f"read_parquet('{self.flat / (table + '.parquet')}')"
            rows, ncts = con.execute(f"SELECT count(*), count(DISTINCT nct_id) FROM {src}").fetchone()
            rows -= self.drop.get(table, 0)
            if sql.startswith("COPY INTO"):
                self._result = [(f"{table}.parquet", "LOADED", rows, rows, 1, 0, None, None, None, None)]
            else:
                self._result = [(rows, ncts)]

    def fetchall(self):
        return self._result

    def close(self):
        pass


def test_profile_counts_bytes_not_characters(tmp_path):
    _make_flat(tmp_path)
    p = sl.local_profile(tmp_path / "conditions.parquet")
    # "Sjögren Syndrome" is 16 characters but 17 bytes: Snowflake's limit is in bytes (the 15 Dec bug)
    assert p == {"rows": 2, "distinct_nct_ids": 2, "largest_text_bytes": 17, "largest_text_column": "condition"}
    assert sl.local_profile(tmp_path / "criteria_lines.parquet")["largest_text_bytes"] == 20


def test_load_reconciles_every_table(tmp_path):
    _make_flat(tmp_path)
    fake = FakeSnowflake(tmp_path)
    out = sl.load(fake, S, tmp_path, "SNAP", log=lambda *_: None)
    assert [t["table"] for t in out] == list(sl.TABLES) and all(t["pass"] for t in out)
    trials = out[0]
    assert trials["local"]["rows"] == trials["snowflake"]["rows"] == trials["snowflake"]["rows_loaded"] == 3
    puts = [q for q in fake.sql if q.startswith("PUT")]
    assert len(puts) == 5 and all("@ELIGO_STAGE/SNAP/" in q for q in puts)
    assert fake.sql.index("USE SCHEMA ELIGO.FLAT") < fake.sql.index(puts[0])   # setup before any load


def test_a_lost_row_fails_that_table_only(tmp_path):
    _make_flat(tmp_path)
    out = sl.load(FakeSnowflake(tmp_path, drop={"criteria_lines": 1}), S, tmp_path, "SNAP", log=lambda *_: None)
    assert {t["table"]: t["pass"] for t in out} == {"trials": True, "conditions": True, "mesh": True,
                                                    "sites": True, "criteria_lines": False}
    bad = out[-1]["checks"]
    assert bad["rows_equal"] is False and bad["rows_loaded_equal"] is False


def test_sql_quotes_paths_and_uses_the_files_own_schema(tmp_path):
    sql = sl.table_sql(S, "trials", tmp_path / "it's" / "trials.parquet", "SNAP")
    assert sql[0] == "REMOVE @ELIGO_STAGE/SNAP/trials/"
    assert "it''s" in sql[1] and "AUTO_COMPRESS = FALSE" in sql[1]
    assert "INFER_SCHEMA(LOCATION => '@ELIGO_STAGE/SNAP/trials/'" in sql[2]
    assert "MATCH_BY_COLUMN_NAME = CASE_SENSITIVE" in sql[3] and "ON_ERROR = ABORT_STATEMENT" in sql[3]


def test_missing_credentials_stop_before_connecting(monkeypatch):
    for k in ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD", "SNOWFLAKE_PRIVATE_KEY_PATH"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(sl, "REPO_ROOT", Path("/nonexistent"))   # no .env is read
    with pytest.raises(SystemExit) as e:
        sl.connect(S)
    assert "SNOWFLAKE_ACCOUNT" in str(e.value) and "SNOWFLAKE_PASSWORD" in str(e.value)
