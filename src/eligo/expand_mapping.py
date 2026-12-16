"""Part 3 step 8: expand conditions_v2.csv into the codes a patient can actually have.

For every conditions_v2.csv row:
    expand = self      one row: the row's own code (it must be a code Synthea can generate);
    expand = children  one row per code Synthea can generate that has the row's code among its "is a"
                       ancestors (itself included), using the ancestors table from step 4.
Each output row says how the patient code reaches the rule code ("via": the shortest "is a" path, codes
only), so a match can always be explained: "found 88805009 (active), a kind of 84114007".

Checks (the script stops and writes nothing if one fails):
    every row reaches at least one code Synthea can generate;
    type 2 diabetes guard: a row for 44054006 or a type 2 diabetes term expands only to 44054006;
    prediabetes 714628002 is never an expanded patient code;
    history of myocardial infarction 399211009 is never an expanded patient code (never mapped to MI).

Reads: ontology.mapping_v2, ontology.synthea_codes (committed); ontology.build_dir/ancestors.csv and
slice_isa.csv (local). Writes ontology.expanded_mapping (committed: codes and Synthea's own descriptions only):
    rule_term, rule_code, expand, match_on, patient_code, patient_description, distance, via, v2_row

Usage (from the repo root; run ancestors.py first):
    python src/eligo/expand_mapping.py
    python src/eligo/expand_mapping.py --fixture    # tests/fixtures/umls and tests/fixtures/out/ontology
"""

import csv
import sys
from collections import defaultdict, deque
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

T2D, PREDIABETES = "44054006", "714628002"
HISTORY_MI = "399211009"     # History of myocardial infarction (situation): never mapped to MI
T2D_TERMS = {"type 2 diabetes", "type 2 diabetes mellitus", "t2d", "pregestational type 2 diabetes"}
COLUMNS = ["rule_term", "rule_code", "expand", "match_on", "patient_code", "patient_description", "distance",
           "via", "v2_row"]


class ExpandError(Exception):
    pass


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _sort_key(code):
    return (0, int(code)) if code.isdigit() else (1, code)


def shortest_path_up(start, goal, parents):
    """Codes from start up to goal along "is a" links (shortest), e.g. [88805009, 84114007]."""
    prev, todo = {start: None}, deque([start])
    while todo:
        c = todo.popleft()
        if c == goal:
            path = []
            while c is not None:
                path.append(c)
                c = prev[c]
            return path[::-1]
        for p in sorted(parents.get(c, ()), key=_sort_key):
            if p not in prev:
                prev[p] = c
                todo.append(p)
    raise ExpandError(f"no 'is a' path from {start} up to {goal}")


def expand(v2_rows, synthea, ancestor_rows, isa_rows):
    descendants = defaultdict(set)                  # ancestor -> codes at or below it
    for r in ancestor_rows:
        descendants[r["ancestor_code"]].add(r["code"])
    parents = defaultdict(set)
    for r in isa_rows:
        parents[r["child_code"]].add(r["parent_code"])

    out = []
    for n, row in enumerate(v2_rows, start=1):
        term, code, mode = row["rule_term"].strip().lower(), row["snomed_code"].strip(), row["expand"].strip()
        if mode == "self":
            targets = [code] if code in synthea else []
        elif mode == "children":
            targets = sorted((c for c in descendants.get(code, ()) if c in synthea), key=_sort_key)
        else:
            raise ExpandError(f"v2 row {n}: expand must be self or children, not {mode!r}")
        if not targets:
            raise ExpandError(f"v2 row {n} ({term} -> {code}, {mode}) reaches no code Synthea can generate")
        if (code == T2D or term in T2D_TERMS) and targets != [T2D]:
            raise ExpandError(f"v2 row {n} ({term} -> {code}) breaks the type 2 diabetes guard: {targets[:5]}")
        if PREDIABETES in targets:
            raise ExpandError(f"v2 row {n} ({term} -> {code}) would map prediabetes {PREDIABETES}")
        if HISTORY_MI in targets:
            raise ExpandError(f"v2 row {n} ({term} -> {code}) would map history of myocardial infarction "
                              f"{HISTORY_MI}; use a narrower code or expand = self")
        for t in targets:
            path = [t] if t == code else shortest_path_up(t, code, parents)
            out.append({"rule_term": term, "rule_code": code, "expand": mode, "match_on": row["match_on"],
                        "patient_code": t, "patient_description": synthea[t], "distance": len(path) - 1,
                        "via": " > ".join(path), "v2_row": n})
    return out


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    onto = params["ontology"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]
    if fixture:
        v2_csv, synthea_csv = fx / "umls" / "conditions_v2.csv", fx / "umls" / "synthea_condition_codes.csv"
        build_dir, out_path = fx / "out" / "ontology", fx / "out" / "ontology" / "conditions_v2_expanded.csv"
    else:
        v2_csv, synthea_csv = REPO_ROOT / onto["mapping_v2"], REPO_ROOT / onto["synthea_codes"]
        build_dir, out_path = REPO_ROOT / onto["build_dir"], REPO_ROOT / onto["expanded_mapping"]
    for p in (build_dir / "ancestors.csv", build_dir / "slice_isa.csv"):
        if not p.exists():
            sys.exit(f"STOP: {p} not found. Run ontology.py and ancestors.py{' --fixture' if fixture else ''} first.")

    synthea = {r["snomed_code"]: r.get("description", "") for r in _read(synthea_csv)}
    try:
        rows = expand(_read(v2_csv), synthea, _read(build_dir / "ancestors.csv"), _read(build_dir / "slice_isa.csv"))
    except ExpandError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    by_row = defaultdict(int)
    for r in rows:
        by_row[(r["v2_row"], r["rule_term"], r["rule_code"], r["expand"])] += 1
    print(f"{len(rows)} expanded rows from {len(by_row)} conditions_v2.csv rows:")
    for (n, term, code, mode), k in sorted(by_row.items()):
        print(f"  row {n:>2} {term} -> {code} ({mode}): {k} patient code(s)")
    print(f"Wrote {out_path.relative_to(REPO_ROOT).as_posix()}")


if __name__ == "__main__":
    main()
