"""Part 3 step 3: build the ontology slice from the local UMLS files.

The slice = the seed codes plus every SNOMED CT "is a" ancestor of them. Seeds are codes only, so the
slice does not depend on which trials we have:
    every code in ontology.synthea_codes (mappings/synthea_condition_codes.csv: codes Synthea can generate)
    every code in patients.conditions_mapping (mappings/conditions_v1.csv)
A rule can only ever be met by a code a patient can have, or by a parent of one (a child satisfies its
parent), so these seeds plus their ancestors cover every trial.

What is read (columns from the UMLS Reference Manual; checked on real rows in step 3.1):
    MRCONSO.RRF  English SNOMED CT atoms (SAB SNOMEDCT_US): atom id (AUI) -> SNOMED code (SCUI), the
                 preferred name (TTY PT, SUPPRESS N), whether the code is active (any atom with SUPPRESS N),
                 its UMLS concepts (CUI); and English MeSH main headings (SAB MSH, TTY MH) per CUI.
    MRREL.RRF    SNOMED CT rows with RELA isa only. In such a row CUI2/AUI2 is the child and CUI1/AUI1 is
                 the parent (real row: C0011849 CHD C0011860 isa, type 2 diabetes is a diabetes mellitus).
                 Links are taken at SNOMED code level through the atom ids, never through CUIs. The mirror
                 rows (REL PAR, RELA inverse_isa) and every other link type (due_to, finding_site, ...) are
                 skipped. Only SUPPRESS N rows are used.

Each big file is read once, in binary, and its SHA-256 is computed while reading; it must equal
ontology.files_sha256, or the script stops and writes nothing.

Checks (the script stops and writes nothing if one fails):
    every row has the expected number of fields;
    known pair: 73211009 (diabetes mellitus) is an ancestor of 44054006 (type 2 diabetes), and not the reverse;
    no isa row whose atoms cannot be turned into SNOMED codes.
Reported, not fatal: seed codes not found in SNOMED CT, seed codes that are inactive.

Writes to ontology.build_dir (data/vocab/build/, local only: these files come from licensed UMLS content):
    slice_concepts.csv  snomed_code, name, active, seed, synthea, cuis, mesh_codes, mesh_names
    slice_isa.csv       child_code, parent_code (both in the slice)
    slice_summary.json  counts, checks, file hashes
Nothing here is committed.

Usage (from the repo root):
    python src/eligo/ontology.py              # real UMLS files (ontology.meta_dir)
    python src/eligo/ontology.py --fixture    # tests/fixtures/umls (small constructed files); writes tests/fixtures/out/ontology/
"""

import csv
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

SNOMED, MESH = "SNOMEDCT_US", "MSH"
KNOWN_CHILD, KNOWN_PARENT = "44054006", "73211009"
MRCONSO_FIELDS, MRREL_FIELDS = 19, 17   # 18 and 16 columns, plus the empty field after the last "|"


class BuildError(Exception):
    pass


