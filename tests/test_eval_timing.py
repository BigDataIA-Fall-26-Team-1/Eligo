"""Tests for src/eligo/eval_timing.py (Part 10 B5, timed screening) on a constructed fixture.

tests/fixtures/timing/ holds 30 made-up living patients (plus one deceased) and 5 trials: NCT07467460 (so that
patient 922fb35e hits a 3 December pair), NCT05651919 (an inline-cohort id: B3 leaves it out, B5 does not) and
NCT90000011 to NCT90000013. Rollup of patient i on trial j: excluded, possible_needs_info, possible_match, no_rules
by (i + 2j) mod 4. Its B4 sheet names 3 pairs, one of them also in the B3 extended draw. No API key, no AWS.
"""

import csv
import hashlib
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_timing as et  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "timing"
TODAY = date(2026, 12, 17)
INLINE = ("NCT05651919", "NCT07702890")
B4 = {"t5f00008:NCT90000011", "t5f00010:NCT90000012", "922fb35e:NCT90000011"}
P0 = "922fb35e-0000-4000-8000-000000000000"
P4 = "t5f00004-0000-4000-8000-000000000004"


@pytest.fixture
def paths(tmp_path):
    return {**et.fixture_paths(), "sheet": tmp_path / "eval_timing_sheet.md", "out_md": tmp_path / "eval_timing.md"}


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


def expected_draw():
    """The B5 draw recomputed in plain Python (independent of the DuckDB query)."""
    rows = list(csv.DictReader(open(FIX / "match_summary.csv", newline="", encoding="utf-8")))
    pool = [(r["patient_id"], r["nct_id"], r["rollup"]) for r in rows if r["rollup"] in et.ROLLUPS]
    dec3 = set(et.DEC3_KEYS)

    def k8(p, n):
        return f"{p[:8]}:{n}"

    b3 = set()
    for ro in et.ROLLUPS:
        cand = [(p, n) for p, n, r in pool if r == ro and n not in INLINE and k8(p, n) not in dec3]
        b3 |= set(sorted(cand, key=lambda pn: (md5(pn[0] + pn[1]), *pn))[:20])
    eligible = [(p, n) for p, n, _ in pool if k8(p, n) not in dec3 and (p, n) not in b3 and k8(p, n) not in B4]
    return sorted(eligible, key=lambda pn: (md5("b5:" + pn[0] + pn[1]), *pn))[:10], b3


def fill(sheet, values):
    """values[k-1] = (minutes, decision, note) for table row k, or None to leave it empty."""
    lines = []
    for line in sheet.read_text(encoding="utf-8").splitlines():
        parts = line.split("|")
        if line.startswith("| ") and line.endswith("|  |  |  |") and parts[1].strip().isdigit():
            v = values[int(parts[1]) - 1]
            if v is not None:
                line = line[: -len("|  |  |  |")] + f"| {v[0]} | {v[1]} | {v[2]} |"
        lines.append(line)
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_b3_query_is_verbatim_in_the_plan():
    plan = (ROOT / "docs" / "evaluation_plan.md").read_text(encoding="utf-8")
    assert et.B3_SQL in plan
    assert len(et.DEC3_KEYS) == 20 and len(set(et.DEC3_KEYS)) == 20


def test_filter_counts_hand_computed(paths):
    c = et.run(paths, TODAY)["counts"]
    # 150 pairs; no_rules: 7 patients (i mod 4 = 3) x 3 trials + 8 patients (i mod 4 = 1) x 2 trials = 37
    assert (c["summary_rows"], c["removed_rollup"], c["pool"]) == (150, 37, 113)
    assert (c["b3_first_in_pool"], c["removed_b3_first"]) == (1, 1)          # 922fb35e:NCT07467460
    assert (c["b3_extended_drawn"], c["b3_extended_in_pool"], c["removed_b3_extended"]) == (60, 60, 60)
    assert (c["b4_in_pool"], c["removed_b4"]) == (3, 2)                      # 922fb35e:NCT90000011 is also in B3
    assert c["eligible"] == 113 - 1 - 60 - 2


def test_draw_is_md5_order_outside_b3_and_b4(paths):
    res = et.run(paths, TODAY)
    expected, b3 = expected_draw()
    got = [(r["patient_id"], r["nct_id"]) for r in res["sheet"]]
    assert got == expected and len(got) == 10
    assert not set(got) & b3
    assert not {f"{p[:8]}:{n}" for p, n in got} & (B4 | set(et.DEC3_KEYS))
    assert "NCT05651919" in {n for _, n in got}        # B5 does not leave out the inline-cohort trials
    assert all(r["rollup"] in et.ROLLUPS for r in res["sheet"])


