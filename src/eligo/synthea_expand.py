"""Part 5: add condition-targeted Synthea patients next to the original 50, then merge them into data/patients/csv.

Why: the wide sample's trials ask about conditions none of the original 50 living patients have
(reports/patient_targets.csv). Each batch in params.yaml patients.expansion.batches is one Synthea run with a "keep"
module that keeps only living patients who have at least one of the batch's condition codes. The original 50 are
never regenerated, so their patient IDs, and everything that names them, stay valid.

Layout (all inside data/patients, which DVC tracks with `dvc add data/patients`):
    data/patients/csv_base/            the original Synthea CSVs (copied from csv/ on the first run, then left alone)
    data/patients/batches/<name>/      keep.json and that batch's own Synthea output (csv/)
    data/patients/csv/                 rebuilt every run: csv_base plus every batch, one file per Synthea table
Merging: each table is the base rows followed by each batch's rows, same header. Reference tables shared by all runs
(organizations, providers, payers) keep the first row for each Id (the runs share the clinician seed, so they name
the same organizations; only their usage totals differ). An Id that comes from more than one run in any other table is reported, never overwritten
(an Id repeated within one run is normal for some tables, such as imaging_studies).

Writes reports/patient_expansion.json: per batch the seed, codes, living patients kept and how many of them have each
code; and the totals after the merge.

A batch may set its own max_attempts (Synthea's attempts per kept patient); otherwise
patients.expansion.max_attempts_to_keep_patient applies. Top-up batches for a short condition use a new name and seed.

Usage (from the repo root; needs Java and data/synthea from `dvc pull data/synthea.dvc`):
    python src/eligo/synthea_expand.py --generate     # run every batch that has no output yet, then merge
    python src/eligo/synthea_expand.py --generate --only hiv   # one batch (rerun after deleting its folder)
    python src/eligo/synthea_expand.py                # merge and report only, no Synthea run
    python src/eligo/synthea_expand.py --dry-run      # print the Synthea commands, change nothing
"""

import argparse
import csv
import json
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from eligo.config import load_params  # noqa: E402

JAR = "data/synthea/synthea-with-dependencies.jar"
SHARED_TABLES = {"organizations.csv", "providers.csv", "payers.csv"}
csv.field_size_limit(min(sys.maxsize, 2**31 - 1))   # Windows: C long is 32-bit, so sys.maxsize overflows there


def keep_module(name, codes):
    """Synthea keep module (the format of Synthea's own keep_modules/keep_diabetes.json): keep a patient who has
    any of the codes as an active condition at the end of the simulation."""
    conditions = [{"condition_type": "Active Condition",
                   "codes": [{"system": "SNOMED-CT", "code": str(c), "display": str(c)}]} for c in codes]
    return {"name": f"Eligo keep: {name}", "gmf_version": 2, "states": {
        "Initial": {"type": "Initial", "name": "Initial", "conditional_transition": [
            {"transition": "Keep", "condition": {"condition_type": "Or", "conditions": conditions}},
            {"transition": "Terminal"}]},
        "Terminal": {"type": "Terminal", "name": "Terminal"},
        "Keep": {"type": "Terminal", "name": "Keep"}}}


def synthea_command(p, batch, batch_dir, max_attempts):
    """The Synthea run for one batch: the original run's settings (params.yaml patients), the batch's own seed and
    size, its keep module, living patients only."""
    return ["java", "-jar", str(REPO_ROOT / JAR), "-s", str(batch["seed"]), "-cs", str(p["clinician_seed"]),
            "-p", str(batch["population"]), "-r", str(p["reference_date"]).replace("-", ""), "-a", p["age_range"],
            "-k", str(batch_dir / "keep.json"),
            "--generate.only_alive_patients=true", f"--generate.max_attempts_to_keep_patient={max_attempts}",
            "--exporter.csv.export=true", "--exporter.fhir.export=false",
            f"--exporter.baseDirectory={batch_dir}/", p["state"]]


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        return header, list(r)


