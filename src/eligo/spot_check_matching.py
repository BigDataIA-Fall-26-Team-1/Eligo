"""Hand spot-check of excluded patient-trial pairs.

  python src/eligo/spot_check_matching.py --make       # writes reports/spot_check_matching.csv to fill in
  python src/eligo/spot_check_matching.py --summarise  # reads the filled file, writes reports/spot_check_matching.md

Selection is deterministic: excluded pairs ordered by md5(patient_id + nct_id), at most one pair per trial
first (so one pediatric trial cannot fill the sample), then topped up in the same order. --make never
overwrites a file that already exists, so filled-in verdicts are never lost.

A person fills two columns per row: verdict (one of VERDICTS) and reviewer_note.
"""

import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo import demo_data as dd  # noqa: E402

SAMPLE_SIZE = 20
VERDICTS = {
    "correct": "the exclusion follows from the criterion and the patient record",
    "wrong_extraction": "the rule does not say what the criterion line says (value, unit, field or polarity)",
    "wrong_section": "inclusion and exclusion are swapped, or the line is not a patient criterion",
    "wrong_patient_fact": "the patient fact used (age, sex, condition) is wrong",
    "wrong_logic": "rule and fact are right, but the pass/fail decision is wrong",
    "unsure": "cannot decide from the text and record; explain in reviewer_note",
}
OUT_CSV = "spot_check_matching.csv"
OUT_MD = "spot_check_matching.md"


def _key(pid, nct):
    return hashlib.md5(f"{pid}{nct}".encode()).hexdigest()


def select_pairs(summary, n=SAMPLE_SIZE):
    ex = summary[summary["rollup"] == "excluded"][["patient_id", "nct_id"]].copy()
    ex["k"] = [_key(p, t) for p, t in zip(ex["patient_id"], ex["nct_id"])]
    ex = ex.sort_values("k", ignore_index=True)
    first = ex.drop_duplicates("nct_id")
    rest = ex[~ex.index.isin(first.index)]
    return pd.concat([first, rest]).head(n)[["patient_id", "nct_id"]].reset_index(drop=True)


def build_sheet(pairs, results, patients, criteria):
    """One row per failing rule of each selected pair, with everything a reviewer needs."""
    fails = results[results["outcome"] == "fail"].merge(pairs, on=["patient_id", "nct_id"])
    rows = fails.merge(patients[["Id", "short_id", "age", "sex"]], left_on="patient_id", right_on="Id", how="left")
    rows = rows.merge(criteria[["nct_id", "line_no", "section", "raw_text"]], on=["nct_id", "line_no"], how="left")
    rows["pair"] = rows["short_id"] + " / " + rows["nct_id"]
    rows["verdict"] = ""
    rows["reviewer_note"] = ""
    cols = ["pair", "patient_id", "nct_id", "age", "sex", "line_no", "section", "raw_text", "field",
            "source_span", "reason", "verdict", "reviewer_note"]
    return rows[cols].sort_values(["pair", "line_no"], ignore_index=True)


def summarise(sheet):
    """Pair-level verdict: a pair is correct only if every failing rule in it is marked correct."""
    bad = sheet[~sheet["verdict"].isin(VERDICTS)]
    if len(bad):
        raise SystemExit(f"{len(bad)} rows have an empty or unknown verdict; allowed: {sorted(VERDICTS)}")
    per_pair = sheet.groupby("pair")["verdict"].agg(lambda v: "correct" if (v == "correct").all()
                                                    else next(x for x in v if x != "correct"))
    return per_pair.value_counts().to_dict(), len(per_pair), int((per_pair == "correct").sum())


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--make", action="store_true")
    g.add_argument("--summarise", action="store_true")
    args = ap.parse_args()

    from eligo.config import load_params
    params = load_params()
    reports = REPO_ROOT / params["paths"]["reports"]
    out = reports / OUT_CSV

    if args.make:
        if out.exists():
            raise SystemExit(f"{out} already exists; not overwriting filled verdicts")
        import duckdb
        summary = pd.read_csv(reports / "match_summary.csv")
        results = pd.read_csv(reports / "match_results.csv")
        from datetime import date
        pp = params["patients"]
        ref = date.fromisoformat(str(pp["reference_date"]))
        patients = pd.DataFrame(dd.living_patients(dd.read_csv_dicts(REPO_ROOT / pp["dir"] / "patients.csv"), ref))
        snap = dd.read_json(reports / "manifest.json")["snapshot_id"]
        pairs = select_pairs(summary)
        ids = ", ".join(f"'{i}'" for i in pairs["nct_id"].unique())
        crit = duckdb.sql(f"SELECT nct_id, line_no, section, raw_text FROM read_parquet("
                          f"'{REPO_ROOT / params['paths']['flat'] / snap / 'criteria_lines.parquet'}') "
                          f"WHERE nct_id IN ({ids})").df()
        sheet = build_sheet(pairs, results, patients, crit)
        sheet.to_csv(out, index=False, lineterminator="\n")
        print(f"Wrote {out.relative_to(REPO_ROOT)}: {len(pairs)} pairs, {sheet['nct_id'].nunique()} trials, "
              f"{len(sheet)} failing rules to check")
    else:
        sheet = pd.read_csv(out, dtype=str, keep_default_na=False)
        counts, n_pairs, n_ok = summarise(sheet)
        lines = ["# Spot check: excluded patient-trial pairs", "",
                 f"Checked by hand: {n_pairs} excluded pairs ({len(sheet)} failing rules), selected by "
                 "md5(patient_id + nct_id), at most one pair per trial first.", "",
                 f"**Exclusions correct: {n_ok} of {n_pairs}.** A pair counts as correct only if every failing "
                 "rule in it is correct.", "", "| Verdict | Pairs |", "| --- | --- |"]
        lines += [f"| {k} | {v} |" for k, v in sorted(counts.items())]
        lines += ["", "Verdict meanings: " + "; ".join(f"{k} = {v}" for k, v in VERDICTS.items()) + ".",
                  "", f"Source: reports/{OUT_CSV}"]
        (reports / OUT_MD).write_text("\n".join(lines) + "\n")
        print(f"Exclusions correct: {n_ok} of {n_pairs}. Wrote reports/{OUT_MD}")


if __name__ == "__main__":
    main()
