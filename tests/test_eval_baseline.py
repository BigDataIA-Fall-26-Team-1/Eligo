"""Tests for src/eligo/eval_baseline.py (Part 10 B4, registry-only baseline) on a constructed fixture.

tests/fixtures/baseline/ holds 6 made-up patients (one deceased) and 4 trials: NCT90000001 (ALL, 18 to 65),
NCT90000002 (FEMALE, 18, unbounded), NCT05651919 (an inline-cohort id, to test the filter; ALL, 40 to 85) and
NCT90000003 (ALL, 30, unbounded). Every count below is computed by hand from those files. No API key, no AWS.
"""

import hashlib
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_baseline as eb  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "baseline"
TODAY = date(2026, 12, 17)
P = {n: f"b4f0000{n}-0000-4000-8000-00000000000{n}" for n in range(1, 7)}
T1, T2, TI, T3 = "NCT90000001", "NCT90000002", "NCT05651919", "NCT90000003"
# Eligo-only pairs outside the inline-cohort trial, by hand
ELIGO_ONLY = [(P[2], T1), (P[4], T1), (P[2], T2), (P[3], T2), (P[3], T3), (P[4], T3), (P[5], T3)]


@pytest.fixture
def paths(tmp_path):
    p = eb.fixture_paths()
    out = tmp_path / "out"
    return {**p, "out_md": out / "eval_baseline.md", "out_json": out / "eval_baseline.json",
            "sheet": out / "eval_baseline_check.md"}


def fill(sheet, values):
    """Fill the correct? cell of each numbered row with values[k-1] (None leaves it empty)."""
    lines = []
    for line in sheet.read_text(encoding="utf-8").splitlines():
        if eb._ROW_RE.match(line):
            k = int(line.split("|")[1])
            v = values[k - 1]
            if v is not None:
                assert line.endswith("|  |  |")
                line = line[: -len("|  |  |")] + f"| {v} |  |"
        lines.append(line)
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_plan_query_is_verbatim_in_the_plan():
    assert eb.PLAN_SQL in (ROOT / "docs" / "evaluation_plan.md").read_text(encoding="utf-8")


def test_counts_hand_computed(paths):
    res, md = eb.run(paths, TODAY)
    c = res["counts"]
    assert (c["summary_rows"], c["joined_pairs"], c["patients"], c["trials"]) == (24, 20, 5, 4)  # deceased dropped
    assert (c["both"], c["eligo_only"], c["registry_only"], c["neither"]) == (3, 9, 4, 4)
    assert c["inline_removed"] == {TI: 2} and c["eligo_only_after_filter"] == 7
    f = res["freeze_counts"]
    assert (f["summary_rows"], f["joined_pairs"], f["both"], f["eligo_only"], f["registry_only"], f["neither"],
            f["eligo_only_after_filter"]) == (18, 15, 3, 5, 3, 4, 3)
    assert "Both + Eligo-only + registry-only + neither = 20, equal to the joined pairs." in md
    assert "4 match_summary rows did not join" in md


def test_boundary_ages_not_excluded(paths):
    res, _ = eb.run(paths, TODAY)
    drawn = {(s["patient_id"], s["nct_id"]) for s in res["sample"]}
    assert (P[2], T1) in drawn            # 18 on 2026-12-01, min 18: registry does not exclude, Eligo does
    assert (P[3], T2) in drawn            # FEMALE trial, a woman: registry does not exclude, Eligo does
    # 65 on 2026-12-01 at a max of 65 (P3, NCT90000001, possible_match) is in "neither": no registry-only row
    assert res["counts"]["neither"] == 4


def test_registry_only_breakdown(paths):
    res, md = eb.run(paths, TODAY)
    got = {(b["registry_field"], b["rollup"]): (b["pairs"], b["eligo_has_rule_for_field"])
           for b in res["registry_only"]}
    assert got == {("max age", "possible_needs_info"): (1, 0), ("sex", "possible_match"): (1, 0),
                   ("min age", "no_rules"): (1, 0), ("min age", "possible_needs_info"): (1, 1)}
    assert "Eligo has an age rule result (min or max age) or a sex rule result (sex)" in md
    assert ": 1 of 4 (measured)" in md


def test_sample_order_is_md5_and_n_reported(paths):
    res, md = eb.run(paths, TODAY)
    expected = sorted(ELIGO_ONLY, key=lambda pn: (hashlib.md5(("b4:" + pn[0] + pn[1]).encode()).hexdigest(), *pn))
    assert [(s["patient_id"], s["nct_id"]) for s in res["sample"]] == expected
    assert "Drawn: 7 of 7" in md
    assert TI not in {s["nct_id"] for s in res["sample"]}


