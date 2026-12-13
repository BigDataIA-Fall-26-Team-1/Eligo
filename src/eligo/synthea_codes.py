"""Part 3 step 2: list every SNOMED CT condition code the Synthea jar can generate.

A Synthea module is a JSON file under modules/ inside the jar (submodules sit in subfolders). Each
step of a module is a "state" with a "type". Only a ConditionOnset state writes a row to the
patient's conditions.csv, so codes are collected from ConditionOnset states only. The same code can
also appear in other states (for example a Death state names the cause of death); those are skipped.

Why: matching counts "not in record" as absent, which is fair only for conditions Synthea can
generate. The ontology slice (step 3) and every new mapping row (step 7) are limited to this list.

The jar is read as a zip, without unzipping. Before reading, the jar's SHA-256 must equal
patients.jar_sha256 in params.yaml (the jar that generated data/patients).

Checks, printed at the end:
    every code in the condition mapping (patients.conditions_mapping) is in the list;
    every condition code our living patients have is in the list (any that is not is listed).
A mapping code missing from the list stops the real run with exit code 1.

Patients: for each code, the number of distinct living patients with that code (any record, active
or not). Totals only; no patient id is written.

Writes ontology.synthea_codes (mappings/synthea_condition_codes.csv) with LF line endings:
    snomed_code, description, modules, condition_onset_states, living_patients

Usage (from the repo root):
    python src/eligo/synthea_codes.py              # the real jar (ontology.synthea_jar) and data/patients
    python src/eligo/synthea_codes.py --fixture    # a tiny jar built in memory from tests/fixtures/synthea/modules
                                                   # and tests/fixtures/patients; writes tests/fixtures/out/
"""

import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

SNOMED = "SNOMED-CT"
COLUMNS = ["snomed_code", "description", "modules", "condition_onset_states", "living_patients"]


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def module_names(zf):
    """Every module JSON file in the jar: modules/<name>.json and modules/<folder>/<name>.json."""
    return sorted(n for n in zf.namelist() if n.startswith("modules/") and n.endswith(".json"))


def condition_codes(zf):
    """code -> {'descriptions': set, 'modules': set, 'states': int}, from ConditionOnset states only."""
    out = defaultdict(lambda: {"descriptions": set(), "modules": set(), "states": 0})
    for name in module_names(zf):
        module = json.loads(zf.read(name).decode("utf-8"))
        for state in (module.get("states") or {}).values():
            if not isinstance(state, dict) or state.get("type") != "ConditionOnset":
                continue
            for c in state.get("codes") or []:
                if c.get("system") != SNOMED or not c.get("code"):
                    continue
                entry = out[str(c["code"]).strip()]
                entry["descriptions"].add((c.get("display") or "").strip())
                entry["modules"].add(name)
                entry["states"] += 1
    return dict(out)


def living_patients_per_code(patients, conditions):
    """code -> number of distinct living patients (no DEATHDATE) with any record of that code."""
    alive = {p["Id"] for p in patients if not p.get("DEATHDATE")}
    seen = defaultdict(set)
    for c in conditions:
        if c["PATIENT"] in alive:
            seen[c["CODE"].strip()].add(c["PATIENT"])
    return {code: len(ids) for code, ids in seen.items()}


def rows_for_csv(codes, living):
    return [{"snomed_code": code,
             "description": " | ".join(sorted(d for d in v["descriptions"] if d)),
             "modules": " | ".join(sorted(v["modules"])),
             "condition_onset_states": v["states"],
             "living_patients": living.get(code, 0)}
            for code, v in sorted(codes.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else kv[0])]


def mapping_codes(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {r["snomed_code"].strip() for r in csv.DictReader(f)}


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fixture_jar(modules_dir):
    """A tiny jar (zip) in memory: every *.json under modules_dir is stored as modules/<relative path>."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for p in sorted(modules_dir.rglob("*.json")):
            zf.writestr("modules/" + p.relative_to(modules_dir).as_posix(), p.read_bytes())
        zf.writestr("not_a_module/settings.json", b'{"states": {}}')   # outside modules/: must be ignored
    buf.seek(0)
    return buf


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    pp, onto = params["patients"], params["ontology"]
    fx = REPO_ROOT / params["data"]["fixture_dir"]

    if fixture:
        jar = fixture_jar(fx / "synthea" / "modules")
        pdir = fx / "patients"
        out_path = fx / "out" / "synthea_condition_codes.csv"
    else:
        jar = REPO_ROOT / onto["synthea_jar"]
        if not jar.exists():
            sys.exit(f"STOP: {onto['synthea_jar']} not found. Run: dvc pull data/synthea")
        got = sha256_of(jar)
        if got != pp["jar_sha256"]:
            sys.exit(f"STOP: jar SHA-256 {got} is not patients.jar_sha256 {pp['jar_sha256']}.")
        pdir = REPO_ROOT / pp["dir"]
        out_path = REPO_ROOT / onto["synthea_codes"]

    with zipfile.ZipFile(jar) as zf:
        n_modules = len(module_names(zf))
        codes = condition_codes(zf)

    patients = _read_csv(pdir / "patients.csv")
    living = living_patients_per_code(patients, _read_csv(pdir / "conditions.csv"))
    rows = rows_for_csv(codes, living)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")   # LF, like every committed CSV
        w.writeheader()
        w.writerows(rows)

    mapped = mapping_codes(REPO_ROOT / pp["conditions_mapping"])
    missing_mapping = sorted(mapped - set(codes))
    patient_not_in_list = sorted(set(living) - set(codes))
    print(json.dumps({
        "fixture": fixture,
        "module_files": n_modules,
        "condition_onset_states": sum(v["states"] for v in codes.values()),
        "distinct_codes": len(codes),
        "codes_with_living_patients": sum(1 for r in rows if r["living_patients"] > 0),
        "living_patients": sum(1 for p in patients if not p.get("DEATHDATE")),
        "patient_codes": len(living),
        "patient_codes_not_in_list": patient_not_in_list,
        "mapping_codes": len(mapped),
        "mapping_codes_not_in_list": missing_mapping,
        "written": out_path.relative_to(REPO_ROOT).as_posix(),
    }, indent=2))
    if missing_mapping and not fixture:
        sys.exit(f"STOP: {len(missing_mapping)} mapping code(s) are not generated by this jar: {missing_mapping}")


if __name__ == "__main__":
    main()
