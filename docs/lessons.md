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

## 7. Part 4: rule contract, prompt v1, extraction, crosscheck and the Type 2 diabetes sample

**Built:**
- `src/eligo/contract.py`: Pydantic `Rule`, `Decline` and `LineOutput`, a closed field catalog and five refusal
  codes.
- `prompts/extract_v1.md`.
- `src/eligo/llm_client.py`: record and replay, with one committed JSON file per cache key in `outputs/cache/`, and
  atomic, never-overwrite writes.
- Three stages in `dvc.yaml`, each with `--fixture`:
  - `src/eligo/sample.py`: deterministic md5 selection of the sample;
  - `src/eligo/extract.py`: routing before the LLM, `rules.parquet`, `coverage.csv` and a balance check;
  - `src/eligo/crosscheck.py`: LLM age and sex rules against the registry fields.
- Tests: `tests/test_contract.py`, `test_llm_client.py`, `test_extract.py`, `test_crosscheck.py` and
  `test_sample.py`. Extract, crosscheck and sample also run in `tests/test_pipeline_fixture.py`, in replay with no
  API key.

**Results (measured):**
- Sample (`reports/sample.json`, `reports/disease_area_candidates.csv`): 720 recruiting trials carry the MeSH
  condition term "Diabetes Mellitus, Type 2" (rank 12), and 30 were selected.
- Coverage (`reports/extract_stats.json`): 795 lines in and 795 accounted for; 572 reached the LLM.
  - rule 114 and low_confidence 60;
  - declines 349: out_of_catalog 121, ambiguous 86, administrative 75, subjective 56, not_patient_criterion 11;
  - schema_refused 49: both_rule_and_decline 37, malformed 9, bad_unit 3.
- Rules (`reports/extract_stats.json`, `data/rules/20261201T0531Z/rules.parquet`): 274 rules written; 172 matchable
  (`line_category = 'rule'`) in 27 trials. By field: lab_range 53, condition_present 52, age 42, pregnancy 12,
  medication_within 6, condition_absent 4, sex 2, procedure_within 1.
- Tokens (`reports/extract_stats.json`): 2,181,530 input and 70,811 output, 542 calls. Cost about $0.25: an
  estimate computed at the published Claude Haiku 5.5 prices ($0.10 and $0.50 per million input and output
  tokens). A similar charge showed in the Anthropic Console.
- Crosscheck (`reports/agreement.md`): agreement 32/36 = 0.889 over rows where the LLM produced a rule
  (30 trials, a small base), with 3 disagree and 1 boundary.
- Fixture (`tests/fixtures/reports/extract_stats.json`, regenerated by `pytest -q`): 150 lines in, 150 accounted
  for, not_recorded 0. Two runs give an identical `rules.parquet` hash (asserted in
  `tests/test_pipeline_fixture.py`).
- 105 tests pass (`pytest -q`, run 2 December 2026).

**Learned:**
- Valid is not correct. NCT07911007 line 5, "age at diabetes diagnosis >30years", passed every contract check as
  an `age` rule: the field, unit and quote are all valid. But it is about the age at diagnosis, not the patient's
  age. Only its `low_confidence` flag kept it out of matching. The contract checks form; the crosscheck and review
  check meaning.
