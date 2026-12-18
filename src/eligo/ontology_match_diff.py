"""Part 3 step 10.3: before and after the ontology, for every rule outcome (what switching the mapping changed).

Runs matching twice in memory with the same code (eligo.match.match), rules, patients and coverage:
    before  patients.conditions_mapping  (mappings/conditions_v1.csv, exact codes only)
    after   patients.match_mapping       (mappings/conditions_v2_expanded.csv, the "is a" hierarchy)
and compares them rule outcome by rule outcome (patient, trial, line, rule) and rollup by rollup.

Checks (the script stops and writes nothing if one fails):
    both runs have the same rule outcomes and the same patient-trial pairs (only the mapping differs);
    only condition_present and condition_absent rules change;
    every changed rule's term is a term the mapping change touches (a term with new or different codes);
    type 2 diabetes terms: 0 changes;
    no rule outcome becomes unknown (the new mapping only adds codes, it never removes one).

Writes (LF line endings; codes and Synthea-coded reasons only, as in reports/match_results.csv):
    reports/ontology_match_diff.csv   one row per rule outcome whose outcome or reason changed
    reports/ontology_match_diff.json  counts before and after (including unknowns from unmapped condition
                                      terms), changes by term, rollup transitions, checks

Not a DVC stage: like spot_check.py it reads the local DVC data (data/rules, data/flat, data/patients) directly.
Rules come from eligo.match.load_rules, as in match.py, so every rule carries its line_text and the
subgroup sex check runs in both runs.
Both runs pass the same labs as match.py (eligo.match.load_labs: patients.lab_mapping, the patients'
observations.csv, patients.lab_max_age_days), so the "after" counts equal reports/match_summary.csv, and the diff
still isolates the condition mapping because the labs are the same on both sides. The test fixture has no
observations.csv, so there load_labs gives None and lab_range rules stay unknown, as in match.py.

Usage (from the repo root):
    python src/eligo/ontology_match_diff.py
    python src/eligo/ontology_match_diff.py --fixture    # fixture rules and patients; writes tests/fixtures/reports/
"""

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo import match as m  # noqa: E402
from eligo.config import load_params, parse_args  # noqa: E402

T2D_TERMS = {"type 2 diabetes", "type 2 diabetes mellitus", "t2d", "pregestational type 2 diabetes"}
CONDITION_FIELDS = ("condition_present", "condition_absent")
DIFF_COLUMNS = ["patient_id", "nct_id", "line_no", "rule_index", "field", "rule_term", "outcome_before",
                "outcome_after", "reason_before", "reason_after"]


class DiffError(Exception):
    pass


def _key(r):
    return (r["patient_id"], r["nct_id"], int(r["line_no"]), int(r["rule_index"]))


def not_mapped_unknowns(results):
    """Rule outcomes that are unknown because the condition term has no mapping (reason: term '...' not mapped).
    Condition rules only: since lab matching (#116) a lab rule can say "lab item '...' not mapped" too."""
    return sum(1 for r in results if r["outcome"] == "unknown"
               and r["field"] in CONDITION_FIELDS and r["reason"].endswith(" not mapped"))


def touched_terms(before_map, after_map):
    """Terms whose codes differ between the two mappings (new terms included)."""
    return sorted(t for t in set(before_map) | set(after_map)
                  if before_map.get(t, {}).get("codes") != after_map.get(t, {}).get("codes"))


