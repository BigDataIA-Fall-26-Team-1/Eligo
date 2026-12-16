"""Part 4 close-out: results of the wide sample per disease area.

For each disease area of the wide sample (reports/sample_wide_areas.csv), joins:
    trials          the sample trials in that area, by the rule sample_wide.py uses: a mesh row with relation
                    'ancestor' or 'condition' and term = area ("No MeSH term": the trial has no mesh row).
                    A trial can sit in several areas, so the rows do not add up to the sample.
    rule lines      reports/match_summary_wide.csv rule_lines (one value per trial), summed
    crosscheck      reports/agreement_wide.csv: agree / (agree + boundary + disagree + llm_only), the same
                    rate as crosscheck.summarize, for all fields and for sex
    rollups         reports/match_summary_wide.csv: patient x trial pairs per rollup (excluded,
                    possible_needs_info, possible_match, no_rules)
One comparison row follows the areas: the trials with the MeSH term "Diabetes Mellitus, Type 2", the disease
the Synthea patients were generated for. It is not an area and overlaps two of them.

Read-only on every input. Writes reports/area_results_wide.csv and reports/area_results_wide.md.

Usage (from the repo root, real snapshot only):
    python src/eligo/area_results.py
"""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.crosscheck import RATE_OUTCOMES  # noqa: E402

NO_MESH = "No MeSH term"           # sample_wide.NO_MESH
AREA_RELATIONS = ("ancestor", "condition")
ROLLUPS = ("excluded", "possible_needs_info", "possible_match", "no_rules")   # match.ROLLUPS
COMPARISON = "Diabetes Mellitus, Type 2"
COLUMNS = (["area", "kind", "trials", "in_final_sample", "rule_lines", "trials_with_rule_lines",
            "agree_all", "llm_rule_rows_all", "agreement_all", "agree_sex", "llm_rule_rows_sex", "agreement_sex",
            "patient_trial_pairs"] + list(ROLLUPS))


def trial_areas(mesh_rows, nct_ids, terms):
    """mesh_rows: dicts with nct_id, term, relation. -> {term: set of nct_ids} for every term in `terms`,
    plus NO_MESH for the trials with no mesh row at all. Only trials in nct_ids count."""
    ids = set(nct_ids)
    wanted = set(terms)
    out = {t: set() for t in terms}
    with_mesh = set()
    for r in mesh_rows:
        if r["nct_id"] not in ids:
            continue
        with_mesh.add(r["nct_id"])
        if r["relation"] in AREA_RELATIONS and r["term"] in wanted:
            out[r["term"]].add(r["nct_id"])
    out[NO_MESH] = ids - with_mesh
    return out


def _rate(counter):
    den = sum(counter[o] for o in RATE_OUTCOMES)
    return counter["agree"], den, (round(counter["agree"] / den, 4) if den else None)


def area_row(area, trials, summary_rows, agreement_rows, kind="area", in_final_sample=None):
    """trials: the nct_ids of one area. summary_rows: match_summary rows (patient x trial). agreement_rows:
    crosscheck rows (trial x field). -> one output row."""
    rule_lines = {}
    rollups = Counter()
    pairs = 0
    for r in summary_rows:
        if r["nct_id"] in trials:
            rule_lines[r["nct_id"]] = int(r["rule_lines"])
            rollups[r["rollup"]] += 1
            pairs += 1
    every, sex = Counter(), Counter()
    for r in agreement_rows:
        if r["nct_id"] in trials:
            every[r["outcome"]] += 1
            if r["field"] == "sex":
                sex[r["outcome"]] += 1
    agree_all, den_all, rate_all = _rate(every)
    agree_sex, den_sex, rate_sex = _rate(sex)
    return {"area": area, "kind": kind, "trials": len(trials), "in_final_sample": in_final_sample,
            "rule_lines": sum(rule_lines.values()), "trials_with_rule_lines": sum(1 for v in rule_lines.values() if v),
            "agree_all": agree_all, "llm_rule_rows_all": den_all, "agreement_all": rate_all,
            "agree_sex": agree_sex, "llm_rule_rows_sex": den_sex, "agreement_sex": rate_sex,
            "patient_trial_pairs": pairs} | {k: rollups[k] for k in ROLLUPS}


def area_table(summary_rows, agreement_rows, areas_by_term, area_rows, comparison=None):
    """area_rows: reports/sample_wide_areas.csv rows (area, in_final_sample). -> output rows, areas in file
    order, then the comparison term if given."""
    out = [area_row(a["area"], areas_by_term.get(a["area"], set()), summary_rows, agreement_rows,
                    in_final_sample=int(a["in_final_sample"])) for a in area_rows]
    if comparison:
        out.append(area_row(comparison, areas_by_term.get(comparison, set()), summary_rows, agreement_rows,
                            kind="comparison"))
    return out


def _fmt_rate(agree, den, rate):
    return f"{agree:,}/{den:,} = {rate:.3f}" if den else "no LLM rule rows"


