"""Part 3 step 10a: check the "is a" hierarchy a second, independent way, with RDF and SPARQL (rdflib).

ancestors.py (step 4) computes every code's ancestors with our own Python code, and matching trusts that table
through conditions_v2_expanded.csv (step 8). This script computes the same answer with a standard tool we did not
write: it writes the slice's "is a" links as RDF (one rdfs:subClassOf statement per link), reads the file back,
and asks SPARQL for every code's ancestors (rdfs:subClassOf*, any number of steps, the code itself included).
The two answers must agree pair for pair. It only verifies: no mapping and no match result changes.

Checks (the script stops, deletes the RDF file and writes no report if one fails):
    the RDF file holds exactly one subClassOf statement per slice "is a" link, and one class per slice code;
    for every slice code, the SPARQL ancestors equal ancestors.csv (no pair missing, no pair extra);
    every conditions_v2_expanded.csv row: SPARQL finds the rule code at or above the patient code;
    direction: no rule code with distance > 0 is below its own patient code (a child satisfies its parent,
    never the reverse);
    Synthea codes under 44054006 (type 2 diabetes) by SPARQL equal those in ancestors.csv;
    prediabetes 714628002 is not under 73211009 (diabetes mellitus).
SPARQL "any number of steps" gives the set of ancestors, not the distance: distances stay checked by
ancestors.py only.

Reads ontology.build_dir (local): slice_concepts.csv (snomed_code, active, synthea), slice_isa.csv, ancestors.csv;
and ontology.expanded_mapping (committed).
Writes:
    ontology.build_dir/slice.ttl         the slice as RDF, codes only (local: derived from licensed UMLS links)
    reports/ontology_rdf_check.json      counts and check results only (committed; no UMLS names)

Usage (from the repo root; run ontology.py, ancestors.py and expand_mapping.py first):
    python src/eligo/ontology_rdf.py
    python src/eligo/ontology_rdf.py --fixture    # tests/fixtures/out/ontology; writes tests/fixtures/out/reports/
"""

import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