def compare(rules, before_res, after_res, before_sum, after_sum, before_map, after_map):
    """-> (diff rows, summary dict). Raises DiffError if a check fails."""
    term_of = {(r["nct_id"], int(r["line_no"]), int(r["rule_index"])): (r["value_text"] or "").strip().lower()
               for r in rules}
    b = {_key(r): r for r in before_res}
    a = {_key(r): r for r in after_res}
    if set(b) != set(a):
        raise DiffError(f"the two runs have different rule outcomes ({len(b)} before, {len(a)} after)")
    bs = {(s["patient_id"], s["nct_id"]): s["rollup"] for s in before_sum}
    as_ = {(s["patient_id"], s["nct_id"]): s["rollup"] for s in after_sum}
    if set(bs) != set(as_):
        raise DiffError("the two runs have different patient-trial pairs")

    touched = set(touched_terms(before_map, after_map))
    # condition terms of the matchable rules (line_category 'rule', as match.py and mapping_coverage.csv):
    # "terms_mapped" counts only these, so terms added for another sample (the wide sample) or found only on
    # lines that are not matched do not inflate it; the mapping-file totals are reported separately
    rule_terms = {(r["value_text"] or "").strip().lower() for r in rules
                  if r["line_category"] == "rule" and r["field"] in CONDITION_FIELDS}
    rows, by_term = [], defaultdict(Counter)
    for k in sorted(b):
        rb, ra = b[k], a[k]
        if (rb["outcome"], rb["reason"]) == (ra["outcome"], ra["reason"]):
            continue
        term = term_of.get((k[1], k[2], k[3]), "")
        where = f"{k[0][:8]} {k[1]} line {k[2]} rule {k[3]}"
        if rb["field"] not in CONDITION_FIELDS:
            raise DiffError(f"{where}: a {rb['field']} rule changed; only condition rules may change")
        if term in T2D_TERMS:
            raise DiffError(f"{where}: type 2 diabetes term {term!r} changed")
        if term not in touched:
            raise DiffError(f"{where}: term {term!r} changed but the mapping change does not touch it")
        if ra["outcome"] == "unknown" and rb["outcome"] != "unknown":
            raise DiffError(f"{where}: {rb['outcome']} became unknown")
        rows.append({"patient_id": k[0], "nct_id": k[1], "line_no": k[2], "rule_index": k[3], "field": rb["field"],
                     "rule_term": term, "outcome_before": rb["outcome"], "outcome_after": ra["outcome"],
                     "reason_before": rb["reason"], "reason_after": ra["reason"]})
        change = f"{rb['outcome']} -> {ra['outcome']}" if rb["outcome"] != ra["outcome"] else "reason only"
        by_term[term][change] += 1

    rollup_moves = Counter(f"{bs[k]} -> {as_[k]}" for k in bs if bs[k] != as_[k])
    t2d_changes = sum(1 for r in rows if r["rule_term"] in T2D_TERMS)
    summary = {
        "terms_mapped": {"before": len(rule_terms & set(before_map)), "after": len(rule_terms & set(after_map))},
        "mapping_terms": {"before": len(before_map), "after": len(after_map)},
        "terms_touched_by_mapping": sorted(touched & rule_terms),
        "mapping_terms_touched": len(touched),
        "rollups": {"before": dict(sorted(Counter(bs.values()).items())),
                    "after": dict(sorted(Counter(as_.values()).items()))},
        "outcomes": {"before": dict(sorted(Counter(r["outcome"] for r in before_res).items())),
                     "after": dict(sorted(Counter(r["outcome"] for r in after_res).items()))},
        "unknown_term_not_mapped": {"before": not_mapped_unknowns(before_res),
                                    "after": not_mapped_unknowns(after_res)},
        "rule_outcomes_compared": len(b),
        "rule_outcomes_changed": sum(1 for r in rows if r["outcome_before"] != r["outcome_after"]),
        "reasons_changed_same_outcome": sum(1 for r in rows if r["outcome_before"] == r["outcome_after"]),
        "changes_by_term": {t: dict(sorted(c.items())) for t, c in sorted(by_term.items())},
        "patient_trial_pairs": len(bs),
        "rollups_changed": sum(rollup_moves.values()),
        "rollup_transitions": dict(sorted(rollup_moves.items())),
        "patients_with_a_changed_rollup": len({k[0] for k in bs if bs[k] != as_[k]}),
        "trials_with_a_changed_rollup": sorted({k[1] for k in bs if bs[k] != as_[k]}),
        "checks": {"same_rule_outcomes_and_pairs": "passed", "only_condition_rules_change": "passed",
                   "only_touched_terms_change": "passed", "type_2_diabetes_terms_changes": t2d_changes,
                   "no_outcome_becomes_unknown": "passed"},
    }
    return rows, summary


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    pp = params["patients"]
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    rules_root = f"{params['data']['fixture_dir']}/out/rules" if fixture else params["paths"]["rules"]
    pdir = REPO_ROOT / (f"{params['data']['fixture_dir']}/patients" if fixture else pp["dir"])
    rules_path = REPO_ROOT / rules_root / snapshot_id / "rules.parquet"
    if not rules_path.exists():
        sys.exit(f"STOP: {rules_path} not found ({'run extract.py --fixture first' if fixture else 'dvc pull data/rules'}).")

    lines_path = REPO_ROOT / params["paths"]["flat"] / snapshot_id / "criteria_lines.parquet"
    if not lines_path.exists():
        sys.exit(f"STOP: {lines_path} not found ({'run flatten.py --fixture first' if fixture else 'dvc pull data/flat'}).")
    # the loader match.py uses: each rule gets its line_text, so the subgroup sex check runs here too
    rules = m.load_rules(rules_path, lines_path)
    patients, conditions = _read_csv(pdir / "patients.csv"), _read_csv(pdir / "conditions.csv")
    coverage = _read_csv(reports / "coverage.csv")
    ref = date.fromisoformat(str(pp["reference_date"]))
    labs = m.load_labs(REPO_ROOT / pp["lab_mapping"], pdir / "observations.csv", ref, pp["lab_max_age_days"])
    before_map = m.load_mapping(REPO_ROOT / pp["conditions_mapping"])
    after_map = m.load_mapping(REPO_ROOT / pp["match_mapping"])

    before_res, before_sum = m.match(patients, conditions, rules, before_map, coverage, ref, labs)
    after_res, after_sum = m.match(patients, conditions, rules, after_map, coverage, ref, labs)
    try:
        rows, summary = compare(rules, before_res, after_res, before_sum, after_sum, before_map, after_map)
    except DiffError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    summary = {"snapshot_id": snapshot_id, "before_mapping": pp["conditions_mapping"],
               "after_mapping": pp["match_mapping"], **summary}
    with open(reports / "ontology_match_diff.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=DIFF_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (reports / "ontology_match_diff.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8",
                                                       newline="\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "trials_with_a_changed_rollup"}, indent=2))
    print(f"Wrote {len(rows)} changed rows to "
          f"{(reports / 'ontology_match_diff.csv').relative_to(REPO_ROOT).as_posix()} and the summary to .json")


if __name__ == "__main__":
    main()
