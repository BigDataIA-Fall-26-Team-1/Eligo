"""Part 3, wide sample: a review sheet for the top condition terms of the wide sample. A helper for a person; decides nothing.

Input: a CSV of condition terms with their rule counts (for example eligo_condition_terms_wide.csv, every condition
term the LLM extracted from the wide sample). The term column is the first of rule_term, term, condition_term; the
count column the first of rules, n_rules, rule_count. Terms are taken most rules first, then by name; --top sets
how many (default 200).

For each term it lists the candidate codes from the step 6 Chroma index (exact SNOMED CT name matches first, then
nearest names; ontology.candidates_k per term) and, for each candidate, what the ontology says about it:
    synthea_codes_under   how many codes Synthea can generate are this code or below it ("is a"): the patient codes a
                          rule mapped here with expand = children could match; 0 = can never match a patient
    synthea_examples      up to 5 of those codes, with Synthea's own description
    v2_codes              the codes mappings/conditions_v2.csv already gives this term (empty = not mapped yet)
    guard                 the type 2 diabetes guard where it applies: 44054006 only with expand = self;
                          prediabetes 714628002 never mapped
Empty columns decision, expand, match_on, note are left for the reviewer.

Reads (local build from steps 3, 4 and 6; run ontology.py, ancestors.py and candidates.py first):
    ontology.build_dir/slice_concepts.csv, ancestors.csv; ontology.chroma_dir (the Chroma index)
    mappings/conditions_v2.csv (ontology.mapping_v2), ontology.synthea_codes
Writes (local only: holds SNOMED CT names from UMLS; never commit it):
    ontology.build_dir/wide_review.csv

Usage (from the repo root):
    python src/eligo/wide_review.py --terms path/to/eligo_condition_terms_wide.csv [--top 200]
    python src/eligo/wide_review.py --fixture --terms tests/fixtures/umls/terms.csv
"""

import csv
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.candidates import COLLECTION, HashEmbedding, lookup_candidates, model_embedding, normalize  # noqa: E402
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.mapping_review import descendants_in_synthea  # noqa: E402

GUARDS = {"44054006": "T2D guard: only with expand = self", "714628002": "prediabetes: never map"}
TERM_COLUMNS = ("rule_term", "term", "condition_term")
COUNT_COLUMNS = ("rules", "n_rules", "rule_count")
COLUMNS = ["term_rank", "rule_term", "rules", "v2_codes", "rank", "snomed_code", "name", "method", "distance",
           "synthea", "active", "synthea_codes_under", "synthea_examples", "guard", "decision", "expand", "match_on", "note"]


class ReviewError(Exception):
    pass


def _read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def top_terms(rows, n):
    """[(term, rules)], most rules first, then by name; the same term written twice is counted once (rules summed)."""
    if not rows:
        raise ReviewError("the terms file has no rows")
    cols = rows[0].keys()
    tcol = next((c for c in TERM_COLUMNS if c in cols), None)
    ccol = next((c for c in COUNT_COLUMNS if c in cols), None)
    if tcol is None:
        raise ReviewError(f"no term column ({', '.join(TERM_COLUMNS)}); the file has: {', '.join(cols)}")
    counts = Counter()
    for r in rows:
        term = normalize(r[tcol] or "")
        if term:
            counts[term] += int(float(r[ccol])) if ccol and (r[ccol] or "").strip() else 0
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def exact_index_from(collection):
    """normalized name -> codes, from the names already in the Chroma index (no second read of MRCONSO)."""
    got = collection.get(include=["documents", "metadatas"])
    index = {}
    for doc, meta in zip(got["documents"], got["metadatas"]):
        index.setdefault(normalize(doc), set()).add(meta["snomed_code"])
    return index


