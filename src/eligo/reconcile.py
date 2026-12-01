"""Part 1: reconcile a downloaded snapshot against the source's own counts.

Reads reports/manifest.json, re-hashes every file on disk, and writes
reports/reconcile.json. Exits with code 1 if any check fails.

Usage (from the repo root):
    python src/eligo/reconcile.py
"""

import hashlib
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def gap(actual, expected):
    """Return (difference, fraction of expected); fraction is None if expected is missing."""
    if actual is None or expected in (None, 0):
        return None, None
    return actual - expected, (actual - expected) / expected


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    tol = params["reconcile"].get("tolerance")
    if tol is None:
        sys.exit("params.yaml: reconcile.tolerance is not set")
    reports = REPO_ROOT / params["paths"]["reports"]
    m = json.loads((reports / "manifest.json").read_text())
    snap = REPO_ROOT / params["paths"]["raw"] / m["snapshot_id"]

    checks = []

    def check(name, ok, **detail):
        checks.append({"check": name, "pass": bool(ok), **detail})

    check("download_complete", m["complete"], complete=m["complete"])

    d, f = gap(m["studies_total"], m["stats_total_studies"])
    check("studies_vs_stats_endpoint", f is not None and abs(f) <= tol,
          actual=m["studies_total"], expected=m["stats_total_studies"],
          gap=d, gap_fraction=f, tolerance=tol)

    d, f = gap(m["studies_total"], m["total_count_first_page"])
    check("studies_vs_totalCount", f is not None and abs(f) <= tol,
          actual=m["studies_total"], expected=m["total_count_first_page"],
          gap=d, gap_fraction=f, tolerance=tol)

    check("pages_sum_to_total", sum(m["studies_per_page"]) == m["studies_total"],
          sum_of_pages=sum(m["studies_per_page"]), studies_total=m["studies_total"])

    check("no_duplicate_nct_ids", m["duplicate_nct_ids"] == 0,
          duplicates=m["duplicate_nct_ids"])
    check("no_missing_nct_ids", m["missing_nct_ids"] == 0, missing=m["missing_nct_ids"])

    mismatched, missing_files = [], []
    for entry in m["files"]:
        p = snap / entry["name"]
        if not p.exists():
            missing_files.append(entry["name"])
        elif p.stat().st_size != entry["bytes"] or sha256_of(p) != entry["sha256"]:
            mismatched.append(entry["name"])
    check("files_match_manifest", not mismatched and not missing_files,
          files_checked=len(m["files"]), mismatched=mismatched, missing=missing_files)

    result = {
        "snapshot_id": m["snapshot_id"],
        "all_pass": all(c["pass"] for c in checks),
        "checks": checks,
    }
    (reports / "reconcile.json").write_text(json.dumps(result, indent=2))
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["check"])
    print("all_pass:", result["all_pass"])
    sys.exit(0 if result["all_pass"] else 1)


if __name__ == "__main__":
    main()
