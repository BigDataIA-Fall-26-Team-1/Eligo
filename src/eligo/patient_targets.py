"""Part 5 (population expansion): which Synthea condition codes the wide-sample trials need, and how many of the
current living patients have each one.

For every Synthea patient code reachable through the match mapping (params.yaml patients.match_mapping), it counts:
  wide_trials / wide_rules  matchable condition rules in the wide sample whose term maps to that code
                            (rules_wide/<snapshot>/rules.parquet, line_category 'rule', field condition_present or
                            condition_absent; term matched to mapping rule_term after lowercasing and trimming)
  living_patients_now       living patients (no DEATHDATE) with that code in conditions.csv
The output picks the conditions to generate new patients for. Writes reports/patient_targets.csv and prints the
largest gaps. Reads AI-extracted rules, so a golden-set labeller runs it only after their labels are committed.

Run from the repo root:
    python src/eligo/patient_targets.py
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import duckdb  # noqa: E402

from eligo.config import load_params  # noqa: E402

CONDITION_FIELDS = ("condition_present", "condition_absent")


def norm(term):
    return " ".join(str(term or "").lower().split())


def load_mapping(path):
    """rule_term -> set of patient codes, and patient code -> description."""
    term_codes, desc = defaultdict(set), {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            term_codes[norm(r["rule_term"])].add(str(r["patient_code"]))
            desc[str(r["patient_code"])] = r["patient_description"]
    return term_codes, desc


def wide_condition_rules(rules_parquet):
    con = duckdb.connect()
    return con.execute(
        f"SELECT nct_id, value_text FROM read_parquet('{rules_parquet}') "
        f"WHERE line_category = 'rule' AND field IN ('condition_present', 'condition_absent')").fetchall()


def living_patients_by_code(csv_dir):
    living = set()
    with open(Path(csv_dir) / "patients.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not (r.get("DEATHDATE") or "").strip():
                living.add(r["Id"])
    by_code = defaultdict(set)
    with open(Path(csv_dir) / "conditions.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["PATIENT"] in living:
                by_code[str(r["CODE"])].add(r["PATIENT"])
    return by_code, len(living)


def targets(rules, term_codes, desc, by_code):
    trials, nrules, terms = defaultdict(set), defaultdict(int), defaultdict(set)
    matched = 0
    for nct_id, value in rules:
        codes = term_codes.get(norm(value))
        if not codes:
            continue
        matched += 1
        for c in codes:
            trials[c].add(nct_id)
            nrules[c] += 1
            terms[c].add(norm(value))
    rows = [{"patient_code": c, "patient_description": desc.get(c, ""), "wide_trials": len(trials[c]),
             "wide_rules": nrules[c], "living_patients_now": len(by_code.get(c, ())),
             "rule_terms": "; ".join(sorted(terms[c]))} for c in desc]
    rows.sort(key=lambda r: (-r["wide_trials"], r["living_patients_now"], r["patient_code"]))
    return rows, matched


def main():
    params = load_params()
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    rules_parquet = REPO_ROOT / (params["paths"]["rules"] + "_wide") / snapshot_id / "rules.parquet"
    term_codes, desc = load_mapping(REPO_ROOT / params["patients"]["match_mapping"])
    by_code, n_living = living_patients_by_code(REPO_ROOT / params["patients"]["dir"])
    rules = wide_condition_rules(rules_parquet)
    rows, matched = targets(rules, term_codes, desc, by_code)
    out = reports / "patient_targets.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"living patients now: {n_living}; wide condition rules: {len(rules)}, of which {matched} have a mapped "
          f"term; patient codes in the mapping: {len(rows)}")
    print("largest gaps (most wide trials, fewest current patients):")
    for r in [r for r in rows if r["wide_trials"] > 0][:25]:
        print(f"  {r['patient_code']:>16}  trials {r['wide_trials']:>4}  patients now {r['living_patients_now']:>3}  "
              f"{r['patient_description'][:60]}")
    print(f"written {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