def test_sheet_has_facts_and_no_eligo_output(paths):
    res = et.run(paths, TODAY)
    text = paths["sheet"].read_text(encoding="utf-8")
    pairs_part = text.split("| # | arm |", 1)[1]      # the pair table and the pair sections (the header names the
    for word in ("excluded |", "possible_match", "possible_needs_info", "no_rules", "found 59621000",  # sample's
                 "not in record", "outcome", "rollup"):                                         # rollups only)
        assert word not in pairs_part
    sections = text.split("\n## Pair ")[1:]
    assert len(sections) == 10
    for k, sec in enumerate(sections, 1):
        assert sec.startswith(f"{k} ({et.arm(k)} arm)")
        assert ("Use the app's Screen a patient view" in sec) == (k > 5)
        assert "### Criteria text of" in sec and "Inclusion Criteria:" in sec and "  * hypertension" in sec
    rows = et.parse_table(text)
    assert [r["k"] for r in rows] == list(range(1, 11))
    assert all(r["minutes"] == r["decision"] == r["note"] == "" for r in rows)
    assert [r["arm"] for r in rows] == ["text"] * 5 + ["Eligo"] * 5
    # a criteria line that looks like a table row does not confuse the parser
    assert "NCT90000011" in {r["nct_id"] for r in res["sheet"]}
    assert "| 1 | a line that looks like a table row |" in text
    assert res["report"] is None and res["sheet_state"]["status"] == "incomplete"


def test_patient_facts(paths):
    f = et.patient_facts(paths, [P4, P0])
    assert (f[P4]["age"], f[P4]["sex"]) == (72, "M")                # born 1954-05-05
    assert f[P4]["conditions"] == [("Diabetes mellitus type 2 (disorder)", "44054006", "active"),
                                   ("Essential hypertension (disorder)", "59621000", "active")]  # resolved, then active
    assert f[P4]["labs"] == [("Body mass index (BMI) [Ratio]", "39156-5", "27 kg/m2 on 2026-03-15"),
                             ("Hemoglobin A1c/Hemoglobin.total in Blood", "4548-4", "7.4 % on 2026-05-01")]
    # unmapped condition (Medication review due) and LOINC (Body Height), the result after 2026-12-01 and the
    # text result are not shown; a resolved condition shows its last stop date
    assert f[P0]["conditions"] == [("Diabetes mellitus type 2 (disorder)", "44054006", "active"),
                                   ("Essential hypertension (disorder)", "59621000", "resolved 2019-07-08")]


def test_filled_sheet_is_kept_and_no_report_until_complete(paths):
    et.run(paths, TODAY)
    fill(paths["sheet"], [("4", "", "")] + [None] * 9)
    before = paths["sheet"].read_bytes()
    res = et.run(paths, date(2026, 12, 18))
    assert paths["sheet"].read_bytes() == before
    assert "1 row(s) already filled" in res["sheet_message"]
    assert res["report"] is None and res["sheet_state"]["filled"] == 0


def test_empty_sheet_is_regenerated(paths):
    et.run(paths, TODAY)
    paths["sheet"].write_text("old empty sheet\n", encoding="utf-8")
    res = et.run(paths, TODAY)
    assert res["sheet_message"] is None and len(et.parse_table(paths["sheet"].read_text(encoding="utf-8"))) == 10


def test_complete_sheet_writes_report(paths):
    res = et.run(paths, TODAY)
    minutes = [3, 5, 4, 6, 2, 1, 2, 1.5, 3, 2]
    fill(paths["sheet"], [(m, "Excluded", "n" if k == 1 else "") for k, m in enumerate(minutes, 1)])
    res = et.run(paths, TODAY)
    md = res["report"]
    assert res["sheet_state"]["status"] == "complete" and md
    assert et.NO_TARGET in md
    assert "| 5 | 4 | 3, 5, 4, 6, 2 |" in md and "| 5 | 2 | 1, 2, 1.5, 3, 2 |" in md
    differ = [r for r in res["sheet"] if r["rollup"] != "excluded"]
    assert f"differs from Eligo's rollup ({len(differ)} of 10)" in md
    diff_part = md.split("### All pairs")[0]
    for r in res["sheet"]:
        line = f"| {r['k']} | {et.arm(r['k'])} | {r['patient']} | {r['nct_id']} | Excluded | {r['rollup']} |"
        assert (line in diff_part) == (r["rollup"] != "excluded")
    all_part = md.split("### All pairs")[1].split("## Sample")[0]
    assert not any(ro in all_part for ro in ("possible_match", "possible_needs_info"))
    assert et.B3_SQL.splitlines()[0] in md and "md5('b5:' || patient_id || nct_id)" in md


def test_invalid_values_are_listed(paths):
    et.run(paths, TODAY)
    fill(paths["sheet"], [("abc", "maybe", "")] + [("2", "possible match", "")] * 9)
    s = et.run(paths, TODAY)["sheet_state"]
    assert s["status"] == "incomplete" and s["filled"] == 9
    assert s["invalid"] == [{"row": 1, "problems": ['minutes "abc" is not a positive number',
                                                    'decision "maybe" is not excluded, needs information or '
                                                    'possible match']}]


def test_sheet_not_matching_the_draw_is_not_reported(paths):
    res = et.run(paths, TODAY)
    first = res["sheet"][0]
    text = paths["sheet"].read_text(encoding="utf-8").replace(
        f"| 1 | text | {first['patient']} |", "| 1 | text | zzzzzzzz |")
    paths["sheet"].write_text(text, encoding="utf-8")
    fill(paths["sheet"], [("2", "excluded", "")] * 10)
    res = et.run(paths, TODAY)
    assert res["sheet_state"]["status"] == "mismatch" and res["report"] is None


def test_cli_fixture():
    r = subprocess.run([sys.executable, str(ROOT / "src/eligo/eval_timing.py"), "--fixture"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "pool 113; removed: B3 3 December 1, B3 extended 60, B4 2; eligible 50; drawn 10" in r.stdout
    assert (FIX / "out" / "eval_timing_sheet.md").exists()
