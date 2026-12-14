# Eligo status

One living file, updated in every PR that changes what is built, decided or blocked. No dated copies.
All numbers are measured unless labelled otherwise.

## 1. Last updated

13 December 2026. The Part 4 wide sample is merged (PR #132): 9,918 trials through extract, crosscheck and match
as the DVC stages `extract_wide`, `crosscheck_wide` and `match_wide` (see "Part 4 wide sample results" below).
12 December 2026: Part 3 (ontology) built on branch `part-3-ontology`, PR to `main`. Part 6 (MCP server) is merged
(PR #20).

## 2. Built

| Component | PR | Key measured numbers |
|---|---|---|
| Repo setup, DVC remote (S3 `eligo-dvc`, us-east-2) | Part 0: repo setup and DVC remote | n/a |
| `acquire` | Part 1: acquisition and reconciliation | 613,955 studies, 614 pages, 10,640,562,479 bytes (`reports/manifest.json`) |
| `reconcile` | Part 1 | 7 of 7 checks pass (`reports/reconcile.json`) |
| `flatten` | Part 2: transformation, audit and cleaning log | 5 tables; 12,088,069 criteria lines; 0 lossless failures (`reports/flatten_stats.json`) |
| `audit` | Part 2 | 25 of 25 checks pass (`reports/audit_flatten.json`) |
| `cleaning_log` | Part 2 | 8 rules, each with a verified example (`reports/cleaning_log.csv`) |
| `dvc.yaml` pipeline, committed fixture, CI | Reproducibility: dvc.yaml pipeline, fixture, CI | fixture of 7 trials, 87,930 bytes (`tests/fixtures/reports/manifest.json`) |
| One `params.yaml`, acquire as a stage, `metrics` | Pipeline to CS2B standard | heading coverage 0.969615 (`reports/metrics.json`); 14 tests pass (from the PR description; rerun `pytest -q`) |
| README reproduction section, `.env.example` | README reproduction section and .env.example | n/a |
| Rule contract (`src/eligo/contract.py`), Part 4 step 1 | not yet merged | 9 contract tests on real fixture lines |
| Prompt v1 (`prompts/extract_v1.md`) and record/replay client (`src/eligo/llm_client.py`), Part 4 step 2 | not yet merged | 13 client tests with a fake API, no network; 82 fixture responses recorded (`outputs/cache/`, commit d3d7100); cache writes are atomic (temp file, then a no-overwrite hard link) |
| `extract` stage (`src/eligo/extract.py`), Part 4 steps 3 and 4 | not yet merged | fixture replay: 150 lines in, 150 accounted for; not_a_criterion 57, rule 11, decline 56 (out_of_catalog 18, ambiguous 18, administrative 11, subjective 8, not_patient_criterion 1), inclusion_disjunction 12, non_patient_population 7, cohort_specific 3, schema_refused:both_rule_and_decline 3, none_declared 1, not_recorded 0; 70 lines reach the LLM; 18 rules written; 282,354 input and 8,798 output tokens across the cache entries used (`tests/fixtures/reports/extract_stats.json`, regenerate with `python src/eligo/extract.py --fixture`); in the fixture pipeline test with not_recorded == 0 and an identical rules.parquet hash across two runs; 37 extract tests |
| `crosscheck` stage (`src/eligo/crosscheck.py`), Part 4 step 5 | not yet merged | fixture: 7 trials x 3 fields = 21 rows; age_min agree 2, boundary 1, disagree 1, structured_only 3; age_max agree 1, both_unrestricted 3, structured_only 3; sex both_unrestricted 7; agreement rate 3/5 = 0.600 over rows where the LLM produced a rule (`tests/fixtures/reports/agreement.md`, regenerate with `python src/eligo/crosscheck.py --fixture`); 22 crosscheck tests |
| `sample` stage (`src/eligo/sample.py`), disease-area sample | not yet merged | real snapshot: 720 recruiting trials with MeSH condition term "Diabetes Mellitus, Type 2", 30 selected by md5(nct_id) (`reports/sample.json`); recorded and replayed: see "Part 4 results on the real sample" below; 5 sample tests; 105 tests pass in total (`pytest -q`, run 2 December 2026) |
| Acquire stage frozen; .gitattributes (LF) | Freeze acquire stage; .gitattributes enforces LF line endings | n/a |

| Synthea patients (`data/patients`, DVC) and `match` stage (`src/eligo/match.py`), Part 5 prototype | not yet merged | 64 patient records, 50 living; 30 trials; 1,500 patient-trial rows; 8,600 rule outcomes (`reports/match_summary.csv`, `reports/match_results.csv`); 35 match tests; 142 tests pass in total (`pytest -q`, run 3 December 2026) |
| MCP server (`src/eligo/mcp_server.py`, with `mcp_contracts.py`, `mcp_data.py`, `mcp_ledger.py`, `mcp_tools.py`, `mcp_client_demo.py`), Part 6 | PR #20 (merged) | six read-only tools; five refusal codes plus `error`; one ledger row per call (`outputs/ledger/mcp_ledger.jsonl`, ignored by Git); real data: 30 extracted trials, 274 rules, 64 patient records loaded (`--check`); demo client over stdio and HTTP: 9 of 9 calls found in the ledger; `match_patient` gives the same rollups as `tests/fixtures/reports/match_summary.csv`; 79 new tests, 230 tests pass in total (`pytest -q`, run 10 December 2026) |
| Wide sample (`src/eligo/sample_wide.py`, stage `sample_wide`), Part 4 scaling | PR #132 (merged) | 9,918 trials: 8,659 from 23 MeSH areas (600 per area by md5(nct_id)) plus 1,259 top-up, one trial per uncovered condition; conditions covered 4,180 of 4,180 (`reports/sample_wide.json`) |
| Batch recording (`src/eligo/batch_record.py`: plan, submit --max-usd, status, collect), Part 4 scaling | PR #132 (merged) | 20 trial requests plus 131,496 round 1 requests, all succeeded, 0 errored, expired or canceled; estimated 0.0015 + 8.0024 USD (`reports/batch_spend.json`); cache `outputs/cache_wide` in DVC, 132,059 files, 160,478,088 bytes (`outputs/cache_wide.dvc`) |
| `--scope wide` in extract, crosscheck and match; stages `extract_wide`, `crosscheck_wide`, `match_wide`, Part 4 scaling | PR #132 (merged) | 218,361 lines, balanced, 46,785 rules (`reports/extract_stats_wide.json`); agreement 8,275/10,069 = 0.822 (`reports/agreement_wide.md`); 1,582,050 rule outcomes, 495,900 rollups (`dvc.lock`, match_wide); diabetes-sample outputs byte-identical after the change; 353 tests pass (`pytest -q`, run 13 December 2026) |
| Ontology (Part 3): `synthea_codes.py`, `ontology.py`, `ancestors.py`, `ontology_audit.py`, `candidates.py`, `mapping_review.py`, `expand_mapping.py`, `ontology_match_diff.py`, `ontology_rdf.py`, `crosswalk_sample.py`; matching through `patients.match_mapping` | branch `part-3-ontology` (PR to `main`) | slice 1,670 concepts and 3,090 links; 24,468 ancestor pairs, SPARQL agrees; 56 expanded patient codes; 250 rule outcomes changed, type 2 diabetes terms 0 (see "Part 3 results" below); 349 tests pass (`pytest -q`, run 12 December 2026) |

Part 4 is complete: built, recorded and run on the real 30-trial Type 2 diabetes sample.

Part 4 wide sample results (snapshot 20261201T0531Z, prompt v1, `claude-haiku-5-5`; PR #132):
- Why: a demo of one disease area does not show the method generalises, so the wide sample covers every top-level
  MeSH disease area. Sample: 23 areas, 600 trials per area by `md5(nct_id)`, plus one trial per condition not yet
  covered: 9,918 trials, conditions covered 4,180 of 4,180 (`reports/sample_wide.json`, areas in
  `reports/sample_wide_areas.csv`).
- Recording (`reports/batch_spend.json`): Message Batches API through `src/eligo/batch_record.py`. Trial run 20
  requests, round 1 131,496 requests, all succeeded. Tokens in round 1: input 33,278,586, output 15,422,014, cache
  read 496,525,120, cache write 3,776 (one prompt cache write, every other request read it). Cost: estimated 0.0015
  + 8.0024 USD at `batch.price_per_mtok`; the Anthropic Console bill had not updated on 13 December 2026, to confirm.
- Cache (`outputs/cache_wide`, DVC): 132,059 files, 160,478,088 bytes. 131,516 batch entries (13 December) and 543
  recorded one at a time (2 December, most likely the diabetes-sample calls reused for shared lines). All use the
  same model, prompt (sha256 ec38426db8a0...) and schema (sha256 5bc22bfd63ce...).
- Coverage (`reports/extract_stats_wide.json`): 218,361 lines in, 218,361 accounted for (balanced), not_recorded 0.
  - not_a_criterion 64,978; rule 23,802; low_confidence 9,287; declines 101,913 (out_of_catalog 41,391,
    subjective 21,256, ambiguous 18,385, administrative 17,329, not_patient_criterion 3,552).
  - schema_refused 7,750 (both_rule_and_decline 6,212, malformed 872, bad_unit 474, span_not_found 192).
  - triaged before the LLM: no_section_heading 4,847, cohort_specific 4,205, inclusion_disjunction 964,
    non_patient_population 602, none_declared 13.
  - 46,785 rules written (`data/rules_wide/20261201T0531Z/rules.parquet`, DVC); 31,641 of them from `rule` lines, in
    7,889 trials.
  - both_rule_and_decline is 6,212 of 218,361 lines (2.8%), against 37 of 795 (4.7%) on the 30-trial sample.
  - Tokens in this file (input 35,469,330, output 15,495,098) count every cache entry used, the 543 earlier ones
    likely included; use `reports/batch_spend.json` for the round 1 cost.
- Crosscheck (`reports/agreement_wide.md`): agreement 8,275/10,069 = 0.822 over rows where the LLM produced a rule
  (age_min 5,463/6,397 = 0.854, age_max 2,450/2,983 = 0.821, sex 362/689 = 0.525); 30-trial sample 32/36 = 0.889.
- Matching (`dvc.lock` match_wide; `reports/match_summary_wide.csv` and `match_results_wide.csv` in DVC): 50 living
  patients x 9,918 trials = 495,900 rollups: excluded 89,630, possible_needs_info 237,467, possible_match 67,353,
  no_rules 101,450 (2,029 trials with no matchable rule). 31,641 rules x 50 = 1,582,050 rule outcomes: pass 444,805,
  fail 104,645, unknown 1,032,600.
- Condition terms (read-only query of the wide rules, not a committed report): 4,252 distinct terms in 9,214
  condition rules; the 15 terms in `mappings/conditions_v2.csv` cover 415. Per-term counts used by matching:
  `reports/mapping_coverage_wide.csv`.

Wide sample decisions (Part 4 scaling):
- Same code with `--scope wide` (default `sample`) in `extract.py`, `crosscheck.py` and `match.py`, and separate
  `_wide` outputs and DVC stages, so the 30-trial sample, its reports and the agent's recorded answers are untouched.
- Large outputs in DVC (`data/rules_wide`, `reports/coverage_wide.csv`, `agreement_wide.csv`,
  `match_results_wide.csv` 212 MB, `match_summary_wide.csv`); small reports in Git (`extract_stats_wide.json`,
  `agreement_wide.md`, `mapping_coverage_wide.csv`).
- `match.py` `main()` writes one living patient at a time, so 1,582,050 result rows never sit in memory; `match()`,
  `load_mapping()` and `_condition()` are unchanged. `crosscheck.py` builds the in-scope trial set once.
- Recording new wide responses goes through `batch_record.py`; `extract.py --scope wide` refuses `--record` and
  `--fixture`.
- Fixed in PR #132: the first `--scope wide` wrote `reports/coverage.csv` and `reports/extract_stats.json`. After
  the fix, `dvc repro -s extract`, `-s crosscheck` and `-s match` give byte-identical diabetes-sample reports
  (8,600 rule outcomes; excluded 682, possible_needs_info 587, possible_match 81, no_rules 150).
- The wide rules are not in `mcp.rules_paths`, so the agent and the MCP server still use the 30-trial sample.
- Known limit: 1,032,600 of 1,582,050 wide rule outcomes are unknown, mainly unmapped condition terms. The 50
  Synthea patients were generated for the diabetes sample, so many wide areas have no patient with the condition.

Part 5 results on the real sample (prototype; snapshot 20261201T0531Z; 50 living Synthea patients; reference date
2026-12-01):
- Rollups (`reports/match_summary.csv`, 50 patients x 30 trials = 1,500 rows):

  | rollup | patient-trial pairs |
  |---|---|
  | excluded | 677 |
  | possible_needs_info | 592 |
  | no_rules | 150 |
  | possible_match | 81 |

- Rule outcomes (`reports/match_results.csv`, 50 patients x 172 matchable rules = 8,600 rows): pass 2,310, fail
  940, unknown 5,350. So 5,350 of 8,600 outcomes are unknown, mostly fields the prototype does not match:
  - 3,600 are prototype-unmatched fields: lab_range 2,650, pregnancy 600, medication_within 300,
    procedure_within 50;
  - 1,750 are condition terms with no mapping (`term ... not mapped`).
- Mapping coverage (`reports/mapping_coverage.csv`): 11 of the 42 distinct condition terms in matchable rules are
  mapped, covering 21 of the 56 condition rules.
- possible_match comes from 3 trials only: NCT07212075 (43 patients) and NCT02861781 (35), both with age-only
  rules, and NCT07467460 (3, probable Alzheimer's disease). 46 distinct patients have at least one possible_match.
- 3 trials exclude all 50 patients: NCT06572345 (pediatric, aged 12 to 17), NCT07602036 (pregestational type 2
  diabetes in women aged 18 to 45), and NCT05651919 (two cohorts in one inclusion section, see the known limits).
- 3 trials have no matchable rules (`no_rules` for every patient): NCT05164263, NCT07146347, NCT07542834.
- Three real pairs are tested in `tests/test_match.py` (fixture `tests/fixtures/patients`):
  - possible_match: patient 144c2edf x NCT07467460, based on 1 rule (line 12, "found 26929004 (active)"), with
    18 lines in and 8 declined;
  - excluded: patient 08917fa9 x NCT07083336, failed only on line 3 "Patients diagnosed with type 2 diabetes"
    ("not in record");
  - possible_needs_info: patient 75d6a35c x NCT07083336, line 3 passes ("found 44054006 (active)"), age 60
    passes, 4 rules unknown (NAFLD and uncontrolled thyroid dysfunction unmapped, BMI lab_range, pregnancy).

Matching decisions (Part 5):
- Matching uses `line_category = 'rule'` only. Every rule gives pass, fail or unknown with a reason, and the
  rollup per patient and trial is: any fail -> excluded; else any unknown -> possible_needs_info; else
  possible_match; a trial with no matchable rules -> no_rules. A coordinator reviews every result.
- "Not in record" counts as absent. Why: Synthea generates the complete record for the conditions it models, so a
  mapped code missing from a synthetic record really is absent. Real EHR data is incomplete, so there a missing
  code would have to be unknown, never absent. This rule is for synthetic data only.
- An unmapped condition term gives unknown, never a guess. pregnancy, lab_range, medication_within and
  procedure_within give unknown in the prototype.
- Deceased patients (DEATHDATE set) are left out: 64 records, 50 living (`data/patients/csv/patients.csv`).
- Age is in completed units of the rule's unit (whole years, months, weeks or days) at
  `patients.reference_date`. Side and strictness come from `crosscheck.AGE_BOUND`, so exclusion flips exactly as in
  the crosscheck. Age eq gives unknown.
- A reason names only the mapped code a rule asks about, never a patient's other conditions.
- `match_summary.csv` carries the trial's line coverage (lines in, rule, low_confidence, declined, triaged and
  refused lines) for the demo line "based on N rules; M lines need manual review".
- Patients: Synthea CSV export, seed 42, clinician seed 42, population 50, reference date 2026-12-01, ages 18 to
  90, Massachusetts; the exact command and the jar SHA-256 are in `params.yaml` `patients`. Tracked by
  `data/patients.dvc` (21 files, 68,740,638 bytes). Not yet pushed to the DVC remote.
- Mapping sources (`mappings/conditions_v1.csv`, 14 rows, `checked_by` empty until a teammate checks it): every
  code comes from `data/patients/csv/conditions.csv` (the code occurs in our records) and/or a named module file
  inside the Synthea jar (`modules/<file>`, jar SHA-256 in `params.yaml`). No code was taken from memory or from
  SNOMED CT files. Prediabetes (714628002) is never mapped to diabetes. match_on is `active` (STOP empty) or
  `ever` (any row), one per term; `ever` is used where every rule for the term says "history of".
- Type 2 diabetes (decided 3 December 2026): the four terms "type 2 diabetes", "type 2 diabetes mellitus", "t2d"
  and "pregestational type 2 diabetes" map to 44054006 "Diabetes mellitus type 2" only. The complication codes
  stay mapped only for the "retinopathy" and "diabetic peripheral neuropathy" terms. 4 living patients have active
  44054006 (measured: distinct patients with "found 44054006" in `reports/match_results.csv`).
- Data-quality finding (measured from `data/patients/csv/conditions.csv`, 3 December 2026): Synthea's kidney
  submodule (`modules/metabolic_syndrome/kidney_conditions.json`) gives "due to type 2 diabetes" codes
  (90781000119102 microalbuminuria, 157141000119108 proteinuria) to 5 living patients with no 44054006 record, 2
  of them with active prediabetes. Mapping those codes to the T2D terms would have counted these 5 as having type
  2 diabetes. "A child code implies its parent" belongs in the ontology hierarchy (after 4 December), not in a
  hand-made mapping.
- Known limit: NCT05651919 has an inclusion "without T2D" (line 17) and an inclusion "diagnosed with T2D"
  (line 27) for two cohorts, so every patient fails one of them. This is the inline-cohort known limit.
- Known limit: match_on is per term, not per rule ("heart failure" is `active`, although 1 of its 4 rules says
  "a history of"; no living patient has the code either way).
- Known limit: "probable Alzheimer's disease" is mapped to the coded diagnosis 26929004; "probable" is diagnostic
  certainty, which Synthea does not record (noted in the mapping's `note` column).
- `match` is a DVC stage (`dvc repro -s match`); its three CSVs are written with LF line endings.
- Hand check: `python src/eligo/spot_check.py` writes `reports/spot_check_matching.md`, 20 of the 578 excluded
  pairs outside NCT05651919 and NCT07702890, chosen by `md5(patient_id || nct_id)` (the query is in the file).
  The `correct?` and `note` columns are filled by a person and kept on rerun. Not a DVC stage, because it reads
  local DVC data (`data/patients`, `data/flat`). Results: not yet filled.

Part 4 results on the real sample (snapshot 20261201T0531Z, prompt v1, `claude-haiku-5-5`):
- Coverage (`reports/extract_stats.json`): 30 trials, 795 lines in, 795 accounted for (balanced).
  - Before the LLM: not_a_criterion 218, no_section_heading 5.
  - 572 lines reached the LLM: rule 114, low_confidence 60, declines 349 (out_of_catalog 121, ambiguous 86,
    administrative 75, subjective 56, not_patient_criterion 11), schema_refused 49 (both_rule_and_decline 37,
    malformed 9, bad_unit 3).
  - not_recorded 0. 274 rules were written: 172 from `rule` lines and 102 from `low_confidence` lines
    (`data/rules/20261201T0531Z/rules.parquet`).
- Tokens (`reports/extract_stats.json`): 2,181,530 input and 70,811 output over 542 unique calls (542 cache keys;
  `outputs/cache/` holds 624 entries with the fixture's 82).
- Cost: about $0.25. This is an estimate, computed from the tokens above at Anthropic's published Claude Haiku 5.5
  prices ($0.10 input and $0.50 output per million tokens, publisher-reported, for prompts up to 100K tokens):
  $0.218 + $0.035. The user confirmed a similar charge in the Anthropic Console.
- Matchable rules (`line_category = 'rule'`, `data/rules/20261201T0531Z/rules.parquet`): 172 rules in 27 of the
  30 trials.

  | field | rules | trials |
  |---|---|---|
  | lab_range | 53 | 16 |
  | condition_present | 52 | 20 |
  | age | 42 | 20 |
  | pregnancy | 12 | 11 |
  | medication_within | 6 | 4 |
  | condition_absent | 4 | 2 |
  | sex | 2 | 2 |
  | procedure_within | 1 | 1 |

- Crosscheck (`reports/agreement.md`, 30 trials, so a small base): agreement 32/36 = 0.889 over rows where the
  LLM produced a rule (age_min 19/20, age_max 12/14, sex 1/2). structured_only 16 and both_unrestricted 38 are
  separate counts. The 3 disagreements and the 1 boundary, with their causes:
  - NCT07083336 age_max (disagree): line 4 says "Age between 18 and 75 years.", but the registry max is
    unbounded. The registry is less complete than the text.
  - NCT07702890 age_max and sex (disagree): the inclusion section has four parts written as plain-text labels
    (lines 3, 10, 16, 22: "Part 1", "Part 2", "Part 3 (participants with obesity)", "Part 3 (participants with
    T2D)"), aged 18 to 55 in Parts 1 and 2 and 18 to 75 in both Part 3 cohorts, with Part 2 male only (line 13,
    "Male participants"). The tightest-bound rule merged them into "<= 55 years" and "MALE". This is the
    inline-cohort known limit, caught by the crosscheck.
  - NCT07911007 age_min (boundary): line 5 "age at diabetes diagnosis >30years" was encoded as age, which is a
    semantic error, flagged `low_confidence` and so excluded from matching. Line 16 "age >30 years" (`rule`) gives
    the same strict bound against the registry's inclusive 30.
- Contract v2 candidates (after 4 December; evidence from `reports/coverage.csv`):
  - medication or procedure with no time window (7 of the 9 `malformed`). 6 are current or ongoing medication use
    ("currently taking", "current treatment with insulin", "ongoing chemotherapy", "stable dose"; NCT04101669
    line 31, NCT06694155 lines 22 and 23, NCT06907862 line 15, NCT07053293 line 14, NCT07911007 line 28). The 7th
    is a lifetime procedure history (NCT07659574 line 19, "pancreatic surgery").
  - condition recency (2 `malformed`): conditions within a window given by the parent line (NCT07881458 lines
    21 and 23, under line 18 "Have had within 90 days prior to screening:"). `condition_present` takes no window.
  - no unit written (3 `bad_unit`):
    - 2 labs, NCT02861781 line 10 "HOMA-IR criteria ≥ 3" and NCT07053293 line 23 "eGFR < 60";
    - 1 procedure history with no window, NCT07083336 line 24 "History of carotid artery stenting".
  - mixed lines (37 `both_rule_and_decline`): part in the catalog, part outside it.
  - The earlier prompt v2 candidate: bare condition lines declined as `ambiguous` (below).

Rule contract decisions:
- Output per line: `{"rules": [...], "decline": null}` or `{"rules": [], "decline": {...}}`.
- Closed field catalog: `age`, `sex`, `condition_present`, `condition_absent`, `pregnancy`, `lab_range`,
  `medication_within` and `procedure_within`. Operators: `gte lte gt lt eq present absent`, with no
  `between` (a range becomes two rules).
- Five refusal codes: `unknown_field`, `bad_unit`, `span_not_found`, `both_rule_and_decline`, `malformed`.
- `confidence` (0 to 1) is required on every rule; the review threshold is `review.confidence_threshold`
  (starting value 0.7).
- Known limit: `lab_range` requires a unit but does not yet check it against a list.

LLM client decisions:
- Provider Anthropic, model `claude-haiku-5-5`, effort `low`, SDK `anthropic==2.16.0`; settings in `params.yaml`
  `llm`.
- The output is forced with a single tool (`record_line_output`) whose input schema is
  `LineOutput.model_json_schema(mode="validation")`. `strict` is off, because the schema uses `minLength`,
  `minimum` and `maximum`; `validate_output` is the guard.
- One cache file per key in `outputs/cache/` (committed). Key = SHA-256 of prompt version, model, effort,
  `clean_text`, `parent_text`. Replay is the permanent default and needs no key; recording will be a `--record`
  flag on the extraction step.
- A cached entry is refused if the prompt file, tool schema or user message changed without a version bump.
- Known limit: a mixed line (part in the catalog, part outside it) is declined whole, so its in-catalog rules are
  lost. Age and sex are still covered by the structured-field crosscheck.
- Renamed (2 December 2026, before any recording, so `prompt_version` stays v1): `medication_absent_within` and
  `procedure_absent_within` became `medication_within` and `procedure_within`, with ops `present` or `absent`
  (like `pregnancy`). Why: polarity is literal, so an absent-only field could not encode "Received X within N
  days", a common exclusion wording (for example NCT05367635 line 22 in the fixture). Those lines were declined as
  `out_of_catalog`. Now "Received X within N days" is `present` and "No X within N days" is `absent`.

Extraction stage decisions:
- Every line gets one category, in this order (no LLM call before step 7):
  1. blank -> `not_a_criterion`;
  2. qualifier `none_declared` -> `none_declared`;
  3. heading -> `not_a_criterion`;
  4. section `none` -> `no_section_heading`;
  5. a non-patient qualifier -> `non_patient_population`, and any other qualifier outside the patient allowlist ->
     `cohort_specific`;
  6. a nested (depth 1) inclusion line whose parent's clean_text has a disjunction marker ->
     `inclusion_disjunction`;
  7. the LLM line gets `not_recorded`, `schema_refused:<code>`, `decline:<reason>`, `low_confidence` or `rule`.
- `inclusion_disjunction` (added in step 4): items under an inclusion parent such as "at least one of the
  following" are alternatives, so any one of them satisfies the criterion. Matching treats every inclusion rule as
  required, so extracting them one by one would wrongly fail a patient who meets a different item. They are
  triaged until matching supports OR-groups. Under exclusion nothing changes, because each item excludes on its
  own. Markers are `DISJUNCTION_MARKERS` in `extract.py`: at least one of, at least 1 of, any of, any one of, one
  or more of, one of the following, either. Fixture effect: NCT05893030 lines 8 to 19 (12 lines) no longer reach
  the LLM, and their 12 recorded entries stay in the cache, unused.
- `none_declared` is checked before headings: the statement "No exclusion criteria" is itself a heading row
  (NCT06610045 line 13).
- Patient allowlist (`PATIENT_QUALIFIERS` in `extract.py`): null, patient, non-inclusion, key, main, general,
  major, other, clinical, for patients, for all participants, for all patients. Why: "key" alone heads 9,432
  sections and "main" 1,682 (`reports/audit_flatten.json`, `heading_qualifiers_top`); a strict rule would send
  them all to `cohort_specific`.
- Non-patient keywords (`NON_PATIENT_KEYWORDS`): caregiver, carer, donor, healthy, volunteer, control, partner,
  parent, spouse, family, relative, sibling (whole words, checked first).
- `review.confidence_threshold` is 0.7 (starting value, not tuned). Rules from `low_confidence` lines are kept in
  `rules.parquet` with `line_category`; matching uses `line_category = 'rule'` only.
- A replay cache miss is the category `not_recorded`, so the stage still reports honest coverage.
- The real run reads its trials from `reports/sample.json` (the sample stage); `--fixture` runs every fixture
  trial. `extract.nct_ids` was removed from `params.yaml`.
- Stage CSVs (`coverage.csv`, `agreement.csv`, `disease_area_candidates.csv`) are written with LF line endings.
  Git stores LF, so CRLF output made the `dvc.lock` hashes fail on teammates' checkouts. `cleaning_log.csv` still
  uses the csv default CRLF and was committed that way, so it is consistent and left unchanged.
- `rules.parquet` splits `value` into `value_number` and `value_text`, because Parquet needs one type per column.
- `config.py` is unchanged: it is a dependency of every stage, `acquire` included, so `extract.py` resolves its
  own fixture output path.
- Known limit: cohort labels written inline in a line's text are not detected (for example NCT05367635 line 3,
  "Ia&Ib(monotherapy):1) ...", qualifier null), so such lines go to the LLM.
- Known limit: multi-criterion lines. One line holding several criteria (for example NCT05367635 line 3, with 10
  numbered criteria) is declined whole or refused; 3 fixture lines are `schema_refused:both_rule_and_decline`.
- Known limit: disjunctions are detected only through the parent link (depth 1). If the items under "at least one
  of the following:" are written as depth-0 lines (as NCT05893030 lines 25 to 36 are under line 24, which is
  exclusion and therefore safe), they are not caught and would become AND rules. Planned fix after 4 December:
  detect a depth-0 line ending in ":" with a disjunction marker, and route the items after it until the next
  heading or blank line.
- Known limit: "without any of the following" also matches "any of", so those inclusion items (required
  absences) are triaged instead of extracted. This is conservative: coverage is lost, but no wrong match results.
- Prompt v2 candidate (no prompt change before 4 December): bare condition lines are declined as `ambiguous`
  instead of `condition_present`, for example NCT05893030 lines 27 to 29 ("acute respiratory failure or
  pneumonia;", "septic shock;", "acute stroke;"); lines 30 and 31 likewise.
- `dvc.lock` records `sample`, `extract` and `crosscheck` on the real snapshot (2 December 2026, run with
  `dvc repro -s <stage>` one stage at a time). On a machine without `data/raw` pulled, `dvc status` lists acquire,
  reconcile and flatten as changed: that is the missing local raw data, not a change. Do not run a plain
  `dvc repro` there, because it would try to re-run flatten.

Crosscheck decisions:
- Compares rules with `line_category` rule and low_confidence (the category is shown) against `min_age_years`,
  `max_age_years`, `max_age_unbounded` and `sex`, for the trials extract processed.
- Polarity: an inclusion gte or gt is a lower bound, and an inclusion lte or lt an upper bound. Exclusion flips
  both side and strictness: exclusion lt 18 means a lower bound of 18 (inclusive), and exclusion gte 65 means an
  upper bound below 65 (strict). An inclusion eq gives both bounds. An exclusion eq is a hole, not a bound: it is
  listed in agreement.md and not compared.
- Several bounds on one side are ANDed, so the tightest one is compared and every contributing line is listed.
- Registry minimumAge and maximumAge are inclusive.
- Six outcomes:
  - `agree`: the LLM produced a bound, and it matches.
  - `boundary`: strictness differs at the same value, or the values are one unit apart in the equivalent
    direction ("> 17 years" vs 18). Not a conflict.
  - `disagree`: any other difference. Also an unbounded registry max plus an LLM upper bound, and registry sex
    ALL plus any LLM sex rule.
  - `structured_only`: the registry has a limit and the LLM has none. Not a conflict.
  - `llm_only`: the LLM has a bound and the registry has no limit on that side.
  - `both_unrestricted`: the registry has no limit and the LLM has no rule. Not agree.
- The agreement rate is agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced a rule.
  structured_only and both_unrestricted are reported as separate counts.
- The fixture disagreement is real and explainable. NCT00052104's registry minimum of 18 covers its caregivers,
  while the patient criterion (line 5) says 50 or older.

Disease-area decision (2 December 2026): Type 2 diabetes.
- Sample: `sample.mesh_term` "Diabetes Mellitus, Type 2" (MeSH condition term), status RECRUITING, n 30, selected
  by `ORDER BY md5(nct_id) LIMIT n` (deterministic). The query text and its bound parameter values are in
  `reports/sample.json`.
- Measured (`reports/disease_area_candidates.csv`, `reports/sample.json`): 720 recruiting trials carry the term,
  ranking 12th among MeSH condition terms of recruiting trials (Breast Neoplasms is 1st with 1,781). The broader
  "Diabetes Mellitus" ranks 24th with 520, and free-text "type 2 diabetes" 26th with 248. The 30 selected trials
  have 795 criteria lines.
- Why:
  - a large recruiting pool (720, measured);
  - expected: eligibility leans on age, sex and labs (HbA1c, BMI, eGFR) that the catalog can encode with `age`,
    `sex` and `lab_range`. This is to be measured from coverage after recording;
  - Synthea, checked by hand on 2 December 2026: 4 living patients in the seed-42 population have active
    44054006 "Diabetes mellitus type 2", plus complication codes naming type 2 diabetes. Part 5 now reports this
    from `reports/match_results.csv` (see the Part 5 type 2 diabetes decision and data-quality finding).

MCP server decisions (Part 6):
- Read-only on data; the ledger is the only thing the server writes. Local JSONL file (`mcp.ledger_path`); its AWS
  location is decided in Part 9.
- The ledger stores the exact `response_chars` of each answer, not tokens: the server calls no LLM. Real tokens are
  joined later from the agent by `call_id`.
- Refusal codes: `invalid_input`, `not_found`, `not_extracted`, `patient_deceased`, `unknown_tool`, all ledgered.
  Server faults are a separate `error` outcome.
- Every call reaches the gate, even a call to an unknown tool or with bad arguments: the server installs its own
  list-tools and call-tool handlers with the library's input check off, and the gate validates.
- `match_patient` accepts an inline patient. Its arguments are stored as received, behind
  `mcp.ledger_store_inline_patient` (default true); real patient data would need false.
- Rules are read from the list `mcp.rules_paths`, so rules for new trials can be added without code changes.
- `get_criteria` returns `clean_text` by default and `raw_text` on request; `search_criteria` searches the extracted
  trials only; page sizes are settings, not measured.
- The manual-review count copies the formula of `demo_data.add_manual_review()`; a test checks both give the same
  number.
- Library: `mcp==1.30.0` (FastMCP). Version 2 renamed FastMCP; the pin changes if the agent's client needs it.
- Known limit: HTTP has no authentication yet and listens on 127.0.0.1 only; securing it is decided in Part 9.

Part 3 results (ontology; branch `part-3-ontology`; UMLS 2026AB, SNOMEDCT_US_2026_09_01, MSH2027_2026_09_18; numbers
from `reports/ontology_audit.md` unless another file is named):
- Seeds: the 333 condition codes Synthea can generate (`mappings/synthea_condition_codes.csv`, from 242 module
  files; 153 of them occur in the 50 living patients), plus the v1 mapping codes. Codes only, so the slice does not
  depend on which trials are loaded.
- Slice from UMLS (SNOMED CT "is a" links only, `SUPPRESS = N` rows only): 1,670 concepts, 3,090 links, 430 concepts
  with a MeSH heading. 6 Synthea codes are inactive in this release and match only exactly (listed in the audit).
- Ancestors table: 24,468 rows, longest chain 10 steps, 1,002 codes with more than one parent; 0 Synthea codes have
  44054006 (type 2 diabetes) as an ancestor.
- Independent check (`reports/ontology_rdf_check.json`): the slice written as RDF and queried with SPARQL
  (`rdfs:subClassOf*`, rdflib 7.6.0) gives the same 24,468 pairs, 0 differences; all 56 expanded rows confirmed.
- Mapping: `mappings/conditions_v2.csv`, 19 rows: the 14 v1 rows unchanged (`expand = self`) and 5 new rows with
  `expand = children` (heart failure, diabetes, secondary forms of diabetes, malignant disease, heart disease). A
  person approves every row; the Chroma index (`src/eligo/candidates.py`) only suggests candidates. Expanded to 56
  patient codes, each with its shortest "is a" path (`mappings/conditions_v2_expanded.csv`).
- Matching reads `patients.match_mapping` (the expanded file) in `match.py`, the MCP data layer and the app;
  `patients.conditions_mapping` stays `conditions_v1.csv` for condition labels, patient summaries, ontology seeds and
  checks, so no new condition is shown to a user. A match below the rule code names the path, for example
  "found 88805009 (active), a kind of 56265001 (88805009 > 42343007 > 415991003 > 56265001)".
- Effect on matching (`reports/ontology_match_diff.json`): mapped condition terms 11 to 15 of 42; 250 of 8,600 rule
  outcomes changed, all from unknown (pass 2,310 to 2,537, fail 940 to 963, unknown 5,350 to 5,100); 5 rollups
  moved from possible_needs_info to excluded (excluded 677 to 682), for 4 patients in NCT06180837 and NCT07911007;
  type 2 diabetes terms: 0 changes.
- Known limit made visible: NCT07911007 line 17 ("no previous diagnosis of any form of diabetes") is the
  healthy-control rule (line 14 "for healthy controls:") applied to every patient: inline cohorts, as in NCT05651919
  and NCT07702890. Recorded in the audit; kept out of the demo.
- MeSH to SNOMED CT crosswalk sample (`reports/crosswalk_precision.json`): 444 pairs in the slice, 20 chosen by md5:
  16 same, 3 broader, 1 narrower, 0 wrong (precision 0.80). Verdicts by Claude (LLM), not reviewed by a person. Not
  used in matching.
- Licence: the UMLS files and everything built from them stay local in `data/vocab/` (ignored by Git and DVC); all
  349 tests pass with that folder renamed (`pytest -q`, run 12 December 2026). Decided exception: the `description`
  of the 5 new `conditions_v2.csv` rows is the SNOMED CT preferred term (5 ordinary disease names), so a reviewer can
  read the row; their `source` column names UMLS.
- Not done: an OWL reasoner and SHACL checks (they would repeat the SPARQL check and the mapping tests).
  `tests/test_match.py` keeps `conditions_v1.csv` on purpose: it tests v1 behaviour.
- Rebuild the slice only when the UMLS release or the Synthea jar changes: `ontology.py`, `ancestors.py`,
  `expand_mapping.py`, `ontology_rdf.py`, `ontology_audit.py`. After new mapping rows: `expand_mapping.py`,
  `ontology_match_diff.py`, `dvc repro -s match`, `ontology_rdf.py`, `ontology_audit.py`.

## 3. In progress

| Who | What |
|---|---|
| **unconfirmed** | Part 5 Synthea patients and matching: prototype built on `part-5-matching`, to commit; `dvc push` of `data/patients` not done |
| **unconfirmed** | Part 11 README proposal, Codelab, video |
| Preksha | Part 8: FastAPI (`src/eligo/api.py`, port 8000), Streamlit calling the API, and a trial view (which patients possibly match a trial); due Tuesday 15 December night |
| Preksha | Wide-sample mapping rows: approve rows from Pranav's top-200 review sheet into `mappings/conditions_v2.csv`; due Tuesday 15 December night, expanded and merged by Pranav Wednesday 10 am |

## 4. Next

1. Part 5: a teammate fills `checked_by` in `mappings/conditions_v1.csv`; commit; `dvc push` of
   `data/patients`.
2. Part 8 lite: demo page; Part 11: README proposal sections, Codelab, video, by 4 December.

## 5. Blockers

- None for Part 3: the UMLS files are used locally under Preksha's licence (confirmed 12 December 2026) and never
  committed.

## 6. Open decisions

| Decision | Options | Recommendation | Owner | Due |
|---|---|---|---|---|
| Final delivery date | 18 or 19 December | Plan for 18 | | |
| Spark/EMR | keep out, or add for a slow stage | Keep out: flatten runs in about two minutes on one machine (`reports/flatten_stats.json`) | | |
| Airflow location | MWAA, one EC2 instance | Price both first | | |
| On-demand rules | provisional or blocked until review | | | |
| Where team notes live | in repo `docs/`, or outside the repo | | | |
| Wide sample with prompt v2 | keep it on v1, or re-record changed lines with v2 through `batch_record.py` | Decide before the Wednesday noon matching freeze; a v2 prompt makes `extract_wide` out of date | Pradyumna | 15 December |
| Wide sample round 2 (the remaining recruiting trials) | record it, or stop at 9,918 trials | Stop at 9,918: 23 areas already cover the point, and a new run would land on the code freeze | Team | 14 December |

Decided: LLM provider Anthropic, model `claude-haiku-5-5` (was: Gemini or Claude, due before Part 4).
Decided: disease area Type 2 diabetes (see the disease-area decision above).

## 7. Not started

API and app (Part 8, in progress, Preksha), cloud deployment.
(Rule extraction, crosscheck, and coverage and triage were built in Part 4; prototype patients and matching in
Part 5; the MCP server in Part 6; the ontology in Part 3.)
