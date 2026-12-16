"""Part 3 steps 5 and 10: write the ontology audit report (reports/ontology_audit.md and .json).

The ontology build (src/eligo/ontology.py, src/eligo/ancestors.py) writes only local files, because they
come from licensed UMLS content. This report is the committed record of that build: counts, codes, checks,
versions and hashes, so the README and the presentation can cite a file in the repo. It holds no UMLS
names; the only descriptions are Synthea's own, from mappings/synthea_condition_codes.csv.

Reads:
    ontology.build_dir/slice_summary.json, ancestors_summary.json   (from steps 3 and 4)
    ontology.synthea_codes                                          (mappings/synthea_condition_codes.csv)
    params.yaml ontology and patients sections                      (versions and hashes)
    reports/ontology_match_diff.json and .csv                       (step 10, if present: effect on matching)
    reports/ontology_rdf_check.json                                 (step 10a, if present: RDF and SPARQL check)
    reports/crosswalk_precision.json                                (step 11, if present: crosswalk sample)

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

# Trials whose criteria hold several groups written as plain-text labels in one section, so one group's rule
# is applied to every patient (Parts 4 and 5 known limit; extraction does not split them yet).
INLINE_COHORT_TRIALS = {
    "NCT05651919": "two cohorts in one inclusion section: one requires type 2 diabetes, one excludes it",
    "NCT07702890": "four parts written as plain-text labels (Part 1, Part 2, two Part 3 cohorts)",
    "NCT07911007": "three groups written as plain-text labels (line 3 LADA, line 9 T2D, line 14 healthy"
                   " controls); line 17 \"no previous diagnosis of any form of diabetes\" is the healthy-control rule",
}



def effect_on_matching(diff_summary, diff_rows):
    """Step 10: what switching matching to the expanded mapping changed (from ontology_match_diff.py)."""
    if diff_summary["checks"]["type_2_diabetes_terms_changes"] != 0:
        raise ValueError("ontology_match_diff.json reports type 2 diabetes term changes")
    inline = {}
    for nct, why in INLINE_COHORT_TRIALS.items():
        mine = [r for r in diff_rows if r["nct_id"] == nct and r["outcome_before"] != r["outcome_after"]]
        if mine:
            moves = {}
            for r in mine:
                k = (r["rule_term"], r["line_no"], f"{r['outcome_before']} -> {r['outcome_after']}")
                moves[k] = moves.get(k, 0) + 1
            inline[nct] = {"why": why, "outcome_changes": len(mine),
                           "changes": [{"rule_term": t, "line_no": int(ln), "change": c, "rule_outcomes": n}
                                       for (t, ln, c), n in sorted(moves.items())]}
    keys = ("before_mapping", "after_mapping", "terms_mapped", "terms_touched_by_mapping", "rollups", "outcomes",
            "rule_outcomes_compared", "rule_outcomes_changed", "reasons_changed_same_outcome", "changes_by_term",
            "patient_trial_pairs", "rollups_changed", "rollup_transitions", "patients_with_a_changed_rollup",
            "trials_with_a_changed_rollup", "checks")
    extra = {k: diff_summary[k] for k in ("unknown_term_not_mapped", "mapping_terms", "mapping_terms_touched")
             if k in diff_summary}
    return {**{k: diff_summary[k] for k in keys}, **extra, "changed_rows_in_file": len(diff_rows),
            "inline_cohort_trials_with_changes": inline}


def collect(slice_summary, anc_summary, synthea_rows, onto, patients, fixture, effect=None, rdf_check=None,
            crosswalk=None):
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
        "effect_on_matching": effect,
        "rdf_check": rdf_check,
        "crosswalk_sample": crosswalk,
    }


def _rdf_lines(r):
    if r is None:
        return ["## Independent check (RDF and SPARQL)", "",
                "Not run yet: run `python src/eligo/ontology_rdf.py`, then this script again.", ""]
    lines = [
        "## Independent check (RDF and SPARQL)",
        "",
        f"From `reports/ontology_rdf_check.json` (`python src/eligo/ontology_rdf.py`, rdflib {r['rdflib_version']}):"
        f" the slice written as RDF ({r['rdf_classes']} classes, {r['rdf_subclassof_statements']} `rdfs:subClassOf`"
        " statements, codes only; the file stays local in `data/vocab/build/`) and queried with SPARQL"
        f" (`rdfs:subClassOf*`) gives {r['sparql_ancestor_pairs']} code and ancestor pairs; `ancestors.csv` has"
        f" {r['ancestors_csv_pairs']}. Pairs only in `ancestors.csv`: {r['pairs_only_in_ancestors_csv']}; only in"
        f" SPARQL: {r['pairs_only_in_sparql']}. All {r['expanded_mapping_rows_checked']} rows of the expanded mapping"
        " have the rule code at or above the patient code. Not checked this way: " + r["not_checked"] + ".",
        "",
        "| Check | Result |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in r["checks"].items()]
    return lines + [""]


def _crosswalk_lines(c):
    if c is None:
        return ["## MeSH to SNOMED CT crosswalk (sample)", "",
                "Not measured yet: run `python src/eligo/crosswalk_sample.py`, mark the sheet, then `--report`.", ""]
    n, counts = c["sample_size"], c["verdict_counts"]
    return [
        "## MeSH to SNOMED CT crosswalk (sample)",
        "",
        f"From `reports/crosswalk_precision.json` and `.csv` (`python src/eligo/crosswalk_sample.py`): {c['link']}."
        f" {c['population_pairs']} such pairs in the slice; {n} chosen by {c['selection']}."
        f" {c['precision_same_text']} (precision {c['precision_same']});"
        f" broader {counts['broader']}, narrower {counts['narrower']}, wrong {counts['wrong']}."
        f" Who gave the verdicts: {c['verdicts_marked_by']} Not used in matching: matching uses the"
        " person-approved rows of `mappings/conditions_v2.csv`.",
        "",
    ]


def _effect_lines(e):
    if e is None:
        return ["## Effect on matching", "",
                "Not measured yet: run `python src/eligo/ontology_match_diff.py`, then this script again.", ""]
    rb, ra = e["rollups"]["before"], e["rollups"]["after"]
    ob, oa = e["outcomes"]["before"], e["outcomes"]["after"]
    lines = [
        "## Effect on matching",
        "",
        "From `reports/ontology_match_diff.json` and `.csv` (`python src/eligo/ontology_match_diff.py`): the same"
        f" rules, patients and code, matched with `{e['before_mapping']}` (before, exact codes) and"
        f" `{e['after_mapping']}` (after, the \"is a\" hierarchy). Matching uses the after mapping"
        " (`params.yaml` `patients.match_mapping`).",
        "",
        "| Item | Before | After | Change |",
        "|---|---|---|---|",
        f"| Condition terms with a mapping | {e['terms_mapped']['before']} | {e['terms_mapped']['after']} |"
        f" {e['terms_mapped']['after'] - e['terms_mapped']['before']:+d} |",
    ]
    if "mapping_terms" in e:
        mt = e["mapping_terms"]
        lines.append(f"| Terms in the mapping file (any sample) | {mt['before']} | {mt['after']} |"
                     f" {mt['after'] - mt['before']:+d} |")
    for name, b, a in [(f"rollup {k}", rb.get(k, 0), ra.get(k, 0)) for k in sorted(set(rb) | set(ra))] + \
                      [(f"rule outcome {k}", ob.get(k, 0), oa.get(k, 0)) for k in sorted(set(ob) | set(oa))]:
        lines.append(f"| {name} | {b} | {a} | {a - b:+d} |")
    if "unknown_term_not_mapped" in e:
        u = e["unknown_term_not_mapped"]
        lines.append(f"| rule outcome unknown because the condition term is not mapped | {u['before']} |"
                     f" {u['after']} | {u['after'] - u['before']:+d} |")
    lines += [
        "",
        f"{e['rule_outcomes_changed']} of {e['rule_outcomes_compared']} rule outcomes changed; another"
        f" {e['reasons_changed_same_outcome']} kept their outcome with a new reason text. {e['rollups_changed']} of"
        f" {e['patient_trial_pairs']} patient-trial rollups changed"
        f" ({', '.join(f'{k}: {v}' for k, v in e['rollup_transitions'].items()) or 'none'}), for"
        f" {e['patients_with_a_changed_rollup']} patient(s) in {', '.join(e['trials_with_a_changed_rollup']) or 'no trial'}.",
        "",
        "| Term | Change | Rule outcomes |",
        "|---|---|---|",
    ]
    for term, changes in e["changes_by_term"].items():
        lines += [f"| {term} | {c} | {n} |" for c, n in changes.items()]
    lines += [
        "",
        "Checks (the diff script stops and writes nothing if one fails): " + "; ".join(
            f"{k.replace('_', ' ')}: {v}" for k, v in e["checks"].items()) + ".",
        "",
    ]
    if e["inline_cohort_trials_with_changes"]:
        lines += ["Inline-cohort trials (known limit): one group's rule is applied to every patient, so a change"
                  " there can be right for the words of the rule but wrong for the trial. Keep these out of the demo.",
                  "", "| Trial | Why | Changed rule outcomes |", "|---|---|---|"]
        for nct, t in e["inline_cohort_trials_with_changes"].items():
            detail = "; ".join(f"{c['rule_term']} (line {c['line_no']}) {c['change']}: {c['rule_outcomes']}"
                               for c in t["changes"])
            lines.append(f"| {nct} | {t['why']} | {detail} |")
        lines.append("")
    return lines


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
    e = a.get("effect_on_matching")
    in_matching = ("" if e is None else
                   f" In matching, type 2 diabetes terms had {e['checks']['type_2_diabetes_terms_changes']}"
                   " changes (`reports/ontology_match_diff.json`).")
    lines += [""] + _rdf_lines(a.get("rdf_check")) + _crosswalk_lines(a.get("crosswalk_sample")) + _effect_lines(e) + [
        "## Type 2 diabetes guard",
        "",
        t2d_text + " The guard: type 2 diabetes terms map to 44054006 only, with `expand = self`, in"
        " `conditions_v2.csv`; 44054006 never has `expand = children`; prediabetes 714628002 is never mapped."
        " Checked by `tests/test_conditions_v2.py`, `src/eligo/expand_mapping.py` and"
        " `tests/test_match_ontology.py`." + in_matching,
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
    rdf_json = out_dir / "ontology_rdf_check.json"
    rdf_check = json.loads(rdf_json.read_text(encoding="utf-8")) if rdf_json.exists() else None
    if rdf_check is not None and not all(v.startswith("passed") for v in rdf_check["checks"].values()):
        sys.exit(f"STOP: {rdf_json} has a check that did not pass. Nothing written.")
    cw_json = out_dir / "crosswalk_precision.json"
    crosswalk = json.loads(cw_json.read_text(encoding="utf-8")) if cw_json.exists() else None
    diff_json = REPO_ROOT / params["paths"]["reports"] / "ontology_match_diff.json"
    effect = None
    if diff_json.exists():
        with open(diff_json.with_suffix(".csv"), newline="", encoding="utf-8") as f:
            diff_rows = list(csv.DictReader(f))
        try:
            effect = effect_on_matching(json.loads(diff_json.read_text(encoding="utf-8")), diff_rows)
        except ValueError as e:
            sys.exit(f"STOP: {e}. Nothing written.")
    try:
        audit = collect(slice_summary, anc_summary, synthea_rows, params["ontology"], params["patients"], fixture,
                        effect, rdf_check, crosswalk)
    except ValueError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ontology_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "ontology_audit.md").write_text(to_markdown(audit), encoding="utf-8", newline="\n")
    print(f"Wrote {(out_dir / 'ontology_audit.md').relative_to(REPO_ROOT).as_posix()} and ontology_audit.json")


if __name__ == "__main__":
    main()
