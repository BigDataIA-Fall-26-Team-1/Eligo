"""Part 3 step 11: how often is the MeSH to SNOMED CT link right? A 20-pair sample, marked, then counted.

The slice (step 3) links a SNOMED CT code to a MeSH main heading when both sit in the same UMLS concept (CUI):
UMLS says they mean the same thing. Trials are tagged with MeSH and patients have SNOMED CT codes, so this link
is the bridge between the two sides. Nothing uses it in matching yet; this step measures it on a sample first.

Sample: every (SNOMED CT code, MeSH heading) pair in the slice, in md5(snomed_code | mesh_code) order; the first
20 (reproducible, not chosen by hand). Each pair gets one verdict:
    same      the MeSH heading names the same condition as the SNOMED CT concept
    broader   the MeSH heading is wider than the SNOMED CT concept
    narrower  the MeSH heading is more specific than the SNOMED CT concept
    wrong     a different condition
Precision = same / sample size, reported "on a 20-pair sample" (a small base).

Two modes:
    (default)   writes the local marking sheet ontology.build_dir/crosswalk_review.csv (holds SNOMED CT names from
                licensed UMLS content, so it stays local). Rerunning keeps verdicts and notes already filled; if a
                marked pair is no longer selected, the script stops and writes nothing.
    --report    every row must have a verdict; writes the committed reports/crosswalk_precision.csv and .json
                (codes, MeSH headings, Synthea's own descriptions, verdicts and notes; no SNOMED CT names).
                --marked-by states who gave the verdicts, and is written into the report as is.

Usage (from the repo root; run ontology.py first):
    python src/eligo/crosswalk_sample.py
    python src/eligo/crosswalk_sample.py --report --marked-by "..."
    python src/eligo/crosswalk_sample.py --fixture [--report --marked-by "..."]
"""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

SAMPLE_N = 20
VERDICTS = ("same", "broader", "narrower", "wrong")
SELECTION = "ORDER BY md5(snomed_code || '|' || mesh_code), first 20"
SHEET_COLUMNS = ["rank", "snomed_code", "snomed_name", "synthea_description", "mesh_code", "mesh_heading",
                 "verdict", "note"]
REPORT_COLUMNS = ["rank", "snomed_code", "synthea_description", "mesh_code", "mesh_heading", "verdict", "note"]


class CrosswalkError(Exception):
    pass


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def crosswalk_pairs(concept_rows):
    """Every (snomed_code, mesh_code) pair in the slice, with names; mesh_codes and mesh_names are ' | ' joined."""
    pairs = []
    for r in concept_rows:
        if not r["mesh_codes"]:
            continue
        codes, names = r["mesh_codes"].split(" | "), r["mesh_names"].split(" | ")
        if len(codes) != len(names):
            raise CrosswalkError(f"{r['snomed_code']}: {len(codes)} MeSH codes but {len(names)} MeSH names")
        pairs += [{"snomed_code": r["snomed_code"], "snomed_name": r["name"], "mesh_code": c, "mesh_heading": n}
                  for c, n in zip(codes, names)]
    return pairs


def select(pairs, n=SAMPLE_N):
    def key(p):
        return hashlib.md5(f"{p['snomed_code']}|{p['mesh_code']}".encode()).hexdigest(), p["snomed_code"], p["mesh_code"]
    return [{"rank": i, **p} for i, p in enumerate(sorted(pairs, key=key)[:n], start=1)]


def merge_marks(selected, old_rows):
    """Keep verdicts and notes already filled; stop if a marked pair is no longer selected."""
    old = {(r["snomed_code"], r["mesh_code"]): r for r in old_rows}
    chosen = {(r["snomed_code"], r["mesh_code"]) for r in selected}
    lost = [k for k, r in old.items() if (r.get("verdict") or r.get("note")) and k not in chosen]
    if lost:
        raise CrosswalkError(f"{len(lost)} marked pair(s) are no longer selected, first {lost[0]}")
    for r in selected:
        o = old.get((r["snomed_code"], r["mesh_code"]), {})
        r["verdict"], r["note"] = (o.get("verdict") or "").strip(), (o.get("note") or "").strip()
    return selected


