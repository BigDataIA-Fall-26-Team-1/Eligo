# Eligo: what each PR built and what we learned

One section per merged PR, in merge order. PR numbers and merge dates are **unconfirmed** here (check GitHub).
Numbers are measured from the file named next to them. Numbers seen only during development, and no longer in a
repo file, are marked "development run only".

## 1. Part 0: repo setup and DVC remote

**Built:** repo layout, pinned `requirements.txt`, `params.yaml`, `.gitignore`, DVC with the S3 remote `eligo-dvc`
(us-east-2), profile stored in `.dvc/config.local` (not committed).

**Learned:** the first `.gitignore` rule (`/data/*` with `!/data/*.dvc`) let Git see `.dvc` files but hid them from
DVC, so `dvc status -c` reported "no data tracked". Fixed in Part 1 by ignoring each data folder by name.

**Reproduce:** clone, create the venv, `pip install -r requirements.txt`, `dvc remote list`.

## 2. Part 1: acquisition and reconciliation

**Built:** `src/eligo/acquire.py` (paging with `nextPageToken`, retries on timeouts, 429 and 5xx, resume, raw bytes
saved, hashed manifest) and `src/eligo/reconcile.py` (seven checks, files re-hashed).

**Results (measured):** 613,955 studies, 614 pages, 10,640,562,479 bytes, 0 duplicates, 0 missing IDs
(`reports/manifest.json`); `totalCount` and stats `totalStudies` both 613,955 (`reports/manifest.json`); 7 of 7
checks pass (`reports/reconcile.json`). A request for 1,001 per page returned 1,000, byte-identical to a request for
1,000 (`data/sample/ctgov_pagesize_1000_2026-11-30.json`, `..._1001_...`).

**Learned:** the OpenAPI spec URL from a third-party page returned 404, so the page-size cap was measured instead of
read from documentation. Capturing the stats count in the same run made the reconciliation gap exactly zero.

**Reproduce:** `dvc pull`, then `python src/eligo/reconcile.py`.

## 3. Part 2: transformation, audit and cleaning log

**Built:** `src/eligo/flatten.py` (five tables, lossless split, `raw_text` and `clean_text`, ages to years,
unbounded max age, no contact details read), `src/eligo/audit_flatten.py`, `src/eligo/cleaning_log.py`,
`tests/test_flatten.py`.

**Results (measured):** trials 613,955, conditions 1,107,012, mesh 4,443,827, criteria_lines 12,088,069, sites
3,570,426, 0 lossless failures (`reports/flatten_stats.json`); 25 of 25 audit checks pass
(`reports/audit_flatten.json`); 8 cleaning rules, each with a verified example (`reports/cleaning_log.csv`).

**Learned:**
- Headings written with the Turkish dotted capital I produced odd section labels such as "i̇nclusion" in the first
  version (163 lines: development run only). Fixed by normalising headings first.
- Headings with bullets, numbers, qualifiers, full-width colons or escaped bold were missed at first. Trials with
  criteria but no detected heading fell from 25,537 to 18,679 to 18,622 across fixes (earlier values: development
  runs only; final value in `reports/audit_flatten.json`).
- "Non inclusion criteria" means exclusion criteria; "No exclusion criteria" is a statement, not a heading.
- DuckDB `lower()` and Python `str.lower()` treat the Turkish dotted I differently, so the first cleaning-log count
  for heading variants was too low (49,120, development run only; correct value 49,137 in `reports/cleaning_log.csv`).
- The cleaning log verifies that every named example actually shows its artifact, which caught that query bug.
- 845,054 lines contain a backslash (`reports/audit_flatten.json`); 843,775 are escapes before punctuation
  (`reports/cleaning_log.csv`). The difference is backslashes before letters, digits or spaces, left unchanged.

**Reproduce:** `dvc pull`, `dvc repro`, `pytest -q tests/test_flatten.py`.

## 4. Reproducibility: dvc.yaml pipeline, fixture, CI

**Built:** `dvc.yaml`, the committed 7-trial fixture (`src/eligo/make_fixture.py`), `tests/test_pipeline_fixture.py`,
`.github/workflows/ci.yml`.

**Results (measured):** fixture of 7 trials, 87,930 bytes (`tests/fixtures/reports/manifest.json`). A second
`dvc repro` skips every stage, and `dvc push` after a rebuild reports nothing new, so rebuilt Parquet files are
byte-identical (from PR description and terminal output: not stored in a repo file).

