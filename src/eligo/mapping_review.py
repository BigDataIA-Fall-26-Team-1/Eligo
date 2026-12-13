"""Part 3 step 7.1: a review sheet for deciding conditions_v2.csv rows. A helper for a person; decides nothing.

For every condition term in reports/mapping_coverage.csv, it lists the step 6 candidates and, for each
candidate code, what the ontology says about it:
    synthea_codes_under   how many codes Synthea can generate are this code or below it ("is a"), i.e. how
                          many patient codes would satisfy a rule mapped to this code with expand = children
    synthea_examples      up to 5 of those codes
    is_v1                 Y if conditions_v1.csv already maps this term to this code
A candidate with synthea_codes_under = 0 can never match any patient, whatever the expand value.

Reads (local build files from steps 3, 4 and 6, plus committed files):
    ontology.build_dir/candidates_terms.csv, ancestors.csv
    reports/mapping_coverage.csv, patients.conditions_mapping, ontology.synthea_codes
Writes (local only: holds UMLS names):
    ontology.build_dir/mapping_review.csv
Prints one short block per term, terms with the most rules first.

Usage (from the repo root; run candidates.py first):
    python src/eligo/mapping_review.py
    python src/eligo/mapping_review.py --fixture    # tests/fixtures/out/ontology
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

COLUMNS = ["rule_term", "rules", "trials", "v1_codes", "rank", "snomed_code", "name", "method", "synthea",
           "synthea_codes_under", "synthea_examples", "is_v1"]


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _sort_key(code):
    return (0, int(code)) if code.isdigit() else (1, code)


def descendants_in_synthea(ancestor_rows, synthea):
    """ancestor code -> sorted Synthea codes that have it as an ancestor (itself included)."""
    under = defaultdict(set)
    for r in ancestor_rows:
        if r["code"] in synthea:
            under[r["ancestor_code"]].add(r["code"])
    return {a: sorted(cs, key=_sort_key) for a, cs in under.items()}


def build_review(coverage, v1_rows, candidates, under):
    v1 = defaultdict(list)
    for r in v1_rows:
        v1[r["rule_term"].strip().lower()].append(r["snomed_code"].strip())
    cov = {r["rule_term"].strip().lower(): r for r in coverage}
    rows = []
    for c in candidates:
        term = c["rule_term"]
        codes_under = under.get(c["snomed_code"], [])
        rows.append({"rule_term": term,
                     "rules": cov.get(term, {}).get("rules", ""),
                     "trials": cov.get(term, {}).get("trials", ""),
                     "v1_codes": " | ".join(v1.get(term, [])),
                     "rank": c["rank"], "snomed_code": c["snomed_code"], "name": c["name"],
                     "method": c["method"], "synthea": c["synthea"],
                     "synthea_codes_under": len(codes_under),
                     "synthea_examples": " | ".join(codes_under[:5]),
                     "is_v1": "Y" if c["snomed_code"] in v1.get(term, []) else "N"})
    rows.sort(key=lambda r: (-int(r["rules"] or 0), r["rule_term"], int(r["rank"])))
    return rows


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    if fixture:
        build_dir = fx / "out" / "ontology"
        coverage_csv, v1_csv = fx / "umls" / "terms.csv", fx / "umls" / "conditions_mapping.csv"
        synthea_csv = fx / "umls" / "synthea_condition_codes.csv"
    else:
        build_dir = REPO_ROOT / params["ontology"]["build_dir"]
        coverage_csv = REPO_ROOT / "reports" / "mapping_coverage.csv"
        v1_csv = REPO_ROOT / params["patients"]["conditions_mapping"]
        synthea_csv = REPO_ROOT / params["ontology"]["synthea_codes"]
    for name in ("candidates_terms.csv", "ancestors.csv"):
        if not (build_dir / name).exists():
            sys.exit(f"STOP: {build_dir / name} not found. Run ancestors.py and candidates.py"
                     f"{' --fixture' if fixture else ''} first.")

    synthea = {r["snomed_code"] for r in _read(synthea_csv)}
    under = descendants_in_synthea(_read(build_dir / "ancestors.csv"), synthea)
    rows = build_review(_read(coverage_csv), _read(v1_csv), _read(build_dir / "candidates_terms.csv"), under)

    out = build_dir / "mapping_review.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    shown = None
    for r in rows:
        if r["rule_term"] != shown:
            shown = r["rule_term"]
            print(f"\n== {shown}  (rules {r['rules'] or '?'}, trials {r['trials'] or '?'}; v1: {r['v1_codes'] or 'none'})")
        if int(r["rank"]) <= 5 or r["is_v1"] == "Y":
            print(f"  {r['rank']:>2} {r['snomed_code']:<16} under={r['synthea_codes_under']:<3} "
                  f"{'v1 ' if r['is_v1'] == 'Y' else '   '}{r['method']:<7} {r['name']}")
    print(f"\nWrote {out.relative_to(REPO_ROOT).as_posix()} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