def summarize(sheet_rows, population, marked_by):
    bad = [r["rank"] for r in sheet_rows if r["verdict"] not in VERDICTS]
    if bad:
        raise CrosswalkError(f"rows without a valid verdict ({', '.join(VERDICTS)}): rank {', '.join(map(str, bad))}")
    if not marked_by.strip():
        raise CrosswalkError("--marked-by is required: say who gave the verdicts")
    counts = Counter(r["verdict"] for r in sheet_rows)
    n = len(sheet_rows)
    return {"population_pairs": population, "sample_size": n, "selection": SELECTION, "verdicts_marked_by": marked_by,
            "verdict_counts": {v: counts.get(v, 0) for v in VERDICTS},
            "precision_same": round(counts.get("same", 0) / n, 3) if n else None,
            "precision_same_text": f"{counts.get('same', 0)} of {n} pairs same, on a {n}-pair sample"}


def main():
    def extra(ap):
        ap.add_argument("--report", action="store_true", help="write the committed report from a marked sheet")
        ap.add_argument("--marked-by", default="", help="who gave the verdicts (written into the report as is)")
    args = parse_args(extra)
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto = params["ontology"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    if fixture:
        build_dir, synthea_csv, out_dir = fx / "out" / "ontology", fx / "umls" / "synthea_condition_codes.csv", fx / "out" / "reports"
    else:
        build_dir, synthea_csv, out_dir = REPO_ROOT / onto["build_dir"], REPO_ROOT / onto["synthea_codes"], REPO_ROOT / "reports"
    if not (build_dir / "slice_concepts.csv").exists():
        sys.exit(f"STOP: {build_dir / 'slice_concepts.csv'} not found. Run ontology.py{' --fixture' if fixture else ''} first.")
    sheet = build_dir / "crosswalk_review.csv"
    synthea = {r["snomed_code"]: r.get("description", "") for r in _read(synthea_csv)}

    try:
        pairs = crosswalk_pairs(_read(build_dir / "slice_concepts.csv"))
        if not args.report:
            rows = merge_marks(select(pairs), _read(sheet) if sheet.exists() else [])
            for r in rows:
                r["synthea_description"] = synthea.get(r["snomed_code"], "")
            _write(sheet, rows, SHEET_COLUMNS)
            marked = sum(1 for r in rows if r["verdict"])
            print(f"{len(pairs)} (SNOMED CT code, MeSH heading) pairs in the slice; "
                  f"{len(rows)} selected ({SELECTION}); {marked} already marked.")
            print(f"Wrote {sheet.relative_to(REPO_ROOT).as_posix()} (local: holds SNOMED CT names)")
            for r in rows:
                print(f"{r['rank']:>2} | {r['snomed_code']} | {r['snomed_name']} | {r['mesh_code']} | "
                      f"{r['mesh_heading']} | {r['verdict']}")
            return
        if not sheet.exists():
            sys.exit(f"STOP: {sheet} not found. Run the script without --report first.")
        rows = _read(sheet)
        current = {(r["snomed_code"], r["mesh_code"]) for r in select(pairs)}
        if {(r["snomed_code"], r["mesh_code"]) for r in rows} != current:
            raise CrosswalkError("the marking sheet does not hold the current 20 pairs; rerun without --report")
        summary = summarize(rows, len(pairs), args.marked_by)
    except CrosswalkError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    _write(out_dir / "crosswalk_precision.csv", rows, REPORT_COLUMNS)
    report = {"fixture": fixture, "umls_release": onto.get("umls_release"), "snomed_version": onto.get("snomed_version"),
              "mesh_version": onto.get("mesh_version"),
              "link": "SNOMED CT code and MeSH main heading in the same UMLS concept (CUI), from ontology.py",
              **summary}
    (out_dir / "crosswalk_precision.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8",
                                                      newline="\n")
    print(json.dumps(report, indent=2))
    print(f"Wrote {(out_dir / 'crosswalk_precision.csv').relative_to(REPO_ROOT).as_posix()} and .json")


if __name__ == "__main__":
    main()