def test_sheet_written_with_empty_judgments(paths):
    res, _ = eb.run(paths, TODAY)
    text = paths["sheet"].read_text(encoding="utf-8")
    assert eb.SEVERAL_RULES in text and eb.CORRECT_B3 in text
    rows = eb.parse_sheet(text)
    assert len(rows) == 7 and all(c == "" and n == "" for *_, c, n in rows)
    two = next(r for r in res["sheet"] if (r["patient_id"], r["nct_id"]) == (P[4], T1))
    assert [f["field"] for f in two["failing"]] == ["condition_present", "lab_range"]
    line = next(ln for ln in text.splitlines() if "| b4f00004 | 36 | M | NCT90000001 |" in ln)
    assert "inclusion, line 4, condition_present: not in record (active, 1 mapped code)" in line
    assert "<br>inclusion, line 5, lab_range: 4548-4 8.2 % on 2026-05-01, allowed < 7 %" in line
    assert "line 5: HbA1c below 7% at screening" in line
    assert "Obesity \\| BMI over 30" in text          # a bar in a line is escaped
    assert res["score"]["status"] == "not_scored" and res["score"]["judged"] == 0


def test_filled_sheet_is_kept_unchanged(paths):
    eb.run(paths, TODAY)
    fill(paths["sheet"], ["yes"] + [None] * 6)
    before = paths["sheet"].read_bytes()
    res, md = eb.run(paths, date(2026, 12, 18))
    assert paths["sheet"].read_bytes() == before
    assert "1 row(s) already judged" in res["sheet_message"]
    assert res["score"]["status"] == "not_scored" and "Not scored yet:** 1 of 7 rows judged" in md


def test_empty_sheet_is_regenerated(paths):
    eb.run(paths, TODAY)
    paths["sheet"].write_text("old empty sheet\n", encoding="utf-8")
    res, _ = eb.run(paths, TODAY)
    assert res["sheet_message"] is None
    assert len(eb.parse_sheet(paths["sheet"].read_text(encoding="utf-8"))) == 7


def test_scoring_met_missed_and_invalid(paths):
    eb.run(paths, TODAY)
    fill(paths["sheet"], ["yes"] * 7)
    res, md = eb.run(paths, TODAY)
    s = res["score"]
    assert (s["status"], s["correct"], s["n"], s["verdict"]) == ("scored", 7, 7, "target met")
    assert "7 of 7 = 1.000 (95% Wilson interval" in md and "Judged rows (copied from the sheet)" in md

    paths["sheet"].unlink()
    eb.run(paths, TODAY)
    fill(paths["sheet"], ["yes"] * 6 + ["no"])     # 6 of 7 = 0.857 < 18 of 20
    s = eb.run(paths, TODAY)[0]["score"]
    assert (s["correct"], s["verdict"]) == (6, "target missed")

    paths["sheet"].unlink()
    eb.run(paths, TODAY)
    fill(paths["sheet"], ["yes"] * 6 + ["maybe"])
    res, md = eb.run(paths, TODAY)
    assert res["score"]["status"] == "not_scored"
    assert res["score"]["invalid"] == [{"row": 7, "value": "maybe"}]
    assert 'row 7: "maybe" is not yes or no' in md


def test_sheet_not_matching_the_draw_is_not_scored(paths):
    eb.run(paths, TODAY)
    text = paths["sheet"].read_text(encoding="utf-8").replace("| 1 | b4f00004 |", "| 1 | b4f00001 |")
    paths["sheet"].write_text(text, encoding="utf-8")
    fill(paths["sheet"], ["yes"] * 7)
    res, md = eb.run(paths, TODAY)
    assert res["score"]["status"] == "mismatch" and "differ from the current draw" in md


def test_unbounded_inconsistency_stops(paths, tmp_path):
    trials = tmp_path / "trials.csv"
    trials.write_text((FIX / "trials.csv").read_text().replace("NCT90000003,ALL,30,,true",
                                                               "NCT90000003,ALL,30,,false"))
    with pytest.raises(eb.InputError, match="NCT90000003"):
        eb.run({**paths, "trials": trials}, TODAY)


def test_cli_fixture_writes_outputs():
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "src/eligo/eval_baseline.py"), "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "both 3, Eligo-only 9 (7 after the filter), registry-only 4; sample 7" in r.stdout
    assert (FIX / "out" / "eval_baseline.json").exists()