- Inclusion OR lists would have become AND rules. NCT05893030 line 6 ("with at least one of the following
  postoperative risk factors:") has 12 nested items. Extracted one by one, each would have become a required
  rule. They are now triaged as `inclusion_disjunction` before the LLM. Exclusion lists are safe, because each
  item excludes on its own.
- The qualifier allowlist came from measured data, not intuition. "key" heads 9,432 sections and "main" 1,682
  (`reports/audit_flatten.json`). A strict null-or-"patient" rule would have sent them all to `cohort_specific`.
- Routing order matters. "No exclusion criteria" (NCT06610045 line 13) is itself a heading row, so
  `none_declared` must be checked before the heading rule, or it is silently counted as `not_a_criterion`.
- `config.py` is a dependency of every stage, `acquire` included. Adding the fixture rules path there would have
  made the next `dvc repro` re-download about 10.6 GB, so each stage resolves its own fixture output path.
- When `data/raw` is not pulled, `dvc status` lists acquire, reconcile and flatten as changed, and a plain
  `dvc repro` would try to re-run flatten. Run `dvc repro -s <stage>` one stage at a time.
- Python's `csv` module writes CRLF by default. Git stores LF, so the `dvc.lock` hashes of `coverage.csv` and
  `agreement.csv` failed on teammates' checkouts. Stage CSVs now use `lineterminator="\n"`.
- The prompt is frozen once recorded. The cache key holds the prompt version, and each entry stores the prompt
  file's SHA-256, so any edit after recording needs a version bump. The `*_absent_within` rename happened just in
  time, before the first recording.
- The free text can be stricter than the registry. NCT07083336 line 4 says "Age between 18 and 75 years.", while
  the registry max is unbounded. A crosscheck disagreement is not always an LLM error.

**Reproduce:** `pytest -q` on a fresh clone (fixture, replay, no key). On the real snapshot: `dvc pull data/flat`,
then `dvc repro -s sample`, `dvc repro -s extract` and `dvc repro -s crosscheck` (replay from `outputs/cache/`, no
key). `python src/eligo/extract.py --record` calls the API only for lines that are not yet recorded.

## Hard cases

Quotes below were copied from the data during development. Recheck each one against the fixture
(`tests/fixtures/raw/FIXTURE/page_0001.json`) or `criteria_lines` before relying on it.

| Trial | Line or field (quoted) | What a naive approach gets wrong | Handled by |
|---|---|---|---|
| NCT03183115 | `* Life expectancy \<2 yr.` and `* Poor performance status (ECOG\>2).` | Reads `\<` and `\>` as text, so "2" never parses as a bound and quotes fail to match | `markdown_unescape` (`clean_line`); `test_clean_line_removes_escapes_and_markers` |
| NCT05367635 | `1. Age 18 to 80 years old (including boundary values);` | Keeps "1." as part of the criterion | `bullet_marker_strip`; same test |
| NCT05367635 | line 3, starting `Ia\&Ib(monotherapy):1) Male or female patients aged 18 to 80 years` | Treats cohort-specific criteria as one rule set for every patient | Partly: cohorts under a heading qualifier (line 7, `phase ib (combination)`) become `cohort_specific`; inline cohort labels are a known limit (`docs/status.md`) |
| NCT07060235 | `İnclusion Criteria:` | Python lowercases it to "i̇nclusion", so the section label is wrong | `heading_variant_normalization` (`normalize_heading`); `test_heading_variants_from_real_data` |
| NCT05893030 | `Non inclusion criteria:` | Labels the section as inclusion | `non_inclusion_as_exclusion`; `test_non_inclusion_means_exclusion_and_no_criteria_is_a_statement` |
| NCT04888130 | `* Non inclusion criteria` | Same as above, plus the bullet hides the heading | Same rule and test |
| NCT06610045 | `No exclusion criteria` | Treats it as a heading over missing criteria and reports a gap | `none_declared_statement`; same test |
| NCT07584135 | `minimumAge: "18 Years"`, no `maximumAge` | Treats the missing maximum as unknown | `max_age_unbounded`; `test_extract_study_skips_contacts_and_flags_unbounded_age` |
| NCT05332262 | a sub-bullet starting `* If troponin is unknown before coronary angiography` | Treats the sub-bullet as a standalone criterion, losing its parent | `depth` and `parent_line_no` in `split_criteria`; `test_split_is_lossless_and_tracks_sections` |
| NCT00052104 | line 8 `Caregiver Inclusion Criteria:` | Matches caregiver criteria against the patient | `population_qualifier_kept` (`section_qualifier`); extract routes the lines to `non_patient_population`; `test_caregiver_lines_are_non_patient_population` |
| NCT05893030 | line 6 `patients over 75 years of age with at least one of the following postoperative risk factors:` and nested lines 8 to 19 | Extracts each alternative as a required inclusion rule (OR becomes AND) | `inclusion_disjunction` in `extract.py`; `test_inclusion_items_under_a_disjunctive_parent_are_triaged` |
| NCT05893030 | line 6 `patients over 75 years of age` vs registry minimum 75 | Calls "over 75" (> 75) against an inclusive 75 a conflict | crosscheck `boundary`, reported separately; `test_real_over_75_is_boundary` |
| NCT06610045 | line 13 `No exclusion criteria` (a heading row) | Routes it as a heading, so the statement is counted as `not_a_criterion` | `none_declared` checked before headings in `route_line`; `test_none_declared_statement` |
| NCT00052104 | line 5 `50 years old or older` vs registry minimum 18 | Treats the registry age as the patient's age range | crosscheck `disagree`: the registry covers the caregivers too; `test_real_patient_age_disagrees_with_registry` |
| NCT05367635 | line 22 `Received systemic use of corticosteroids ... within 14 days prior to the first administration.` | With absent-only fields, cannot encode receipt without inverting polarity | `medication_within` with op `present`; `test_medication_within_is_literal_present` |
| NCT07911007 | line 5 `age at diabetes diagnosis >30years` | Encodes age at diagnosis as the patient's age: schema-valid but wrong | `low_confidence`, so excluded from matching; seen as a crosscheck `boundary` (`reports/agreement.md`) |
| NCT07083336 | line 4 `Age between 18 and 75 years.` vs registry max unbounded | Assumes the registry is complete and the text is wrong | crosscheck `disagree`, explained: the text is stricter than the registry (`reports/agreement.md`) |
| NCT07702890 | lines 3, 10, 16, 22 `Part 1`, `Part 2`, `Part 3 (participants with obesity)`, `Part 3 (participants with T2D)` (ages 18 to 55 and 18 to 75; line 13 `Male participants`) | Merges cohorts written as plain-text labels into one rule set (<= 55 years, MALE) | Not yet handled: inline-cohort known limit, caught by crosscheck `disagree` (`reports/agreement.md`) |
| NCT07881458 | nested lines 21 `stroke` and 23 `unstable angina, or` under line 18 `Have had within 90 days prior to screening:` | Gives `condition_present` a window the contract does not allow | `schema_refused:malformed` (`reports/coverage.csv`); contract v2 candidate (condition recency) |

## Not built yet

| Component | Status |
|---|---|
| Ontology (MeSH, SNOMED CT, UMLS crosswalk) | planned; UMLS licence requested 1 December 2026 |
| Patients (Synthea) | planned (Part 5) |
| Matching | planned (Part 5) |
| MCP server | planned (Part 6) |
| Agent | planned (Part 7) |
| API | planned (Part 8) |
| App | planned (Part 8; a demo page for 4 December) |
| Cloud deployment | planned (Part 9) |