def build_rows(terms, collection, concepts, exact_index, under, synthea_desc, v2, k):
    rows = []
    for term_rank, (term, rules) in enumerate(terms, start=1):
        for c in lookup_candidates(term, collection, concepts, exact_index, k):
            codes_under = under.get(c["snomed_code"], [])
            rows.append({"term_rank": term_rank, "rule_term": term, "rules": rules,
                         "v2_codes": " | ".join(v2.get(term, [])),
                         "rank": c["rank"], "snomed_code": c["snomed_code"], "name": c["name"],
                         "method": c["method"], "distance": c["distance"], "synthea": c["synthea"],
                         "active": c["active"], "synthea_codes_under": len(codes_under),
                         "synthea_examples": " | ".join(f"{x} {synthea_desc.get(x, '')}".strip()
                                                        for x in codes_under[:5]),
                         "guard": GUARDS.get(c["snomed_code"], ""),
                         "decision": "", "expand": "", "match_on": "", "note": ""})
    return rows


def main():
    def extra(ap):
        ap.add_argument("--terms", required=True, help="CSV of condition terms with rule counts")
        ap.add_argument("--top", type=int, default=200, help="how many terms, most rules first (default 200)")
    args = parse_args(extra)
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto = params["ontology"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    k = int(onto.get("candidates_k", 10))
    if fixture:
        build_dir = fx / "out" / "ontology"
        chroma_dir, synthea_csv = build_dir / "chroma", fx / "umls" / "synthea_condition_codes.csv"
        v2_csv, embedding = fx / "umls" / "conditions_v2.csv", HashEmbedding()
    else:
        build_dir, chroma_dir = REPO_ROOT / onto["build_dir"], REPO_ROOT / onto["chroma_dir"]
        synthea_csv, v2_csv = REPO_ROOT / onto["synthea_codes"], REPO_ROOT / onto["mapping_v2"]
        embedding = model_embedding(onto["embedding_model"])
    for p in (build_dir / "slice_concepts.csv", build_dir / "ancestors.csv", chroma_dir):
        if not p.exists():
            sys.exit(f"STOP: {p} not found. Run ontology.py, ancestors.py and candidates.py"
                     f"{' --fixture' if fixture else ''} first.")
    try:
        terms = top_terms(_read(Path(args.terms)), args.top)
    except (ReviewError, ValueError, KeyError) as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    import chromadb
    from chromadb.config import Settings
    client = chromadb.PersistentClient(path=str(chroma_dir), settings=Settings(anonymized_telemetry=False))
    collection = client.get_collection(COLLECTION, embedding_function=embedding)

    concepts = {r["snomed_code"]: r for r in _read(build_dir / "slice_concepts.csv")}
    synthea_rows = _read(synthea_csv)
    synthea_desc = {r["snomed_code"]: r.get("description", "") for r in synthea_rows}
    under = descendants_in_synthea(_read(build_dir / "ancestors.csv"), set(synthea_desc))
    v2 = {}
    if v2_csv.exists():
        for r in _read(v2_csv):
            v2.setdefault(normalize(r["rule_term"]), []).append(r["snomed_code"].strip())
    rows = build_rows(terms, collection, concepts, exact_index_from(collection), under, synthea_desc, v2, k)

    out = build_dir / "wide_review.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    mapped = sum(1 for t, _ in terms if t in v2)
    can_match = sum(1 for t, _ in terms if any(r["rule_term"] == t and r["synthea_codes_under"] > 0 for r in rows))
    print(f"{len(terms)} terms (top {args.top} by rules, {sum(n for _, n in terms)} rules); "
          f"{mapped} already in conditions_v2.csv; {can_match} have at least one candidate a patient code can reach")
    print(f"Wrote {out.relative_to(REPO_ROOT).as_posix()} ({len(rows)} rows; local only: holds SNOMED CT names)")
    print("First 10 terms, top 3 candidates each (rank code under=N name); the sheet has all of them:")
    for t, n in terms[:10]:
        print(f"  {n:>5} rules  {t}{'  (already in conditions_v2.csv)' if t in v2 else ''}")
        for r in [r for r in rows if r["rule_term"] == t][:3]:
            print(f"        {r['rank']:>2} {r['snomed_code']:<16} under={r['synthea_codes_under']:<3} {r['name']}"
                  f"{'  [' + r['guard'] + ']' if r['guard'] else ''}")


if __name__ == "__main__":
    main()
