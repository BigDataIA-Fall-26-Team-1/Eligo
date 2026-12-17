"""Chia sample: every Chia trial in our snapshot, for the section 6 fallback (docs/evaluation_plan.md).

The Chia NCT ids come from the local, git-ignored download (data/external/chia/without_scope file names). The
committed reports/sample_chia.json lists the selected ids, so `extract.py --scope chia` and everything after it
reproduce without the Chia download. This is a plain script, not a DVC stage, because Chia is not in DVC.

Selection: every Chia trial whose nct_id is in data/flat/<snapshot>/trials.parquet, sorted by nct_id. The json also
counts, in the selected trials, the non-blank Chia lines and those that equal one of our clean_text lines of the
same trial after lowercasing and collapsing whitespace (the section 6 alignment rule).

Usage (from the repo root):
    python src/eligo/sample_chia.py            # writes reports/sample_chia.json
    python src/eligo/sample_chia.py --fixture  # constructed fixture: tests/fixtures/chia/out/sample_chia.json
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.eval_chia import (CHIA_DIR, CITATION, FIXTURE_DIR, VARIANT, InputError, _ids, _reader,  # noqa: E402
                             align_trial, chia_lines, load_chia, query, rel)

SELECTION = "every Chia trial whose nct_id is in the snapshot's trials table, sorted by nct_id"


def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    return {"chia": root / "brat", "trials": root / "trials.csv", "lines": root / "criteria_lines.csv",
            "out": root / "out" / "sample_chia.json", "snapshot_id": "FIXTURE",
            "note": "constructed fixture, not Chia"}


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    snap = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snap
    return {"chia": CHIA_DIR, "trials": flat / "trials.parquet", "lines": flat / "criteria_lines.parquet",
            "out": reports / "sample_chia.json", "snapshot_id": snap,
            "note": "local, git-ignored"}


def build(paths):
    d = Path(paths["chia"]) / VARIANT
    if not d.is_dir() or not any(d.glob("*.ann")):
        raise InputError(f"Chia not found: {rel(d)} (unzip chia_without_scope.zip there; it is git-ignored and "
                         "never committed)")
    for k in ("trials", "lines"):
        if not Path(paths[k]).exists():
            raise InputError(f"missing {rel(paths[k])} (run `dvc pull data/flat`)")
    docs = load_chia(d)
    chia_ids = sorted(docs)
    selected = sorted(r[0] for r in query(f"SELECT DISTINCT nct_id FROM {_reader(paths['trials'])} "
                                          f"WHERE nct_id IN ({_ids(chia_ids)})"))
    ours = {}
    for nct, ln, sec, ct in query(f"SELECT nct_id, CAST(line_no AS INTEGER), section, clean_text "
                                  f"FROM {_reader(paths['lines'])} WHERE nct_id IN ({_ids(selected)})"):
        ours.setdefault(nct, []).append((ln, sec, ct))
    aligned = trials_aligned = nonblank = 0
    for nct in selected:
        lines = chia_lines(docs[nct])
        nonblank += len(lines)
        a, _ = align_trial(lines, ours.get(nct, []))
        aligned += len(a)
        trials_aligned += bool(a)
    return {"snapshot_id": paths["snapshot_id"],
            "source": f"{rel(d)} ({paths['note']}); {CITATION}",
            "selection": SELECTION,
            "chia_trials": len(chia_ids),
            "not_in_snapshot": sorted(set(chia_ids) - set(selected)),
            "criteria_lines": sum(len(v) for v in ours.values()),
            "chia_lines_in_selected": nonblank,
            "chia_lines_aligned_exact": aligned,
            "trials_with_aligned_lines": trials_aligned,
            "selected": len(selected),
            "nct_ids": selected}


def write(paths, out):
    p = Path(paths["out"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    args = parse_args()
    try:
        paths = fixture_paths() if args.fixture else real_paths(load_params())
        out = build(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    write(paths, out)
    print(json.dumps({k: v for k, v in out.items() if k != "nct_ids"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
