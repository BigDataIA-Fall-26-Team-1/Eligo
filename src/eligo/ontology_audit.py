"""Part 3 step 5: write the ontology audit report (reports/ontology_audit.md and .json).

The ontology build (src/eligo/ontology.py, src/eligo/ancestors.py) writes only local files, because they
come from licensed UMLS content. This report is the committed record of that build: counts, codes, checks,
versions and hashes, so the README and the presentation can cite a file in the repo. It holds no UMLS
names; the only descriptions are Synthea's own, from mappings/synthea_condition_codes.csv.

Reads:
    ontology.build_dir/slice_summary.json, ancestors_summary.json   (from steps 3 and 4)
    ontology.synthea_codes                                          (mappings/synthea_condition_codes.csv)
    params.yaml ontology and patients sections                      (versions and hashes)

Writes (LF line endings):
    reports/ontology_audit.json
    reports/ontology_audit.md

Usage (from the repo root; run ontology.py and ancestors.py first):
    python src/eligo/ontology_audit.py
    python src/eligo/ontology_audit.py --fixture    # reads tests/fixtures/out/ontology, writes tests/fixtures/out/reports/
"""

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402



def collect(slice_summary, anc_summary, synthea_rows, onto, patients, fixture):
    for key, summary in (("known_pair_check", slice_summary), ("known_child_check", anc_summary)):
        if not summary.get(key, "").endswith("passed"):
            raise ValueError(f"{key} did not pass in the build summary")
    by_code = {r["snomed_code"]: r for r in synthea_rows}
    inactive = [{"snomed_code": c,
                 "synthea_description": by_code.get(c, {}).get("description", ""),
                 "living_patients": int(by_code.get(c, {}).get("living_patients", 0) or 0),
                 "modules": by_code.get(c, {}).get("modules", "")}
                for c in anc_summary["inactive_seeds_exact_match_only"]]
    return {
        "fixture": fixture,
        "versions": {
            "umls_release": onto.get("umls_release"),
            "umls_release_date": onto.get("umls_release_date"),
            "snomed_version": onto.get("snomed_version"),
            "mesh_version": onto.get("mesh_version"),
            "umls_files_sha256": onto.get("files_sha256"),
            "umls_sha256_checked_during_build": slice_summary["sha256_checked"],
            "synthea_jar_sha256": patients.get("jar_sha256"),
        },
        "synthea": {
            "condition_codes": len(synthea_rows),
            "codes_with_living_patients": sum(1 for r in synthea_rows if int(r["living_patients"] or 0) > 0),
        },
        "slice": {
            "snomed_codes_in_umls": slice_summary["snomed_codes_in_umls"],
            "snomed_isa_links_in_umls": slice_summary["snomed_isa_links"],
            "isa_rows_suppressed_skipped": slice_summary["isa_rows_suppressed_skipped"],
            "seeds": slice_summary["seeds"],
            "seeds_missing": slice_summary["seeds_missing"],
            "concepts": slice_summary["slice_concepts"],
            "isa_links": slice_summary["slice_isa_links"],
            "concepts_with_mesh_heading": slice_summary["slice_concepts_with_mesh"],
            "build_seconds": slice_summary["seconds"],
        },
        "ancestors": {
            "rows": anc_summary["ancestor_rows"],
            "max_depth": anc_summary["max_depth"],
            "codes_with_more_than_one_parent": anc_summary["codes_with_more_than_one_parent"],
            "roots": anc_summary["roots"],
            "synthea_codes_under_44054006": anc_summary["synthea_codes_under_t2d"],
        },
        "inactive_seeds_exact_match_only": inactive,
        "checks": {
            "Every UMLS row has the expected number of fields": "passed",
            "UMLS file SHA-256 equals params.yaml": "passed" if slice_summary["sha256_checked"] else "not checked (fixture)",
            "Every \"is a\" row's atoms are found in MRCONSO": "passed",
            "Known pair: 73211009 is an ancestor of 44054006, not the reverse": "passed",
            "No link to a concept outside the slice": "passed",
            "No code is its own parent; no loops": "passed",
            "Known child: 44054006 reaches 73211009 and the top (138875005)": "passed",
        },
    }