def render_md(rows, total, meta):
    md = ["# Wide sample: results per disease area", "",
          f"Snapshot {meta['snapshot_id']}; {meta['trials']:,} trials (`reports/sample_wide.json`), "
          f"{meta['patients']} living Synthea patients; extraction prompt {meta['prompt_version']}. Every number "
          "is measured by `src/eligo/area_results.py` from `reports/sample_wide.json`, "
          "`reports/sample_wide_areas.csv`, `data/flat/<snapshot>/mesh.parquet`, `reports/match_summary_wide.csv` "
          "and `reports/agreement_wide.csv`.", "",
          "How to read it:", "",
          "- A trial is in an area when one of its MeSH conditions or their ancestors is that area (the rule "
          "`src/eligo/sample_wide.py` used to draw the sample). A trial can sit in several areas, so the rows "
          "add up to more than the sample. \"No MeSH term\" holds the trials with no MeSH condition.",
          "- trials reconciles with `in_final_sample` in `reports/sample_wide_areas.csv`: "
          + ("every area matches." if meta["reconciled"] else
             "MISMATCH in " + ", ".join(meta["mismatches"]) + "."),
          "- rule lines: criteria lines that became matchable rules (`rule_lines` in "
          "`reports/match_summary_wide.csv`), summed over the area's trials.",
          "- crosscheck: agree / (agree + boundary + disagree + llm_only), the LLM's age and sex rules against the "
          "registry fields, over rows where the LLM produced a rule (the definition in `src/eligo/crosscheck.py`).",
          "- rollups: patient x trial pairs, each of the patients against each trial in the area.",
          "",
          f"**The {meta['patients']} Synthea patients were generated for the diabetes sample** (`params.yaml` "
          "`patients`), so the rollups outside diabetes say little about how Eligo would screen patients of "
          f"those areas. The comparison row at the end ({COMPARISON}, a MeSH term, not an area) is the closest "
          "to what the patients were built for.", "",
          "| area | trials | rule lines | crosscheck, all fields | crosscheck, sex | pairs | excluded | "
          "possible_needs_info | possible_match | no_rules |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows + [total]:
        name = f"{r['area']} (comparison)" if r["kind"] == "comparison" else r["area"]
        md.append(f"| {name} | {r['trials']:,} | {r['rule_lines']:,} | "
                  f"{_fmt_rate(r['agree_all'], r['llm_rule_rows_all'], r['agreement_all'])} | "
                  f"{_fmt_rate(r['agree_sex'], r['llm_rule_rows_sex'], r['agreement_sex'])} | "
                  f"{r['patient_trial_pairs']:,} | " + " | ".join(f"{r[k]:,}" for k in ROLLUPS) + " |")
    md += ["", "The last row is the whole sample, each trial counted once. Its crosscheck counts equal "
           "`reports/agreement_wide.md`, its rule lines equal the `rule` category in "
           "`reports/extract_stats_wide.json`, and its rollups are every row of `reports/match_summary_wide.csv`."]
    return "\n".join(md) + "\n"


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    args = parse_args(lambda ap: None)
    params = load_params(fixture=args.fixture)
    if params["data"]["use_fixture"]:
        sys.exit("area_results runs on the real snapshot only (the wide sample)")
    import duckdb
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    nct_ids = json.loads((reports / "sample_wide.json").read_text())["nct_ids"]
    area_rows = _read_csv(reports / "sample_wide_areas.csv")
    terms = [a["area"] for a in area_rows if a["area"] != NO_MESH] + [COMPARISON]
    cur = duckdb.connect().execute(
        f"SELECT nct_id, term, relation FROM read_parquet('{(flat / 'mesh.parquet').as_posix()}')")
    mesh = [dict(zip(("nct_id", "term", "relation"), r)) for r in cur.fetchall()]
    by_term = trial_areas(mesh, nct_ids, terms)
    summary = _read_csv(reports / "match_summary_wide.csv")
    agreement = _read_csv(reports / "agreement_wide.csv")
    rows = area_table(summary, agreement, by_term, area_rows, comparison=COMPARISON)
    total = area_row("All trials (each once)", set(nct_ids), summary, agreement, kind="total")
    mismatches = [r["area"] for r in rows if r["kind"] == "area" and r["trials"] != r["in_final_sample"]]
    with open(reports / "area_results_wide.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows + [total])
    meta = {"snapshot_id": snapshot_id, "trials": len(nct_ids), "patients": len({r["patient_id"] for r in summary}),
            "prompt_version": params["llm"]["prompt_version"], "reconciled": not mismatches,
            "mismatches": mismatches}
    (reports / "area_results_wide.md").write_text(render_md(rows, total, meta), encoding="utf-8")
    print(json.dumps({"areas": len(rows) - 1, "reconciled": not mismatches, "mismatches": mismatches,
                      "total": total}, indent=2))


if __name__ == "__main__":
    main()