def read_rrf(path, n_fields):
    """Yield the fields of every row; return the file's SHA-256 through the generator's .value."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for n, raw in enumerate(f, start=1):
            h.update(raw)
            c = raw.decode("utf-8").rstrip("\r\n").split("|")
            if len(c) != n_fields:
                raise BuildError(f"{path.name} line {n} has {len(c)} fields, expected {n_fields}")
            yield c
    read_rrf.last_sha256 = h.hexdigest()


def read_mrconso(path):
    """SNOMED CT atoms and names, and MeSH main headings, from MRCONSO (English rows only)."""
    aui_code = {}                                  # SNOMED atom id -> SNOMED code
    name = {}                                      # code -> preferred name (PT, not suppressed)
    any_name = {}                                  # code -> first name seen (used only if no PT, e.g. inactive codes)
    active = set()                                 # codes with at least one atom not suppressed
    cuis = defaultdict(set)                        # code -> UMLS CUIs
    mesh = defaultdict(set)                        # CUI -> {(MeSH code, MeSH heading)}
    # CUI LAT TS LUI STT SUI ISPREF AUI SAUI SCUI SDUI SAB TTY CODE STR SRL SUPPRESS CVF
    for c in read_rrf(path, MRCONSO_FIELDS):
        if c[1] != "ENG":
            continue
        if c[11] == SNOMED:
            code = c[9]
            aui_code[c[7]] = code
            cuis[code].add(c[0])
            any_name.setdefault(code, c[14])
            if c[16] == "N":
                active.add(code)
                if c[12] == "PT":
                    name.setdefault(code, c[14])
        elif c[11] == MESH and c[12] == "MH" and c[16] == "N":
            mesh[c[0]].add((c[13], c[14]))
    for code, s in any_name.items():
        name.setdefault(code, s)
    return aui_code, name, active, cuis, mesh


def read_isa(path, aui_code):
    """SNOMED CT 'is a' links at code level: set of (child_code, parent_code)."""
    edges, unmapped, skipped_suppressed = set(), 0, 0
    # CUI1 AUI1 STYPE1 REL CUI2 AUI2 STYPE2 RELA RUI SRUI SAB SL RG DIR SUPPRESS CVF
    for c in read_rrf(path, MRREL_FIELDS):
        if c[10] != SNOMED or c[7] != "isa":
            continue
        if c[3] != "CHD":
            raise BuildError(f"SNOMED CT isa row with REL {c[3]}, expected CHD: {'|'.join(c[:8])}")
        if c[14] != "N":
            skipped_suppressed += 1
            continue
        parent, child = aui_code.get(c[1]), aui_code.get(c[5])
        if parent is None or child is None:
            unmapped += 1
            continue
        if parent != child:
            edges.add((child, parent))
    return edges, unmapped, skipped_suppressed


def ancestors_of(seeds, parents):
    """Every code reachable upward from the seeds (seeds included)."""
    seen, todo = set(), list(seeds)
    while todo:
        code = todo.pop()
        if code in seen:
            continue
        seen.add(code)
        todo.extend(parents.get(code, ()))
    return seen


def build_slice(seeds, synthea, edges):
    parents = defaultdict(set)
    for child, parent in edges:
        parents[child].add(parent)
    in_slice = ancestors_of(seeds, parents)
    slice_edges = sorted(((ch, p) for ch, p in edges if ch in in_slice),
                         key=lambda e: (_sort_key(e[0]), _sort_key(e[1])))   # a parent of a slice code is in the slice
    return in_slice, slice_edges, parents


def check_known_pair(parents):
    up_from_child = ancestors_of([KNOWN_CHILD], parents)
    up_from_parent = ancestors_of([KNOWN_PARENT], parents)
    if KNOWN_PARENT not in up_from_child:
        raise BuildError(f"known pair failed: {KNOWN_PARENT} is not an ancestor of {KNOWN_CHILD}")
    if KNOWN_CHILD in up_from_parent:
        raise BuildError(f"known pair failed: {KNOWN_CHILD} is an ancestor of {KNOWN_PARENT} (direction reversed)")


def _codes(path, column):
    with open(path, newline="", encoding="utf-8") as f:
        return {r[column].strip() for r in csv.DictReader(f) if r[column].strip()}


def _sort_key(code):
    return (0, int(code)) if code.isdigit() else (1, code)


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto, pp = params["ontology"], params["patients"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]

    if fixture:
        meta = fx / "umls" / "META"
        synthea_csv = fx / "umls" / "synthea_condition_codes.csv"
        mapping_csv = fx / "umls" / "conditions_mapping.csv"
        out_dir = fx / "out" / "ontology"
        expected_sha = None
    else:
        meta = REPO_ROOT / onto["meta_dir"]
        synthea_csv = REPO_ROOT / onto["synthea_codes"]
        mapping_csv = REPO_ROOT / pp["conditions_mapping"]
        out_dir = REPO_ROOT / onto["build_dir"]
        expected_sha = onto["files_sha256"]
    for name in ("MRCONSO.RRF", "MRREL.RRF"):
        if not (meta / name).exists():
            sys.exit(f"STOP: {meta / name} not found.")

    synthea = _codes(synthea_csv, "snomed_code")
    seeds = synthea | _codes(mapping_csv, "snomed_code")

    t0 = time.time()
    try:
        print("Reading MRCONSO.RRF ...", flush=True)
        aui_code, name, active, cuis, mesh = read_mrconso(meta / "MRCONSO.RRF")
        sha_conso = read_rrf.last_sha256
        t1 = time.time()
        print(f"  done in {t1 - t0:.0f} s. Reading MRREL.RRF ...", flush=True)
        edges, unmapped, skipped_suppressed = read_isa(meta / "MRREL.RRF", aui_code)
        sha_rel = read_rrf.last_sha256
        t2 = time.time()
        print(f"  done in {t2 - t1:.0f} s.", flush=True)

        if expected_sha:
            for fname, got in (("MRCONSO.RRF", sha_conso), ("MRREL.RRF", sha_rel)):
                if got != expected_sha[fname]:
                    raise BuildError(f"{fname} SHA-256 {got} is not ontology.files_sha256 {expected_sha[fname]}")
        if unmapped:
            raise BuildError(f"{unmapped} SNOMED CT isa rows have an atom id not found in MRCONSO")

        in_slice, slice_edges, parents = build_slice(seeds, synthea, edges)
        check_known_pair(parents)
    except BuildError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    snomed_codes = set(aui_code.values())
    seeds_missing = sorted(seeds - snomed_codes, key=_sort_key)
    seeds_inactive = sorted((seeds & snomed_codes) - active, key=_sort_key)
    has_parent = {ch for ch, _ in slice_edges}
    roots = sorted((in_slice & snomed_codes) - has_parent, key=_sort_key)

    rows = []
    for code in sorted(in_slice & snomed_codes, key=_sort_key):
        cui_list = sorted(cuis[code])
        heads = sorted({h for cui in cui_list for h in mesh.get(cui, ())})
        rows.append({"snomed_code": code, "name": name.get(code, ""),
                     "active": "Y" if code in active else "N",
                     "seed": "Y" if code in seeds else "N",
                     "synthea": "Y" if code in synthea else "N",
                     "cuis": " | ".join(cui_list),
                     "mesh_codes": " | ".join(h[0] for h in heads),
                     "mesh_names": " | ".join(h[1] for h in heads)})

    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "slice_concepts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["snomed_code"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(out_dir / "slice_isa.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["child_code", "parent_code"])
        w.writerows(slice_edges)

    summary = {
        "fixture": fixture,
        "seconds": {"mrconso": round(t1 - t0), "mrrel": round(t2 - t1)},
        "sha256_checked": bool(expected_sha),
        "snomed_codes_in_umls": len(snomed_codes),
        "snomed_isa_links": len(edges),
        "isa_rows_suppressed_skipped": skipped_suppressed,
        "seeds": len(seeds),
        "seeds_synthea": len(synthea),
        "seeds_missing": seeds_missing,
        "seeds_inactive": seeds_inactive,
        "slice_concepts": len(rows),
        "slice_isa_links": len(slice_edges),
        "slice_roots": roots,
        "slice_concepts_with_mesh": sum(1 for r in rows if r["mesh_codes"]),
        "known_pair_check": f"{KNOWN_PARENT} is an ancestor of {KNOWN_CHILD}: passed",
        "written": (out_dir.relative_to(REPO_ROOT).as_posix() + "/"),
    }
    (out_dir / "slice_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8",
                                                newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