def merge(base_dir, batch_dirs, out_dir):
    """Rebuild out_dir from base_dir plus each batch's csv/. Returns {table: rows written} and problems."""
    problems, written = [], {}
    tmp = out_dir.with_name(out_dir.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    for table in sorted(p.name for p in base_dir.glob("*.csv")):
        header, rows = read_rows(base_dir / table)
        id_col = header.index("Id") if "Id" in header else None
        sources = defaultdict(set)   # Id -> which runs it came from (some tables repeat an Id within one run)
        if id_col is not None:
            for r in rows:
                sources[r[id_col]].add("base")
        seen = {r[id_col] for r in rows} if table in SHARED_TABLES and id_col is not None else None
        for b in batch_dirs:
            path = b / "csv" / table
            if not path.exists():
                continue
            h, extra = read_rows(path)
            if h != header:
                problems.append(f"{b.name}/{table}: header differs from the base; table skipped for this batch")
                continue
            if seen is not None:   # same clinician seed, same organizations: keep the first row for each Id
                extra = [r for r in extra if r[id_col] not in seen]
                seen.update(r[id_col] for r in extra)
            if id_col is not None:
                for r in extra:
                    sources[r[id_col]].add(b.name)
            rows += extra
        clash = [i for i, src in sources.items() if len(src) > 1]
        if clash and table not in SHARED_TABLES:
            problems.append(f"{table}: {len(clash)} Id(s) come from more than one run (first: {clash[0]})")
        with open(tmp / table, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        written[table] = len(rows)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    return written, problems


def living_with_codes(csv_dir, codes):
    """Living patient ids in csv_dir, and for each code the living patients who have it."""
    with open(csv_dir / "patients.csv", newline="", encoding="utf-8") as f:
        living = {r["Id"] for r in csv.DictReader(f) if not (r.get("DEATHDATE") or "").strip()}
    have = defaultdict(set)
    wanted = {str(c) for c in codes}
    with open(csv_dir / "conditions.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["PATIENT"] in living and (not wanted or r["CODE"] in wanted):
                have[r["CODE"]].add(r["PATIENT"])
    return living, have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true", help="run Synthea for batches that have no output yet")
    ap.add_argument("--only", help="the one batch to generate")
    ap.add_argument("--dry-run", action="store_true", help="print the Synthea commands and stop")
    args = ap.parse_args()
    params = load_params()
    p = params["patients"]
    exp = p["expansion"]
    root = REPO_ROOT / Path(p["dir"]).parent             # data/patients
    csv_dir, base_dir = REPO_ROOT / p["dir"], root / "csv_base"
    batches = exp["batches"]
    if args.only and args.only not in {b["name"] for b in batches}:
        sys.exit(f"no batch named {args.only!r} in params.yaml patients.expansion.batches")

    if args.dry_run or args.generate:
        for b in batches:
            if args.only and b["name"] != args.only:
                continue
            bdir = root / "batches" / b["name"]
            cmd = synthea_command(p, b, bdir, b.get("max_attempts", exp["max_attempts_to_keep_patient"]))
            if args.dry_run:
                print(" ".join(cmd))
                continue
            if (bdir / "csv" / "patients.csv").exists():
                print(f"{b['name']}: output exists, not regenerated (delete {bdir} to redo it)")
                continue
            bdir.mkdir(parents=True, exist_ok=True)
            (bdir / "keep.json").write_text(json.dumps(keep_module(b["name"], b["codes"]), indent=2) + "\n")
            print(f"{b['name']}: generating {b['population']} living patients (seed {b['seed']}) ...", flush=True)
            with open(bdir / "synthea.log", "w") as log:
                rc = subprocess.run(cmd, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
            if rc != 0:
                sys.exit(f"{b['name']}: Synthea exited {rc}; see {bdir / 'synthea.log'}")
        if args.dry_run:
            return

    if not base_dir.exists():
        if not (csv_dir / "patients.csv").exists():
            sys.exit(f"{csv_dir} has no patients.csv: run `dvc pull data/patients.dvc` first")
        shutil.copytree(csv_dir, base_dir)
        print(f"kept the original patients in {base_dir.relative_to(REPO_ROOT)}")
    done = [b for b in batches if (root / "batches" / b["name"] / "csv" / "patients.csv").exists()]
    missing = [b["name"] for b in batches if b not in done]
    written, problems = merge(base_dir, [root / "batches" / b["name"] for b in done], csv_dir)

    base_living, _ = living_with_codes(base_dir, [])
    report_batches = []
    for b in done:
        living, have = living_with_codes(root / "batches" / b["name"] / "csv", b["codes"])
        kept = {pid for s in have.values() for pid in s}
        report_batches.append({
            "name": b["name"], "seed": b["seed"], "requested": b["population"], "codes": [str(c) for c in b["codes"]],
            "max_attempts": b.get("max_attempts", exp["max_attempts_to_keep_patient"]),
            "living_patients": len(living), "living_with_a_target_code": len(kept),
            "per_code": {c: len(have.get(c, ())) for c in map(str, b["codes"])}})
        if len(living) < b["population"]:
            problems.append(f"{b['name']}: {len(living)} living patients, {b['population']} requested "
                            f"(Synthea ran out of attempts; raise max_attempts_to_keep_patient or accept it)")
    all_living, _ = living_with_codes(csv_dir, [])
    report = {"base_living_patients": len(base_living), "batches": report_batches,
              "batches_not_generated": missing, "living_patients_after_merge": len(all_living),
              "rows_per_table": written, "problems": problems,
              "settings": {k: p[k] for k in ("seed", "clinician_seed", "reference_date", "age_range", "state",
                                             "jar_sha256")}}
    out = REPO_ROOT / params["paths"]["reports"] / "patient_expansion.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    for rb in report_batches:
        print(f"  {rb['name']:<22} seed {rb['seed']}  living {rb['living_patients']:>3}/{rb['requested']}  "
              f"with a target code {rb['living_with_a_target_code']}")
    print(f"living patients: {len(base_living)} original + added = {len(all_living)} after the merge")
    if missing:
        print("not generated yet: " + ", ".join(missing))
    for pr in problems:
        print("PROBLEM: " + pr)
    print(f"written {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
