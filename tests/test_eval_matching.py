"""Tests for src/eligo/eval_matching.py (B3 extended) on a small made-up repo: the plan's selection, the filter
counts, kept hand checks, and the per-outcome score."""

import csv
import json
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_matching as em  # noqa: E402

SNAP = "TESTSNAP"


def _write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """25 patients x 4 trials; outcome by patient number; one inline-cohort trial and one 3 Dec pair included."""
    pats, summary, results, lines = [], [], [], []
    trials = ["NCT00000001", "NCT00000002", "NCT00000003", "NCT05651919"]
    for i in range(25):
        pid = f"{i:08x}-pat"
        pats.append({"Id": pid, "BIRTHDATE": "1966-06-01", "DEATHDATE": "", "GENDER": "F" if i % 2 else "M"})
        for nct in trials:
            rollup = ("excluded", "possible_needs_info", "possible_match")[i % 3]
            summary.append({"patient_id": pid, "nct_id": nct, "rollup": rollup})
            outcome = {"excluded": "fail", "possible_needs_info": "unknown", "possible_match": "pass"}[rollup]
            results.append({"patient_id": pid, "nct_id": nct, "line_no": "3", "rule_index": "0", "field": "age",
                            "outcome": outcome, "reason": f"reason {i}", "source_span": "Aged 18 | older"})
    pats.append({"Id": "922fb35e-old", "BIRTHDATE": "1987-01-01", "DEATHDATE": "", "GENDER": "F"})
    summary.append({"patient_id": "922fb35e-old", "nct_id": "NCT07467460", "rollup": "excluded"})   # checked 3 Dec
    pats.append({"Id": "deadbeef-gone", "BIRTHDATE": "1940-01-01", "DEATHDATE": "2020-01-01", "GENDER": "M"})
    _write_csv(tmp_path / "data/patients/csv/patients.csv", pats)
    _write_csv(tmp_path / "reports/match_summary.csv", summary)
    _write_csv(tmp_path / "reports/match_results.csv", results)
    (tmp_path / "reports/manifest.json").write_text(json.dumps({"snapshot_id": SNAP}))
    flat = tmp_path / "data/flat" / SNAP
    flat.mkdir(parents=True)
    rows = ", ".join(f"('{n}', 3, 'inclusion', 'Aged 18 or older')" for n in trials + ["NCT07467460"])
    duckdb.connect().execute(f"COPY (SELECT * FROM (VALUES {rows}) t(nct_id, line_no, section, clean_text)) "
                             f"TO '{flat / 'criteria_lines.parquet'}' (FORMAT parquet)")
    params = {"paths": {"reports": "reports", "flat": "data/flat"},
              "patients": {"dir": "data/patients/csv", "reference_date": "2026-12-01",
                           "match_mapping": "mappings/conditions_v2_expanded.csv"}}
    monkeypatch.setattr(em, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(em, "load_params", lambda: params)
    monkeypatch.setattr(em, "git_commit", lambda: "abc1234")
    return tmp_path


def test_selection_counts_and_layout(repo):
    em.main()
    text = (repo / "reports/eval_matching.md").read_text()
    for o in em.OUTCOMES:
        assert f"## {o} (20)" in text
    # 25 patients: 9 excluded, 8 needs info, 8 match per trial, over 4 trials (one inline-cohort), +1 checked pair
    assert "| excluded | 37 | 9 | 1 | 20 |" in text and "| possible_match | 32 | 8 | 0 | 20 |" in text
    assert "NCT05651919" not in text.split("## excluded")[1] and "922fb35e" not in text.split("## excluded")[1]
    assert "Commit abc1234" in text and "unique among the 26 living patients" in text
    assert "**fail**: reason" in text and 'span "Aged 18 \\| older"' in text
    assert "0 of 20 pairs judged so far" in text


def test_filled_answers_are_kept_and_scored(repo):
    em.main()
    path = repo / "reports/eval_matching.md"
    lines = path.read_text().splitlines()
    out, n = [], 0
    for ln in lines:
        if ln.startswith("| ") and not ln.startswith(("| # ", "|---", "| outcome", "| excluded |",
                                                       "| possible_")):
            n += 1
            ln = ln[: ln.rstrip().rstrip("|").rstrip().rfind("|")]   # drop the empty note cell
            ln = ln[: ln.rfind("|")] + f"| {'no' if n == 1 else 'yes'} | checked |"
        out.append(ln)
    path.write_text("\n".join(out) + "\n")
    em.main()   # rerun keeps the answers and scores each outcome
    text = path.read_text()
    assert "**excluded**: 19 of 20 correct (95% Wilson interval 0.764 to 0.991; target at least 18 of 20): **met**." in text
    assert "Judged by Preksha" in text
    assert "**possible_needs_info**: 20 of 20 correct" in text and text.count("| checked |") == 60


def test_rerun_stops_if_a_filled_pair_is_no_longer_selected(repo):
    path = repo / "reports/eval_matching.md"
    path.write_text("| 1 | ffffffff | 50 | M | NCT09999999 | r | t | yes | gone |\n")
    with pytest.raises(SystemExit) as e:
        em.main()
    assert "no longer selected" in str(e.value) and path.read_text().startswith("| 1 | ffffffff")


def test_summary_needs_all_twenty_and_target_is_per_outcome():
    keys = [(f"p{i}", "NCT1") for i in range(20)]
    filled = {k: ("yes", "") for k in keys[:17]} | {k: ("no", "") for k in keys[17:]}
    assert em.outcome_summary("excluded", keys, filled).endswith("17 of 20 correct (95% Wilson interval 0.640 to "
                                                                 "0.948; target at least 18 of 20): **missed**.")
    assert "19 of 20 pairs judged" in em.outcome_summary("excluded", keys, dict(list(filled.items())[:19]))
    assert "only 5 pairs available" in em.outcome_summary("excluded", keys[:5], filled)


def test_wilson_interval_matches_known_values():
    assert tuple(round(x, 3) for x in em.wilson(19, 20)) == (0.764, 0.991)
    assert tuple(round(x, 3) for x in em.wilson(20, 20)) == (0.839, 1.0)
    assert em.wilson(0, 0) == (0.0, 1.0)
