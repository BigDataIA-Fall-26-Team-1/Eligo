"""Pipeline metrics for `dvc metrics show`: one flat JSON of the key counts.

Reads the reports the earlier stages wrote and writes reports/metrics.json.
Only deterministic numbers are included (run times stay in flatten_stats.json),
so the file changes only when the data or the code changes.

Usage (from the repo root):
    python src/eligo/metrics.py            # real snapshot
    python src/eligo/metrics.py --fixture  # committed fixture
"""

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    reports = REPO_ROOT / params["paths"]["reports"]

    def load(name):
        return json.loads((reports / name).read_text())

    manifest = load("manifest.json")
    reconcile = load("reconcile.json")
    stats = load("flatten_stats.json")
    audit = load("audit_flatten.json")
    with open(reports / "cleaning_log.csv") as f:
        rules = list(csv.DictReader(f))

    eda = audit["eda"]
    with_criteria = eda["has_criteria"].get("True", 0)
    no_heading = eda["trials_with_criteria_but_no_heading"]
    metrics = {
        "studies_downloaded": manifest["studies_total"],
        "reconcile_checks_passed": sum(c["pass"] for c in reconcile["checks"]),
        "reconcile_checks_total": len(reconcile["checks"]),
        "audit_checks_passed": sum(c["pass"] for c in audit["checks"]),
        "audit_checks_total": len(audit["checks"]),
        "lossless_failures": stats["lossless_failures"],
        "rows": stats["rows"],
        "trials_with_criteria": with_criteria,
        "trials_with_criteria_but_no_heading": no_heading,
        "heading_coverage": round((with_criteria - no_heading) / with_criteria, 6) if with_criteria else None,
        "recruiting_trials": eda["overall_status"].get("RECRUITING", 0),
        "cleaning_rules": len(rules),
        "cleaning_rules_with_verified_example": sum(int(r["example_rows_affected"]) > 0 for r in rules),
    }
    (reports / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