SCT = "http://snomed.info/id/"
T2D, DIABETES, PREDIABETES = "44054006", "73211009", "714628002"
ALL_ANCESTORS = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?code ?ancestor WHERE { ?code a owl:Class . ?code rdfs:subClassOf* ?ancestor . }
"""
COUNT_LINKS = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT (COUNT(*) AS ?n) WHERE { ?child rdfs:subClassOf ?parent . }
"""
COUNT_CLASSES = """
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT (COUNT(*) AS ?n) WHERE { ?c a owl:Class . }
"""
BELOW = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?code WHERE { ?code rdfs:subClassOf+ <%s> . }
"""


class RdfCheckError(Exception):
    pass


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _code(uri):
    s = str(uri)
    if not s.startswith(SCT):
        raise RdfCheckError(f"unexpected node in the RDF graph: {s}")
    return s[len(SCT):]


def build_graph(concepts, isa_rows):
    """One owl:Class per slice code and one rdfs:subClassOf per "is a" link (codes only, no names)."""
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF, RDFS
    sct = Namespace(SCT)
    g = Graph()
    g.bind("sct", sct)
    for c in concepts:
        g.add((sct[c], RDF.type, OWL.Class))
    for r in isa_rows:
        g.add((sct[r["child_code"]], RDFS.subClassOf, sct[r["parent_code"]]))
    return g


def check(g, concepts, isa_rows, ancestor_rows, expanded_rows, synthea):
    """SPARQL checks on graph g (read back from the file). -> summary dict; raises RdfCheckError."""
    n_links = int(next(iter(g.query(COUNT_LINKS)))[0])
    n_classes = int(next(iter(g.query(COUNT_CLASSES)))[0])
    if n_links != len({(r["child_code"], r["parent_code"]) for r in isa_rows}):
        raise RdfCheckError(f"the RDF file has {n_links} subClassOf statements, the slice has {len(isa_rows)} links")
    if n_classes != len(concepts):
        raise RdfCheckError(f"the RDF file has {n_classes} classes, the slice has {len(concepts)} codes")

    t0 = time.time()
    sparql_pairs = {(_code(c), _code(a)) for c, a in g.query(ALL_ANCESTORS)}
    sparql_seconds = round(time.time() - t0, 1)
    table_pairs = {(r["code"], r["ancestor_code"]) for r in ancestor_rows}
    missing, extra = sorted(table_pairs - sparql_pairs), sorted(sparql_pairs - table_pairs)
    if missing or extra:
        raise RdfCheckError(f"SPARQL and ancestors.csv disagree: {len(missing)} pair(s) only in ancestors.csv "
                            f"(first {missing[:3]}), {len(extra)} only in SPARQL (first {extra[:3]})")

    for n, r in enumerate(expanded_rows, start=2):
        pair = (r["patient_code"], r["rule_code"])
        if pair not in sparql_pairs:
            raise RdfCheckError(f"expanded mapping line {n}: SPARQL does not find {r['rule_code']} at or above "
                                f"{r['patient_code']}")
        if int(r["distance"]) > 0 and (r["rule_code"], r["patient_code"]) in sparql_pairs:
            raise RdfCheckError(f"expanded mapping line {n}: rule code {r['rule_code']} is below patient code "
                                f"{r['patient_code']} (direction)")

    under_t2d_sparql = sorted(c for c in (_code(row[0]) for row in g.query(BELOW % (SCT + T2D))) if c in synthea)
    by_code = defaultdict(set)
    for c, a in table_pairs:
        by_code[c].add(a)
    under_t2d_table = sorted(c for c in synthea if c != T2D and T2D in by_code.get(c, ()))
    if under_t2d_sparql != under_t2d_table:
        raise RdfCheckError(f"Synthea codes under {T2D}: SPARQL {under_t2d_sparql}, ancestors.csv {under_t2d_table}")
    prediabetes_in_slice = PREDIABETES in concepts
    if (PREDIABETES, DIABETES) in sparql_pairs:
        raise RdfCheckError(f"SPARQL finds prediabetes {PREDIABETES} under diabetes mellitus {DIABETES}")

    return {
        "rdf_classes": n_classes,
        "rdf_subclassof_statements": n_links,
        "sparql_ancestor_pairs": len(sparql_pairs),
        "ancestors_csv_pairs": len(table_pairs),
        "pairs_only_in_ancestors_csv": 0,
        "pairs_only_in_sparql": 0,
        "codes_compared": len({c for c, _ in table_pairs}),
        "expanded_mapping_rows_checked": len(expanded_rows),
        "synthea_codes_under_44054006": under_t2d_sparql,
        "prediabetes_in_slice": prediabetes_in_slice,
        "sparql_seconds": sparql_seconds,
        "checks": {
            "RDF file has one subClassOf statement per slice link and one class per code": "passed",
            "SPARQL ancestors equal ancestors.csv for every code": "passed",
            "Every expanded mapping row: rule code at or above patient code": "passed",
            "Direction: no rule code below its patient code": "passed",
            "Synthea codes under 44054006: SPARQL equals ancestors.csv": "passed",
            "Prediabetes 714628002 not under 73211009": "passed" if prediabetes_in_slice else "passed (not in slice)",
        },
        "not_checked": "distances (SPARQL gives the set of ancestors, not the number of steps); ancestors.py checks them",
    }


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto = params["ontology"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    if fixture:
        build_dir, expanded_csv, out_dir = fx / "out" / "ontology", fx / "out" / "ontology" / "conditions_v2_expanded.csv", fx / "out" / "reports"
    else:
        build_dir, expanded_csv, out_dir = REPO_ROOT / onto["build_dir"], REPO_ROOT / onto["expanded_mapping"], REPO_ROOT / "reports"
    needed = [build_dir / "slice_concepts.csv", build_dir / "slice_isa.csv", build_dir / "ancestors.csv", expanded_csv]
    for p in needed:
        if not p.exists():
            sys.exit(f"STOP: {p} not found. Run ontology.py, ancestors.py and expand_mapping.py"
                     f"{' --fixture' if fixture else ''} first.")
    from rdflib import Graph

    concepts_rows = _read(build_dir / "slice_concepts.csv")
    concepts = {r["snomed_code"] for r in concepts_rows}
    synthea = {r["snomed_code"] for r in concepts_rows if r.get("synthea") == "Y"}
    isa_rows = _read(build_dir / "slice_isa.csv")
    ttl = build_dir / "slice.ttl"
    build_graph(concepts, isa_rows).serialize(destination=str(ttl), format="turtle")
    g = Graph()
    g.parse(str(ttl), format="turtle")          # check the file itself, not the graph held in memory
    try:
        summary = check(g, concepts, isa_rows, _read(build_dir / "ancestors.csv"), _read(expanded_csv), synthea)
    except RdfCheckError as e:
        ttl.unlink(missing_ok=True)
        sys.exit(f"STOP: {e}. {ttl.name} deleted, no report written.")

    import rdflib
    report = {"fixture": fixture, "rdflib_version": rdflib.__version__, "rdf_file": "slice.ttl (local, in ontology.build_dir)",
              **summary}
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "ontology_rdf_check.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    print(f"Wrote {ttl.relative_to(REPO_ROOT).as_posix()} (local) and {out.relative_to(REPO_ROOT).as_posix()}")


if __name__ == "__main__":
    main()