**Learned:** two qualifiers with equal counts (232 each) could swap order between audit runs, so the report was not
byte-stable. Every sorted query now breaks ties alphabetically.

**Reproduce:** `dvc repro` twice; `pytest -q` on a fresh clone with no AWS.

## 5. Pipeline to CS2B standard: one params.yaml, acquire in dvc.yaml, project DVC user, metrics

**Built:** `src/eligo/config.py`; `data.use_fixture` and `--fixture`; `acquire` as a stage, recorded with
`dvc commit acquire` (no re-download); `src/eligo/metrics.py` and the `metrics` stage; one project IAM user.

**Results (measured):** heading coverage 0.969615 (`reports/metrics.json`); 14 tests pass (from the PR
description; rerun `pytest -q`).

**Learned:** `dvc repro --dry` is the safe way to confirm acquire will be skipped before a real run. A second params
file and an environment variable were extra machinery the earlier case studies did not use.

**Reproduce:** `dvc repro --dry`, `dvc repro`, `dvc metrics show`.

## 6. README reproduction section and .env.example

**Built:** README "Reproducing the data pipeline" (Path A with the project key, Path B with no AWS) and
`.env.example`.

**Reproduce:** follow the README on a fresh clone.

## Hard cases

Quotes below were copied from the data during development. Recheck each one against the fixture
(`tests/fixtures/raw/FIXTURE/page_0001.json`) or `criteria_lines` before relying on it.

| Trial | Line or field (quoted) | What a naive approach gets wrong | Handled by |
|---|---|---|---|
| NCT03183115 | `* Life expectancy \<2 yr.` and `* Poor performance status (ECOG\>2).` | Reads `\<` and `\>` as text, so "2" never parses as a bound and quotes fail to match | `markdown_unescape` (`clean_line`); `test_clean_line_removes_escapes_and_markers` |
| NCT05367635 | `1. Age 18 to 80 years old (including boundary values);` | Keeps "1." as part of the criterion | `bullet_marker_strip`; same test |
| NCT05367635 | a line starting `Ia\&Ib(monotherapy):1) Male or female patients aged 18 to 80 years` | Treats cohort-specific criteria as one rule set for every patient | Not yet handled: cohort triage category planned for Part 4 |
| NCT07060235 | `İnclusion Criteria:` | Python lowercases it to "i̇nclusion", so the section label is wrong | `heading_variant_normalization` (`normalize_heading`); `test_heading_variants_from_real_data` |
| NCT05893030 | `Non inclusion criteria:` | Labels the section as inclusion | `non_inclusion_as_exclusion`; `test_non_inclusion_means_exclusion_and_no_criteria_is_a_statement` |
| NCT04888130 | `* Non inclusion criteria` | Same as above, plus the bullet hides the heading | Same rule and test |
| NCT06610045 | `No exclusion criteria` | Treats it as a heading over missing criteria and reports a gap | `none_declared_statement`; same test |
| NCT07584135 | `minimumAge: "18 Years"`, no `maximumAge` | Treats the missing maximum as unknown | `max_age_unbounded`; `test_extract_study_skips_contacts_and_flags_unbounded_age` |
| NCT05332262 | a sub-bullet starting `* If troponin is unknown before coronary angiography` | Treats the sub-bullet as a standalone criterion, losing its parent | `depth` and `parent_line_no` in `split_criteria`; `test_split_is_lossless_and_tracks_sections` |
| NCT00052104 | a caregiver heading (exact line **unconfirmed**) | Matches caregiver criteria against the patient | `population_qualifier_kept` (`section_qualifier`) |

## Not built yet

| Component | Status |
|---|---|
| Ontology (MeSH, SNOMED CT, UMLS crosswalk) | planned; UMLS licence requested 1 December 2026 |
| Rule extraction | planned (Part 4) |
| Crosscheck | planned (Part 4) |
| Coverage and triage | planned (Part 4) |
| Patients (Synthea) | planned (Part 5) |
| Matching | planned (Part 5) |
| MCP server | planned (Part 6) |
| Agent | planned (Part 7) |
| API | planned (Part 8) |
| App | planned (Part 8; a demo page for 4 December) |
| Cloud deployment | planned (Part 9) |