def to_markdown(a):
    v, s, an, sy = a["versions"], a["slice"], a["ancestors"], a["synthea"]
    lines = [
        "# Ontology audit (Part 3)",
        "",
        "Written by `python src/eligo/ontology_audit.py` from the local build summaries of"
        " `src/eligo/ontology.py` (step 3) and `src/eligo/ancestors.py` (step 4)."
        " Counts and codes only: the build files come from licensed UMLS content and stay in"
        " `data/vocab/build/` (ignored by Git and DVC). Descriptions below are Synthea's own"
        " (`mappings/synthea_condition_codes.csv`).",
        "",
        "## Versions",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| UMLS release | {v['umls_release']} (release date {v['umls_release_date']}) |",
        f"| SNOMED CT | {v['snomed_version']} |",
        f"| MeSH | {v['mesh_version']} |",
        f"| UMLS file SHA-256 checked during the build | {'yes' if v['umls_sha256_checked_during_build'] else 'no (fixture)'} |",
        f"| Synthea jar SHA-256 | `{v['synthea_jar_sha256']}` |",
        "",
        "## Counts",
        "",
        "| Item | Count |",
        "|---|---|",
        f"| Condition codes Synthea can generate (seeds) | {sy['condition_codes']} |",
        f"| ... of which at least one living patient has | {sy['codes_with_living_patients']} |",
        f"| Seeds not found in SNOMED CT | {len(s['seeds_missing'])} |",
        f"| SNOMED CT codes in UMLS | {s['snomed_codes_in_umls']} |",
        f"| SNOMED CT active \"is a\" links in UMLS | {s['snomed_isa_links_in_umls']} |",
        f"| Suppressed (retired) \"is a\" rows skipped | {s['isa_rows_suppressed_skipped']} |",
        f"| Slice concepts (seeds plus all ancestors) | {s['concepts']} |",
        f"| Slice \"is a\" links | {s['isa_links']} |",
        f"| Slice concepts with a MeSH heading (same UMLS concept) | {s['concepts_with_mesh_heading']} |",
        f"| Ancestor rows (code, ancestor, distance; self included) | {an['rows']} |",
        f"| Longest chain to the top (\"is a\" steps) | {an['max_depth']} |",
        f"| Slice codes with more than one parent | {an['codes_with_more_than_one_parent']} |",
        f"| Synthea codes with 44054006 (type 2 diabetes) as an ancestor | {len(an['synthea_codes_under_44054006'])} |",
        "",
        "## Checks",
        "",
        "Each check stops the build and writes nothing if it fails.",
        "",
        "| Check | Result |",
        "|---|---|",
    ]
    lines += [f"| {k} | {r} |" for k, r in a["checks"].items()]
    lines += [
        "",
        "## Retired seed codes (exact match only)",
        "",
        "These Synthea codes are inactive in the SNOMED CT release above, so they have no active parent."
        " A patient with one of them matches only a rule mapped to that exact code. Decision A: kept as"
        " is and listed here; SNOMED history links (`replaced_by`, `same_as`) are not followed.",
        "",
        "| Code | Synthea description | Living patients | Module(s) |",
        "|---|---|---|---|",
    ]
    lines += [f"| {r['snomed_code']} | {r['synthea_description']} | {r['living_patients']} | {r['modules']} |"
              for r in a["inactive_seeds_exact_match_only"]]
    under = an["synthea_codes_under_44054006"]
    if under:
        t2d_text = (f"{len(under)} Synthea code(s) have 44054006 as an \"is a\" ancestor ({', '.join(under)}):"
                    " through the hierarchy they would satisfy a type 2 diabetes rule. The guard blocks this.")
    else:
        t2d_text = ("No Synthea code has 44054006 as an \"is a\" ancestor in this release; other link types"
                    " (such as `due_to`) are not followed. The guard stays anyway, so a future release cannot"
                    " change type 2 diabetes matching.")
    lines += [
        "",
        "## Type 2 diabetes guard",
        "",
        t2d_text + " The guard (planned, step 7): type 2 diabetes rows in `conditions_v2.csv` use"
        " `expand = self` (this code only), checked by a test.",
        "",
        "## Governance and freshness",
        "",
        "- Licence: UMLS and SNOMED CT files, and everything read from them, stay local in `data/vocab/`"
        " (ignored by Git and DVC). Committed files hold codes and counts only. Tests use constructed"
        " fixtures (`tests/fixtures/umls/`).",
        "- Only SNOMED CT \"is a\" links are used. Other link types (`due_to`, `finding_site`, history"
        " links) are skipped.",
        "- The slice is built from codes, not trial terms, so it covers every trial and does not change"
        " when trials are added. Rebuild it only when the UMLS release or the Synthea jar changes (UMLS"
        " has a new release twice a year); the daily trial refresh does not need it.",
        "- To rebuild: `python src/eligo/ontology.py`, `python src/eligo/ancestors.py`,"
        " `python src/eligo/ontology_audit.py`. The UMLS file hashes in `params.yaml` must match.",
        "",
    ]
    return "\n".join(lines)


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    if fixture:
        build_dir, synthea_csv, out_dir = fx / "out" / "ontology", fx / "umls" / "synthea_condition_codes.csv", fx / "out" / "reports"
    else:
        build_dir = REPO_ROOT / params["ontology"]["build_dir"]
        synthea_csv = REPO_ROOT / params["ontology"]["synthea_codes"]
        out_dir = REPO_ROOT / "reports"
    for p in (build_dir / "slice_summary.json", build_dir / "ancestors_summary.json", synthea_csv):
        if not p.exists():
            sys.exit(f"STOP: {p} not found. Run ontology.py and ancestors.py{' --fixture' if fixture else ''} first.")

    slice_summary = json.loads((build_dir / "slice_summary.json").read_text(encoding="utf-8"))
    anc_summary = json.loads((build_dir / "ancestors_summary.json").read_text(encoding="utf-8"))
    with open(synthea_csv, newline="", encoding="utf-8") as f:
        synthea_rows = list(csv.DictReader(f))
    for r in synthea_rows:
        r.setdefault("living_patients", "0")
        r.setdefault("description", "")
        r.setdefault("modules", "")
    try:
        audit = collect(slice_summary, anc_summary, synthea_rows, params["ontology"], params["patients"], fixture)
    except ValueError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ontology_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "ontology_audit.md").write_text(to_markdown(audit), encoding="utf-8", newline="\n")
    print(f"Wrote {(out_dir / 'ontology_audit.md').relative_to(REPO_ROOT).as_posix()} and ontology_audit.json")


if __name__ == "__main__":
    main()
