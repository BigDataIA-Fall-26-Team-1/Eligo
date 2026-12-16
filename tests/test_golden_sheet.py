"""Tests for the B1 and B1-P sheet builder (src/eligo/golden_sheet.py).

Constructed input only (not real trials), plus one check that docs/evaluation_plan.md still quotes the
module's two queries word for word. No data pull.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.golden_sheet import (B1_COLUMNS, B1_SQL, B1P_COLUMNS, B1P_SQL, golden_rows,  # noqa: E402
                                number_text, precision_rows, render_sql)


def test_number_text():
    assert number_text(None) == ""
    assert number_text(18.0) == "18"
    assert number_text(7.5) == "7.5"
    assert number_text(90) == "90"


def test_golden_rows_ids_blanks_and_empty_label_columns():
    recs = [("diabetes30", 1, "yes", "NCT00000001", 4, "inclusion", None, 0, None, "Age 18 to 65 years"),
            ("wide", 1, "yes", "NCT00000002", 7, "exclusion", None, 1, "Within 30 days:", "insulin")]
    rows = golden_rows(recs)
    assert [r[0] for r in rows] == ["G001", "G002"]
    assert all(len(r) == len(B1_COLUMNS) for r in rows)
    assert rows[0][7] == "" and rows[0][9] == ""          # None -> ""
    assert all(r[-4:] == ["", "", "", ""] for r in rows)  # labeller, rules, decline_reason, note


def test_golden_columns_hold_no_ai_output():
    for col in ("category", "cache_key", "field", "op", "source_span", "confidence"):
        assert col not in B1_COLUMNS


def test_precision_rows_value_and_window():
    base = {"draw_rank": 1, "nct_id": "NCT00000001", "line_no": 5, "section": "exclusion", "parent_text": None,
            "clean_text": "No insulin within 30 days", "item": None, "source_span": "insulin"}
    recs = [dict(base, rule_index=0, field="medication_within", op="absent", value_number=None,
                 value_text="insulin", unit="days", window=30.0),
            dict(base, rule_index=1, field="age", op="gte", value_number=18.0, value_text=None, unit="years",
                 window=None)]
    rows = precision_rows(recs)
    assert [r[0] for r in rows] == ["P001", "P002"]
    assert all(len(r) == len(B1P_COLUMNS) for r in rows)
    col = {c: i for i, c in enumerate(B1P_COLUMNS)}
    assert rows[0][col["value"]] == "insulin" and rows[0][col["window"]] == "30"
    assert rows[1][col["value"]] == "18" and rows[1][col["window"]] == ""
    assert all(r[-3:] == ["", "", ""] for r in rows)       # judge, correct, note


def test_plan_quotes_both_queries():
    snapshot_id = json.loads((ROOT / "reports" / "manifest.json").read_text())["snapshot_id"]
    plan = (ROOT / "docs" / "evaluation_plan.md").read_text(encoding="utf-8")
    for template in (B1_SQL, B1P_SQL):
        assert render_sql(template, snapshot_id) in plan
