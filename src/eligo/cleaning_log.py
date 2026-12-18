"""Part 2: build the cleaning log from the flattened tables.

For every cleaning rule or transformation in flatten.py, counts the rows it
affected (DuckDB over the Parquet files), confirms the named real example is
actually affected, and writes reports/cleaning_log.csv and docs/cleaning_log.md.
Exits with code 1 if an example does not show the artifact.

Usage (from the repo root):
    python src/eligo/cleaning_log.py
"""

import csv
import json
import sys
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

# Each rule: what motivated it, a real example, how to count it, how to confirm the example.
RULES = [
    {
        "rule": "markdown_unescape",
        "table": "criteria_lines",
        "artifact": "Criteria text carries markdown escapes such as \\> \\< \\[ \\] \\& before punctuation.",
        "action": "clean_text drops the backslash; raw_text is kept unchanged.",
        "example": "NCT03183115",
        "where": r"regexp_matches(raw_text, '\\[^\w\s]')",
        "test": "test_clean_line_removes_escapes_and_markers",
    },
    {
        "rule": "bullet_marker_strip",
        "table": "criteria_lines",
        "artifact": "Criterion lines start with '* ', '- ', '1. ' or '1) ' markers that are layout, not content.",
        "action": "clean_text drops the leading marker; kind records which marker style was used.",
        "example": "NCT05367635",
        "where": "kind IN ('star', 'nested_star', 'numbered', 'other_bullet')",
        "test": "test_clean_line_removes_escapes_and_markers",
    },
    {
        "rule": "heading_variant_normalization",
        "table": "criteria_lines",
        "artifact": "Headings appear with Turkish dotted/dotless i, bullets, numbers, escaped bold, "
                    "full-width colons and qualifier words.",
        "action": "Headings are normalised before matching, so section is always inclusion, exclusion or none.",
        "example": "NCT07060235",
        "where": r"kind = 'heading' AND NOT (regexp_matches(trim(raw_text), '^[ -~]*$') "
                 r"AND regexp_matches(lower(trim(raw_text)), '^(inclusion|exclusion)( criteria)?\s*:?$'))",
        "test": "test_heading_variants_from_real_data",
    },
    {
        "rule": "non_inclusion_as_exclusion",
        "table": "criteria_lines",
        "artifact": "'Non-inclusion criteria' (French usage) means exclusion criteria.",
        "action": "Section is set to exclusion; qualifier keeps 'non-inclusion' as evidence.",
        "example": "NCT05893030",
        "where": "kind = 'heading' AND section_qualifier LIKE 'non-inclusion%'",
        "test": "test_non_inclusion_means_exclusion_and_no_criteria_is_a_statement",
    },
    {
        "rule": "none_declared_statement",
        "table": "criteria_lines",
        "artifact": "'No exclusion criteria' is a statement that there are none, not a heading over criteria.",
        "action": "Labelled with qualifier none_declared, so zero rules for that section is correct, not a gap.",
        "example": "NCT06610045",
        "where": "kind = 'heading' AND section_qualifier = 'none_declared'",
        "test": "test_non_inclusion_means_exclusion_and_no_criteria_is_a_statement",
    },
    {
        "rule": "population_qualifier_kept",
        "table": "criteria_lines",
        "artifact": "Some headings carry a qualifier saying which group the criteria apply to: other people "
                    "(caregivers, donors, healthy volunteers), one cohort or study arm, or another label.",
        "action": "The qualifier is stored in section_qualifier for every line under the heading, so later "
                  "stages can keep non-patient and cohort-only criteria out of patient matching. Rows "
                  "affected counts criterion lines under any qualifier except 'key', 'main', 'general' and "
                  "none_declared, not only caregiver or donor headings.",
        "example": None,  # filled from the data below: first trial with a 'caregiver' heading
        "example_sql": "SELECT min(nct_id) FROM criteria_lines WHERE kind = 'heading' "
                       "AND section_qualifier = 'caregiver'",
        "where": "kind <> 'heading' AND section_qualifier IS NOT NULL "
                 "AND section_qualifier NOT IN ('key', 'main', 'general', 'none_declared')",
        "test": "test_heading_variants_from_real_data",
    },
    {
        "rule": "age_to_years",
        "table": "trials",
        "artifact": "Ages are text with a unit ('20 Years', '6 Months', '12 Hours').",
        "action": "min_age_years and max_age_years hold the age in years; the raw text is kept.",
        "example": "NCT03183115",
        "where": "min_age_raw IS NOT NULL OR max_age_raw IS NOT NULL",
        "test": "test_parse_age_units",
    },
    {
        "rule": "max_age_unbounded",
        "table": "trials",
        "artifact": "A missing maximumAge means no upper age limit, not an unknown limit.",
        "action": "max_age_unbounded is true and max_age_years is null, so matching treats it as no limit.",
        "example": "NCT07584135",
        "where": "max_age_unbounded",
        "test": "test_extract_study_skips_contacts_and_flags_unbounded_age",
    },
]

NOT_INGESTED = (
    "Contact details of people (location contacts, central contacts, overall officials) are never "
    "read by flatten.py: they are not needed for screening (data minimisation). "
    "Test: test_extract_study_skips_contacts_and_flags_unbounded_age."
)


def main():
    args = parse_args()
    params = load_params(fixture=args.fixture)
    reports = REPO_ROOT / params["paths"]["reports"]
    snap = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snap
    con = duckdb.connect()
    for t in ("trials", "criteria_lines"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{flat / (t + '.parquet')}')")

    out, failed = [], []
    for r in RULES:
        example = r["example"] or con.execute(r["example_sql"]).fetchone()[0]
        affected = con.execute(f"SELECT count(*) FROM {r['table']} WHERE {r['where']}").fetchone()[0]
        hit = con.execute(f"SELECT count(*) FROM {r['table']} WHERE nct_id = ? AND ({r['where']})",
                          [example]).fetchone()[0] if example else 0
        if not hit:
            failed.append(r["rule"])
        out.append({"rule": r["rule"], "table": r["table"], "artifact": r["artifact"],
                    "action": r["action"], "example_nct_id": example,
                    "example_rows_affected": hit, "rows_affected": affected,
                    "test": r["test"], "snapshot_id": snap})

    with open(reports / "cleaning_log.csv", "w", newline="", encoding="utf-8") as f:
        # LF, not the csv default CRLF: Git stores LF, and dvc.lock must hash the same bytes a fresh clone gets
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(out)

    docs = REPO_ROOT / params["paths"]["docs"]
    docs.mkdir(exist_ok=True)
    md = [f"# Cleaning log (snapshot {snap})", "",
          "Generated by `src/eligo/cleaning_log.py`. Every count is computed from the Parquet files; "
          "every example was checked to show the artifact.", ""]
    for r in out:
        md += [f"## {r['rule']}", "",
               f"**Artifact.** {r['artifact']} **Action.** {r['action']} "
               f"**Rows affected:** {r['rows_affected']:,} in `{r['table']}`. "
               f"**Example:** {r['example_nct_id']} ({r['example_rows_affected']} rows). "
               f"**Test:** `{r['test']}`.", ""]
    md += ["## Not ingested", "", NOT_INGESTED, ""]
    (docs / "cleaning_log.md").write_text("\n".join(md))

    for r in out:
        print(f"{r['rule']:<32} rows={r['rows_affected']:>12,}  example={r['example_nct_id']} "
              f"({r['example_rows_affected']})")
    if failed:
        sys.exit(f"Examples that do not show their artifact: {failed}")


if __name__ == "__main__":
    main()
