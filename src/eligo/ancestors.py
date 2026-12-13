"""Part 3 step 4: the ancestors table, built from the ontology slice (step 3).

For every code in the slice, one row per ancestor (the code itself included, distance 0), so that one
join answers "does this patient code satisfy this rule code?": yes when the rule code is among the
patient code's ancestors. The check only goes upward: a child satisfies its parent, never the reverse.

Reads ontology.build_dir (local, from licensed UMLS content):
    slice_concepts.csv  snomed_code, name, active, seed, synthea, ...
    slice_isa.csv       child_code, parent_code

Checks (the script stops and writes nothing if one fails):
    no link to a missing concept (every child and parent code is in slice_concepts.csv);
    no code is its own parent and there are no loops (a code can never be its own ancestor);
    known child: 44054006 (type 2 diabetes) has 73211009 (diabetes mellitus) and 138875005 (the top of
    SNOMED CT) among its ancestors, and 73211009 does not have 44054006.

Reported: rows, depth, roots, inactive seeds (exact match only), and which Synthea codes have 44054006
among their ancestors (they would satisfy a type 2 diabetes rule through the hierarchy, which the T2D
guard in conditions_v2.csv blocks).

Writes to ontology.build_dir (local only, never committed):
    ancestors.csv          code, ancestor_code, distance (shortest number of "is a" steps)
    ancestors_summary.json

Usage (from the repo root; run src/eligo/ontology.py first):
    python src/eligo/ancestors.py
    python src/eligo/ancestors.py --fixture    # reads and writes tests/fixtures/out/ontology/
"""

import csv
import json
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

T2D, DIABETES, TOP = "44054006", "73211009", "138875005"


class AncestorError(Exception):
    pass


def _sort_key(code):
    return (0, int(code)) if code.isdigit() else (1, code)


def check_links(concepts, edges):
    """No link to a missing concept, and no code that is its own parent."""
    missing = sorted({c for e in edges for c in e if c not in concepts}, key=_sort_key)
    if missing:
        raise AncestorError(f"{len(missing)} code(s) in slice_isa.csv are not in slice_concepts.csv: {missing[:10]}")
    selfs = sorted({ch for ch, p in edges if ch == p}, key=_sort_key)
    if selfs:
        raise AncestorError(f"code(s) listed as their own parent: {selfs[:10]}")


def check_no_loops(concepts, parents):
    """Every code must be reachable from the roots by going down, and none may be its own ancestor."""
    children = defaultdict(set)
    n_parents = {c: len(parents.get(c, ())) for c in concepts}
    for ch, ps in parents.items():
        for p in ps:
            children[p].add(ch)
    todo = deque(c for c, n in n_parents.items() if n == 0)
    done = 0
    while todo:                                   # Kahn's method: a code is done once all its parents are
        c = todo.popleft()
        done += 1
        for ch in children[c]:
            n_parents[ch] -= 1
            if n_parents[ch] == 0:
                todo.append(ch)
    if done != len(concepts):
        stuck = sorted((c for c, n in n_parents.items() if n > 0), key=_sort_key)
        raise AncestorError(f"loop in the 'is a' links: {len(stuck)} code(s) never resolved, e.g. {stuck[:10]}")


def ancestors_with_distance(code, parents):
    """{ancestor: shortest distance}, the code itself at distance 0."""
    dist, todo = {code: 0}, deque([code])
    while todo:
        c = todo.popleft()
        for p in parents.get(c, ()):
            if p not in dist:
                dist[p] = dist[c] + 1
                todo.append(p)
    return dist


def build(concepts, edges):
    check_links(concepts, edges)
    parents = defaultdict(set)
    for ch, p in edges:
        parents[ch].add(p)
    check_no_loops(concepts, parents)
    table = {c: ancestors_with_distance(c, parents) for c in concepts}
    if T2D in table:
        if DIABETES not in table[T2D] or TOP not in table[T2D]:
            raise AncestorError(f"known child failed: {T2D} does not reach {DIABETES} and {TOP}")
        if DIABETES in table and T2D in table[DIABETES]:
            raise AncestorError(f"known child failed: {T2D} is an ancestor of {DIABETES} (direction reversed)")
    return table, parents


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    build_dir = (REPO_ROOT / params["data"]["fixture_dir"] / "out" / "ontology" if fixture
                 else REPO_ROOT / params["ontology"]["build_dir"])
    for name in ("slice_concepts.csv", "slice_isa.csv"):
        if not (build_dir / name).exists():
            sys.exit(f"STOP: {build_dir / name} not found. Run src/eligo/ontology.py"
                     f"{' --fixture' if fixture else ''} first.")

    rows = _read(build_dir / "slice_concepts.csv")
    concepts = {r["snomed_code"] for r in rows}
    edges = [(r["child_code"], r["parent_code"]) for r in _read(build_dir / "slice_isa.csv")]
    try:
        table, parents = build(concepts, edges)
    except AncestorError as e:
        sys.exit(f"STOP: {e}. Nothing written.")

    with open(build_dir / "ancestors.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "ancestor_code", "distance"])
        for code in sorted(table, key=_sort_key):
            for anc, d in sorted(table[code].items(), key=lambda kv: (kv[1], _sort_key(kv[0]))):
                w.writerow([code, anc, d])

    synthea = {r["snomed_code"] for r in rows if r["synthea"] == "Y"}
    inactive_seeds = sorted((r["snomed_code"] for r in rows if r["seed"] == "Y" and r["active"] == "N"),
                            key=_sort_key)
    depth = {c: max(d.values()) for c, d in table.items()}
    summary = {
        "fixture": fixture,
        "concepts": len(concepts),
        "isa_links": len(edges),
        "ancestor_rows": sum(len(d) for d in table.values()),
        "roots": sorted((c for c in concepts if not parents.get(c)), key=_sort_key),
        "inactive_seeds_exact_match_only": inactive_seeds,
        "max_depth": max(depth.values()) if depth else 0,
        "codes_with_more_than_one_parent": sum(1 for c in concepts if len(parents.get(c, ())) > 1),
        "known_child_check": f"{T2D} reaches {DIABETES} and {TOP}; not the reverse: passed",
        "synthea_codes_under_t2d": sorted((c for c in synthea if c != T2D and T2D in table.get(c, {})),
                                          key=_sort_key),
        "written": (build_dir / "ancestors.csv").relative_to(REPO_ROOT).as_posix(),
    }
    (build_dir / "ancestors_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8",
                                                      newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
