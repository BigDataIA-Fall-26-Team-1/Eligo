"""Tests for the per-area results of the wide sample (src/eligo/area_results.py).

Constructed input only (labelled: not real trials): 4 trials, 2 areas, one trial in both areas, one trial
with no MeSH term, one trial outside the sample. No files, no fixture, no data pull.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo.area_results import NO_MESH, area_row, area_table, render_md, trial_areas  # noqa: E402

SAMPLE = ["NCT00000001", "NCT00000002", "NCT00000003"]
MESH = [   # constructed
    {"nct_id": "NCT00000001", "term": "Area A", "relation": "ancestor"},
    {"nct_id": "NCT00000001", "term": "Leaf of A", "relation": "condition"},
    {"nct_id": "NCT00000002", "term": "Area A", "relation": "condition"},
    {"nct_id": "NCT00000002", "term": "Area B", "relation": "ancestor"},
    {"nct_id": "NCT00000002", "term": "Area B", "relation": "browse_leaf"},   # other relations never count
    {"nct_id": "NCT00000009", "term": "Area B", "relation": "ancestor"},     # not in the sample
]
AREAS = [{"area": "Area A", "in_final_sample": "2"}, {"area": "Area B", "in_final_sample": "1"},
         {"area": NO_MESH, "in_final_sample": "1"}]


def summary(patient, nct, rollup, rule_lines):
    return {"patient_id": patient, "nct_id": nct, "rollup": rollup, "rule_lines": str(rule_lines)}


SUMMARY = [
    summary("p1", "NCT00000001", "excluded", 3), summary("p2", "NCT00000001", "possible_match", 3),
    summary("p1", "NCT00000002", "possible_needs_info", 2), summary("p2", "NCT00000002", "possible_needs_info", 2),
    summary("p1", "NCT00000003", "no_rules", 0), summary("p2", "NCT00000003", "no_rules", 0),
]
AGREEMENT = [
    {"nct_id": "NCT00000001", "field": "age_min", "outcome": "agree"},
    {"nct_id": "NCT00000001", "field": "sex", "outcome": "disagree"},
    {"nct_id": "NCT00000002", "field": "age_min", "outcome": "boundary"},
    {"nct_id": "NCT00000002", "field": "sex", "outcome": "agree"},
    {"nct_id": "NCT00000002", "field": "age_max", "outcome": "structured_only"},   # outside the rate
    {"nct_id": "NCT00000003", "field": "sex", "outcome": "both_unrestricted"},     # outside the rate
]


def test_membership_overlap_and_no_mesh():
    by = trial_areas(MESH, SAMPLE, ["Area A", "Area B"])
    assert by["Area A"] == {"NCT00000001", "NCT00000002"}
    assert by["Area B"] == {"NCT00000002"}            # browse_leaf ignored; NCT00000009 is not in the sample
    assert by[NO_MESH] == {"NCT00000003"}
    assert sum(len(v) for v in by.values()) == 4 > len(SAMPLE)   # areas overlap


def test_rule_lines_rate_and_rollups():
    by = trial_areas(MESH, SAMPLE, ["Area A", "Area B"])
    rows = {r["area"]: r for r in area_table(SUMMARY, AGREEMENT, by, AREAS)}
    a = rows["Area A"]
    assert (a["trials"], a["in_final_sample"]) == (2, 2)
    assert a["rule_lines"] == 5                          # 3 + 2, once per trial, not once per patient
    assert a["trials_with_rule_lines"] == 2
    assert (a["agree_all"], a["llm_rule_rows_all"], a["agreement_all"]) == (2, 4, 0.5)
    assert (a["agree_sex"], a["llm_rule_rows_sex"], a["agreement_sex"]) == (1, 2, 0.5)
    assert a["patient_trial_pairs"] == 4
    assert (a["excluded"], a["possible_needs_info"], a["possible_match"], a["no_rules"]) == (1, 2, 1, 0)
    none = rows[NO_MESH]
    assert none["rule_lines"] == 0 and none["no_rules"] == 2
    assert none["llm_rule_rows_all"] == 0 and none["agreement_all"] is None   # no LLM rule rows: no rate


def test_comparison_row_and_markdown():
    by = trial_areas(MESH, SAMPLE, ["Area A", "Area B", "Leaf of A"])
    rows = area_table(SUMMARY, AGREEMENT, by, AREAS, comparison="Leaf of A")
    assert rows[-1]["kind"] == "comparison" and rows[-1]["trials"] == 1
    total = area_row("All trials (each once)", set(SAMPLE), SUMMARY, AGREEMENT, kind="total")
    assert total["patient_trial_pairs"] == 6 and total["rule_lines"] == 5
    md = render_md(rows, total, {"snapshot_id": "X", "trials": 3, "patients": 2, "prompt_version": "v1",
                                 "reconciled": True, "mismatches": []})
    assert "Area A | 2 | 5 | 2/4 = 0.500 | 1/2 = 0.500 |" in md
    assert "no LLM rule rows" in md
    assert "generated for the diabetes sample" in md
    assert "\u2014" not in md
