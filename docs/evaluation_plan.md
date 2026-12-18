# Evaluation plan (Part 10)

Snapshot 20261201T0531Z, extraction prompt v1. This file is committed on Tuesday 15 December 2026, before anyone
labels. It fixes every target, sample and metric before the measurement.

Number labels used here: **measured** (with its source file), **publisher-reported**, **estimate**, **target**.
Every count about the drawn samples was measured on 15 December 2026 from the files named.

## 1. Rules of this plan

1. **Targets are fixed now and are not changed after measuring.** A miss is reported as a miss: the number, the
   target and the words "target missed" go in the result file and in `docs/status.md`. No target is lowered, no
   metric is redefined and no sample is redrawn after a result is seen.
2. **Fixing a method after this commit.** If a query or script has a real bug, the fix goes in section 14 ("Changes
   after commit") with the date and the reason, and the result from before the fix is reported too.
3. **Samples are deterministic.** Each sample is drawn by md5 order with the query written in this file. A result
   file repeats its query and names the git commit of the inputs it read.
4. **Labellers are blind to AI output.** Until their labels are committed, B1 labellers do not open:
   - `data/rules*`, `reports/coverage*.csv`, `reports/match_results*.csv` or `reports/agreement*.csv`;
   - the Streamlit trial view, the API `/trials/{nct_id}/criteria` endpoint, or the MCP tools for these trials.

   The two labellers do not discuss lines until both files are committed. Blinding is per line, not total (see
   section 13).
5. **Small samples are reported as counts.** Every proportion is given as k of n, plus a 95% Wilson interval. A
   per-field value with fewer than 10 items is reported as a count only.
6. **Every result is recorded.** It goes in its own file under `reports/`, and a summary line goes in
   `docs/status.md`.

## 2. Schedule and owners

| When | What | Who |
|---|---|---|
| Tue 15 Dec (tonight) | This plan, `reports/golden_sheet.csv` and `reports/golden_precision_sheet.csv` committed | Pradyumna |
| Wed 16 Dec | B1 labelling: Preksha labels all 120 lines, Pranav labels the 40 overlap lines, each on their own. Both label files are committed before scoring starts | Preksha, Pranav |
| Wed 16 Dec, noon | Matching freeze: the sex and pregnancy fix in `src/eligo/match.py` (#145). Lab matching (#116) is stretch and not part of the freeze | Pradyumna |
| Wed 16 Dec, after the freeze | Agent re-record (`docs/status.md`, Next) | Pradyumna |
| Wed 16 Dec | Sex hand check (#146) | Pradyumna |
| Wed 16 Dec evening | B2 kappa on the committed label files. Preksha and Pranav then reconcile the 40 overlap lines. B1 scoring starts | Pradyumna (kappa and scoring), Preksha and Pranav (reconcile) |
| Wed 16 Dec, after the reconciliation | B1-P: Pranav judges the AI rules on the precision sheet (never before, because the sheet shows AI output) | Pranav |
| Thu 17 Dec morning | B1 and B1-P scoring finished, item equivalence log | Pradyumna |
| Thu 17 Dec | B3 extended (after the freeze, and after Preksha's B1 labels are committed) | Preksha |
| Thu 17 Dec | B4, B5, B6, Chia, agent re-run | Pradyumna |
| Thu 17 Dec evening | All results in, `docs/status.md` updated | Pradyumna |

Effort (estimate):
- Preksha: about 2 to 3 hours for the 120 B1 lines.
- Pranav: about 1 hour for the 40 overlap lines, plus about 1 to 1.5 hours to judge the 78 B1-P rules.

Pradyumna builds the sheets, decides item equivalence and does all scoring, so he does not label or judge.

## 3. Summary of benchmarks and targets

| id | Question | Target | Status on 15 Dec |
|---|---|---|---|
| B1-P | Are the rules extraction writes correct? | precision at least 0.90 (target, README 9.1) | sheet drawn, not judged |
| B1 | Does extraction write the rules a correct reading needs? | recall at least 0.70 (target); a second precision is reported, no target | sheet drawn, not labelled |
| B2 | Do two people label the same line the same way? | Cohen's kappa at least 0.70 (target) | not labelled |
| Chia | Do our fields agree with an independent annotated corpus? | none (report only; see 6) | not started |
| Crosscheck | Do LLM age and sex rules agree with the registry fields? | agreement at least 0.85 (target, README 9.1) | measured: met on the 30-trial sample, missed on the wide sample |
| B3 | Is each matching outcome correct for a patient and trial pair? | at least 18 of 20 per outcome (target) | measured: 19 of 20 exclusions (3 Dec); extension not started |
| B4 | Are the exclusions Eligo finds beyond the registry fields correct? | at least 18 of 20 Eligo-only exclusions correct (target) | not started |
| Agent | Does the agent explain results correctly and decline what it must? | none (measured, report only) | measured: v1, v2, v3 |
| B5 | Does screening a pair take less time with Eligo's output? | none (indicative only) | not started |
| B6 | What does extraction and the API cost, and how fast is it? | none (report only) | partly measured |
| TREC | Does matching agree with TREC Clinical Trials judgments? | none (stretch) | planned, not run before the final |

## 4. B1: golden set (rule correctness)

**Question.** For lines that reach the LLM, does extraction write the rules a correct reading needs (recall)? On
the same random lines it also gives a second precision. The precision target is measured on B1-P (section 4a),
because random lines carry too few AI rules.

**Population.** Lines that were sent to the LLM: categories rule, low_confidence, not_recorded, decline:* or
schema_refused:*. The draw uses only this "sent to the LLM" flag. It does not use what the LLM returned.
- **Out of scope:** lines triaged before the LLM (not_a_criterion, no_section_heading, cohort_specific,
  non_patient_population, inclusion_disjunction, none_declared). The router decides those, and they are reported
  in coverage.
- 30-trial sample: 572 LLM lines in 29 trials (measured, `reports/coverage.csv`).
- Wide sample: 142,752 LLM lines in 9,594 trials (measured, `reports/coverage_wide.csv`).
  - All 30 diabetes trials are also in the wide sample, and all 572 of their LLM lines appear there with the same
    cache key and category (measured, both coverage files).
  - So the wide draw leaves out the 30 diabetes trials: 142,180 lines in 9,565 trials remain (measured).

**Sample.** 120 lines, drawn deterministically:
- 30 from the 30-trial sample, the first 30 in `md5(nct_id || ':' || line_no)` order;
- 90 from the wide sample without the diabetes trials, the first 90 in the same order.
- Drawn (measured, `reports/golden_sheet.csv`): 120 lines from 106 trials (17 diabetes, 89 wide). 52 lines are
  inclusion and 68 exclusion. 10 lines have a parent line and 2 have a section qualifier.

**Overlap for B2.** The first 10 of the diabetes draw and the first 30 of the wide draw (40 lines; `overlap = yes`
in the sheet).

**Selection query.** DuckDB, run from the repo root. It is the query that built the sheet. The only copy is in
`src/eligo/golden_sheet.py` (`python src/eligo/golden_sheet.py --print-sql` prints it), and
`tests/test_golden_sheet.py` checks this file still quotes it word for word:

```sql
WITH llm AS (
  SELECT nct_id, CAST(line_no AS INTEGER) AS line_no, 'diabetes30' AS sample
  FROM read_csv('reports/coverage.csv', all_varchar = true)
  WHERE category IN ('rule', 'low_confidence', 'not_recorded')
     OR category LIKE 'decline:%' OR category LIKE 'schema_refused:%'
  UNION ALL
  SELECT nct_id, CAST(line_no AS INTEGER), 'wide'
  FROM read_csv('reports/coverage_wide.csv', all_varchar = true)
  WHERE (category IN ('rule', 'low_confidence', 'not_recorded')
     OR category LIKE 'decline:%' OR category LIKE 'schema_refused:%')
    AND nct_id NOT IN (SELECT nct_id FROM read_csv('reports/coverage.csv', all_varchar = true))
),
ranked AS (
  SELECT *, row_number() OVER (
    PARTITION BY sample
    ORDER BY md5(nct_id || ':' || CAST(line_no AS VARCHAR)), nct_id, line_no) AS draw_rank
  FROM llm
),
picked AS (
  SELECT * FROM ranked
  WHERE (sample = 'diabetes30' AND draw_rank <= 30) OR (sample = 'wide' AND draw_rank <= 90)
)
SELECT p.sample, p.draw_rank,
       CASE WHEN (p.sample = 'diabetes30' AND p.draw_rank <= 10)
              OR (p.sample = 'wide' AND p.draw_rank <= 30) THEN 'yes' ELSE 'no' END AS overlap,
       p.nct_id, p.line_no, c.section, c.section_qualifier, c.depth,
       CASE WHEN c.depth = 1 THEN par.clean_text END AS parent_text,
       c.clean_text
FROM picked p
JOIN read_parquet('data/flat/20261201T0531Z/criteria_lines.parquet') c
  ON c.nct_id = p.nct_id AND c.line_no = p.line_no
LEFT JOIN read_parquet('data/flat/20261201T0531Z/criteria_lines.parquet') par
  ON par.nct_id = c.nct_id AND par.line_no = c.parent_line_no
ORDER BY p.sample = 'wide', p.draw_rank
```

`sheet_id` is G001 to G120 in that order. `parent_text` is filled only for nested lines (depth 1), as in
`src/eligo/extract.py`.

**The sheet: `reports/golden_sheet.csv`.**
- **Columns:** sheet_id, sample, draw_rank, overlap, nct_id, line_no, section, section_qualifier, depth,
  parent_text, clean_text. Then four empty columns: labeller, rules, decline_reason, note.
- **No AI output.** The sheet holds no category, cache key, rule, span or confidence.
- **Label files.** Each labeller copies it, fills the four columns and commits the copy:
  - Preksha: `reports/golden_labels_preksha.csv`, all 120 rows;
  - Pranav: `reports/golden_labels_pranav.csv`, only the 40 rows with `overlap = yes`.

**Gold standard.**
- Preksha's labels for the 80 lines outside the overlap.
- For the 40 overlap lines, the reconciled label (`reports/golden_labels.csv`). Preksha and Pranav reconcile
  without looking at AI output.
- A line they cannot agree on is left out of B1 scoring and counted in the result.

**What the AI output is.**
- Rules are read from `data/rules/20261201T0531Z` for the 30 diabetes lines and from `data/rules_wide/20261201T0531Z`
  for the 90 wide lines. The line outcome comes from the matching coverage file.
- Primary scoring uses rules with line_category `rule`, the rules matching uses.
- Secondary scoring adds `low_confidence` rules.

**Method.**
1. Within one line, pair AI rules with gold rules one to one. A pair matches when all six parts agree under the
   equivalence rules below: field, op, value, unit, item and window.
2. **Equivalence rules**, fixed now and applied by Pradyumna:
   - **Numbers:** equal as numbers (7.0 equals 7).
   - **Age:** equal after converting to years (12 months equals 1 year).
   - **Window:** equal after converting to days (1 week = 7 days, 1 month = 30 days, 1 year = 365 days).
   - **Lab unit:** equal ignoring case and spaces; no conversion between units (mmol/mol is not %).
   - **Text terms (value for conditions, medications and procedures, item for labs):** equal when they name the same
     concept: case, spacing, plural, word order and a standard abbreviation do not matter (HbA1c, A1C and glycated
     hemoglobin are one item; T2DM and type 2 diabetes mellitus are one condition). A broader or narrower term does
     not match ("heart disease" is not "heart failure"; "diabetes" is not "type 2 diabetes").
   - **Op:** must be identical (gt is not gte).
3. Every text-term judgment goes in `reports/golden_equivalence.csv`: sheet_id, AI term, gold term, same (yes or no)
   and reason. It is committed with the results, so anyone can check it.

**Metrics.**
- Precision = matched AI rules / all AI rules on the 120 lines.
- Recall = matched gold rules / all gold rules.
- A gold decline line has no gold rules. AI rules on it count against precision.
- An AI decline on a line with gold rules counts against recall.
- **Primary values** use rule-category AI rules, pooled over the 120 lines. They are also reported per sample
  (diabetes30, wide) and per field. Recall carries the B1 target; precision here is the second precision,
  reported with no target.
- **Secondary values (no target):**
  - precision and recall with low_confidence rules added;
  - lenient precision (field and op only);
  - line decision agreement (rules or decline, and the decline reason);
  - a count of the note codes below.

**Why precision is the primary metric.** Extraction is built to decline rather than guess. A line it cannot encode
goes to a person as a decline, so a missed rule costs coordinator time, while a wrong rule can wrongly exclude a
patient. Precision has the higher target for that reason.

**Why precision has its own sample (B1-P).** The 120 random lines carry only 24 rule-category AI rules on 20 lines,
and 14 low_confidence rules on 8 lines (measured, `data/rules_wide/20261201T0531Z` joined to the sheet; the 30
diabetes lines have the same cache keys in both rule sets). One wrong rule would move precision by about 0.04. So the
0.90 target is measured on B1-P, and the precision from these 120 lines is reported beside it with no target.

**Target.** Primary recall at least 0.70 (target). The second precision has no target.

**Output.** `reports/eval_golden.md` (B1 and B2), plus the label files and `reports/golden_equivalence.csv`.

**Owner and date.** Labels: Preksha and Pranav, Wednesday 16 December. Scoring: Pradyumna, Wednesday evening to
Thursday 17 December morning.

## 4a. B1-P: precision sample

**Question.** Are the rules extraction writes, the ones matching uses, correct?

**Sample.** 60 wide-sample lines with category `rule`, not in `reports/golden_sheet.csv`, the first 60 in
`md5('b1p:' || nct_id || ':' || line_no)` order. Lines of the 30 diabetes trials can be drawn: their rules are the
same in both rule sets.

**Selection query.** DuckDB, run from the repo root. Like the B1 query, its only copy is in
`src/eligo/golden_sheet.py`, and the test checks this quote:

```sql
WITH cand AS (
  SELECT nct_id, CAST(line_no AS INTEGER) AS line_no
  FROM read_csv('reports/coverage_wide.csv', all_varchar = true)
  WHERE category = 'rule'
    AND nct_id || ':' || line_no NOT IN (
      SELECT nct_id || ':' || line_no FROM read_csv('reports/golden_sheet.csv', all_varchar = true))
),
picked AS (
  SELECT *, row_number() OVER (
    ORDER BY md5('b1p:' || nct_id || ':' || CAST(line_no AS VARCHAR)), nct_id, line_no) AS draw_rank
  FROM cand
  QUALIFY draw_rank <= 60
)
SELECT p.draw_rank, p.nct_id, p.line_no, r.rule_index, c.section,
       CASE WHEN c.depth = 1 THEN par.clean_text END AS parent_text,
       c.clean_text, r.field, r.op, r.value_number, r.value_text, r.unit, r.item, r.window, r.source_span
FROM picked p
JOIN read_parquet('data/flat/20261201T0531Z/criteria_lines.parquet') c
  ON c.nct_id = p.nct_id AND c.line_no = p.line_no
LEFT JOIN read_parquet('data/flat/20261201T0531Z/criteria_lines.parquet') par
  ON par.nct_id = c.nct_id AND par.line_no = c.parent_line_no
JOIN read_parquet('data/rules_wide/20261201T0531Z/rules.parquet') r
  ON r.nct_id = p.nct_id AND r.line_no = p.line_no AND r.line_category = 'rule'
ORDER BY p.draw_rank, r.rule_index
```

**Measured.** 78 rule-category AI rules on the 60 lines, from 60 trials (measured,
`reports/golden_precision_sheet.csv`).
- By field: condition_present 26, age 24, lab_range 14, pregnancy 5, medication_within 5, sex 2,
  procedure_within 2.
- By section: 45 inclusion, 33 exclusion.

**The sheet: `reports/golden_precision_sheet.csv`.** One row per AI rule:
- **Columns:** sheet_id (P001 to P078), draw_rank, nct_id, line_no, rule_index, section, parent_text, clean_text,
  field, op, value, unit, item, window and source_span.
- **Empty columns for the judge:** judge, correct (yes or no) and note.
- **It shows AI output on purpose:** the judge checks each rule against its line.

**Judge.** Pranav, Wednesday 16 December, after the 40 overlap lines are reconciled. He never judges before then,
because the sheet shows AI output and his overlap labels must be blind. Pradyumna does not judge.

**What "correct" means.** A rule is correct when it equals, under the B1 equivalence rules (section 4), a rule
that a labeller following the labelling guide (appendix) would write for the line. This includes "each rule must
be true on its own".
- A rule on a line the guide says to decline is not correct.
- A correct rule on a line where other rules are missing is still correct: missing rules are recall, measured in B1.
- Where the judge is unsure whether two text terms name the same concept, he writes the question in note, and
  Pradyumna decides it in `reports/golden_equivalence.csv` with the B1 equivalence rules.

**Metric.** Precision = correct rules / 78, pooled. It is also reported per field (counts only below 10 rules) and
per section. One wrong rule moves it by about 0.013. 0.90 is met with at most 7 wrong rules (71 of 78 = 0.910;
70 of 78 = 0.897).

**Target.** Precision at least 0.90 (target, README section 9.1). This is the primary precision.

**Output.** `reports/eval_golden.md`, with B1 and B2. **Owner and date.** Judging: Pranav, Wednesday 16 December
after the reconciliation. Scoring: Pradyumna, Thursday 17 December morning.

## 5. B2: inter-labeller agreement

**Question.** Is the labelling task clear enough that two people agree?

**Sample.** The 40 overlap lines (section 4).

**Labels.** Preksha's and Pranav's committed label files, before reconciliation.

**Method.** Each line gets one category per labeller: "rules" (one or more rules written) or one of the five decline
reasons (out_of_catalog, subjective, administrative, not_patient_criterion, ambiguous). That gives 6 categories.
Cohen's kappa is computed on the 40 pairs. Also reported, with no target:
- raw agreement;
- on lines where both wrote rules, the share of rules that match under the B1 equivalence rules.

**Target.** Cohen's kappa at least 0.70 (target).

**Output.** `reports/eval_golden.md`. **Owner and date.** Pradyumna, Wednesday 16 December evening, before
reconciliation.

## 6. Chia (external comparison)

**Source.** Kury F. et al. 2020, Chia, an annotated corpus of clinical trial eligibility criteria (Scientific Data).
- Licence: CC BY 4.0 (publisher-reported).
- About 1,000 trials (publisher-reported; to be confirmed from the download).
- Chia is cited in the result file.

**Question.** Where Chia and Eligo look at the same criteria line, do they find the same kinds of criteria?

**Sample.**
- All Chia trials whose NCT ID is in our snapshot and in the wide sample (replay, no API cost).
- Within those trials, only Chia criteria whose text still matches one of our `clean_text` lines. The match is
  exact after lowercasing and collapsing whitespace.
- Counts are reported at each step: Chia trials, trials in the snapshot, trials in the wide sample, aligned lines.
- **If fewer than 200 lines align**, the missing Chia trials can be extracted for about $0.00006 per line. That
  estimate comes from `reports/batch_spend.json`: 8.0024 USD for 131,496 batch entries. Recording needs the user's
  approval of the cost first.

**Field map.** It covers only the fields both sides have:

| Chia annotation | Eligo field |
|---|---|
| age (Person entity with a Value) | age |
| sex or gender (Person entity) | sex |
| Condition, no Negation | condition_present |
| Condition with Negation | condition_absent |
| pregnancy (Condition or Observation naming pregnancy) | pregnancy |
| Measurement with a Value | lab_range |
| Drug with a Temporal | medication_within |
| Procedure with a Temporal | procedure_within |

**Method.** For each aligned line and each field: does Chia have it, and does Eligo have a rule-category rule of
that field? Values are not compared, because Chia annotates text spans, not rules.

**Metrics.** Per field and pooled, field presence only:
- precision = both / Eligo;
- recall = both / Chia.

**Target.** None. The two schemes differ (spans against typed rules), so this is an external comparison, reported
only.

**Output.** `reports/eval_chia.md`. **Owner and date.** Pradyumna, Thursday 17 December.

## 7. Registry crosscheck (measured)

**Question.** Do the LLM's age and sex rules agree with the registry's structured fields?

**Method.**
- Already built: `src/eligo/crosscheck.py`.
- Agreement = agree / (agree + boundary + disagree + llm_only), only where the LLM wrote a rule.

**Target.** At least 0.85 (target, README section 9.1).

| sample | agreement | result | source |
|---|---|---|---|
| 30-trial sample | 32 / 36 = 0.889 | target met | measured, `reports/agreement.md` |
| wide sample, all fields | 8,275 / 10,069 = 0.822 | target missed | measured, `reports/agreement_wide.md` |
| wide sample, age only (age_min and age_max combined) | (5,463 + 2,450) / (6,397 + 2,983) = 7,913 / 9,380 = 0.844 | below 0.85 | measured, computed from the age_min and age_max rows of `reports/agreement_wide.md` |
| wide sample, sex only | 362 / 689 = 0.525 | below 0.85 | measured, `reports/agreement_wide.md` |

**Main cause of the wide-sample miss: sex.**
- Of 327 sex disagreements, 246 (75.2%) are subgroup lines (measured, `reports/sex_disagreement_wide.md`). Example:
  an exclusion line about pregnant women, where a whole-sex rule was written from a subgroup.
- Sex is not the only cause: age alone is 0.844, also below the target.

**Sex hand check (#146).** 20 rows (measured selection, `reports/sex_disagreement_check.md`, built by
`src/eligo/sex_disagreement.py`). Pradyumna fills the "who is right" and "note" columns by Wednesday 16 December and
reports the counts (registry, LLM, both partly). No target.
It explains the miss; it does not change the measured agreement.

## 8. B3: matching hand check

**Question.** For a patient and trial pair, is Eligo's outcome right, given the trial's criteria lines and the
patient's record?

**First measurement (kept as is).** 19 of 20 exclusions correct (measured, `reports/spot_check_matching.md`,
Pradyumna, 3 December 2026). Target at least 18 of 20: met.

**Extended check.**
- **Who and when:** Preksha, Thursday 17 December. It runs after the Wednesday noon freeze (#145), on the frozen
  `reports/match_summary.csv` (30-trial sample, 50 Synthea patients). The result file names the freeze commit.
  Preksha does it after her B1 labels are committed, because B3 shows her the AI rules.
- **Sample:** 20 pairs for each of excluded, possible_needs_info and possible_match, a fresh md5 draw.
  - It leaves out the 20 pairs already checked on 3 December.
  - It also leaves out the two inline-cohort trials, as the first check did (known limit, `docs/status.md`). The
    result file reports how many pairs per outcome that filter removes.
- **Selection query (DuckDB, repo root):**

```sql
SELECT rollup, k, patient_id, nct_id FROM (
  SELECT rollup, patient_id, nct_id,
         row_number() OVER (PARTITION BY rollup
                            ORDER BY md5(patient_id || nct_id), patient_id, nct_id) AS k
  FROM read_csv('reports/match_summary.csv', all_varchar = true)
  WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
    AND nct_id NOT IN ('NCT05651919', 'NCT07702890')
    AND left(patient_id, 8) || ':' || nct_id NOT IN (
      '922fb35e:NCT07467460', 'dd9da64b:NCT04101669', '144c2edf:NCT07827625', 'd57841fa:NCT07602036',
      '7512bbb4:NCT07881458', '982750f4:NCT07659574', '46976cf7:NCT07827625', 'dde1d9b3:NCT06180837',
      '24660ff1:NCT05000996', '5e7ebf2c:NCT07420023', 'e08cd545:NCT06694155', 'a2fb233f:NCT07083336',
      '24660ff1:NCT07083336', 'd15b23ed:NCT07602036', '9661a432:NCT06694155', 'd3cb6736:NCT04101669',
      '76b20010:NCT07467460', '2c167999:NCT06180837', '144c2edf:NCT02861781', '6f45f2e9:NCT07420023')
) WHERE k <= 20
ORDER BY rollup, k
```

  A dry run on the pre-freeze outputs (15 December) returned 60 rows. It checks only that the query runs; it is not
  the measurement.

- **What "correct" means:**
  - **excluded:** the failing rule states what its line says, and the patient's record really fails that line.
  - **possible_needs_info:** no rule-category line should have excluded the patient, and each unknown rule really
    cannot be decided from the record.
  - **possible_match:** every rule-category line really passes for the patient. Lines Eligo declined or triaged are
    not judged: they go to the coordinator by design.
- **Metric:** correct pairs out of 20, per outcome.
- **Target:** at least 18 of 20 for each outcome (target). Each outcome is met or missed on its own.
- **Output:** `reports/eval_matching.md`, with the same columns as the 3 December check: patient, age, sex, trial,
  rule(s), line text, correct (yes or no), note.

## 9. B4: registry-only baseline

**Question.** The registry already gives minimum age, maximum age and sex. Which exclusions does Eligo add beyond
those, and are they right?

**Baseline.** A pair is excluded by the registry when the patient's completed age at 2026-12-01 is below
`min_age_years` or above `max_age_years`, or the trial's sex is FEMALE or MALE and the patient is the other sex.
The fields come from `data/flat/20261201T0531Z/trials.parquet`.

**Measured after the freeze.** On the frozen `reports/match_summary.csv`, counts of:
- pairs both exclude;
- Eligo-only exclusions;
- registry-only exclusions (where Eligo lacks an age or sex rule).

**Sample.** The first 20 Eligo-only exclusions in md5 order. The same two inline-cohort trials are left out, as in
B3. If fewer than 20 exist, all are checked and n is reported.

```sql
WITH p AS (
  SELECT Id AS patient_id, GENDER AS gender,
         date_sub('year', CAST(BIRTHDATE AS DATE), DATE '2026-12-01') AS age_years
  FROM read_csv('data/patients/csv/patients.csv', all_varchar = true)
  WHERE DEATHDATE IS NULL OR DEATHDATE = ''
),
t AS (
  SELECT nct_id, sex, min_age_years, max_age_years
  FROM read_parquet('data/flat/20261201T0531Z/trials.parquet')
),
pairs AS (
  SELECT s.patient_id, s.nct_id, s.rollup,
         coalesce(p.age_years < t.min_age_years, false)
      OR coalesce(p.age_years > t.max_age_years, false)
      OR (t.sex = 'FEMALE' AND p.gender = 'M')
      OR (t.sex = 'MALE' AND p.gender = 'F') AS registry_excludes
  FROM read_csv('reports/match_summary.csv', all_varchar = true) s
  JOIN p USING (patient_id) JOIN t USING (nct_id)
)
SELECT patient_id, nct_id FROM pairs
WHERE rollup = 'excluded' AND NOT registry_excludes
  AND nct_id NOT IN ('NCT05651919', 'NCT07702890')
ORDER BY md5('b4:' || patient_id || nct_id), patient_id, nct_id
LIMIT 20
```

The `'b4:'` prefix gives a draw separate from B3. A pair that lands in both is judged in both.

**Correct.** As for B3 excluded.

**Target.** At least 18 of 20 Eligo-only exclusions correct (target).

**Output.** `reports/eval_baseline.md`. **Owner and date.** Pradyumna, Thursday 17 December.

## 10. Agent (measured)

**Question.** Does the Part 7 agent explain match results with word-for-word quotes, and decline eligibility
questions?

**Measured so far.** The same 12 questions for each prompt version, model claude-haiku-5-5. Costs are at the
standard price, which is publisher-reported.

| prompt | LLM calls | tokens in / out | cost | source |
|---|---|---|---|---|
| v1 | 10 | 86,639 / 5,639 | $0.0115 | `reports/agent_eval_v1.md` |
| v2 | 10 | 90,560 / 5,340 | $0.0117 | `reports/agent_eval_v2.md` |
| v3 | 11 | 122,335 / 6,021 | $0.0152 | `reports/agent_eval.md` |

All measured. In v3, all 12 answers quote word for word, both eligibility questions are declined, and one answer
(R08) passed after a repair (measured, `reports/agent_eval.md`).

**Remaining.**
- The final re-record after the matching freeze (#145), Wednesday 16 December (`docs/status.md`, Next).
- Then a re-run of `src/eligo/agent_eval.py` and a comparison with v3: the same table, plus any answer whose route
  or quotes changed.

**Target.** None. The questions are fixed and v3's smaller errors are accepted and documented.

**Output.** `reports/agent_eval.md`. **Owner and date.** Pradyumna, Thursday 17 December.

## 11. B5 and B6: timing, cost and latency (report only)

### B5: screening time (small internal test)

**Question.** Does a person screen a pair faster with Eligo's output than from the criteria text alone?

**Sample.** 10 pairs from the frozen `reports/match_summary.csv`:
- rollup excluded, possible_needs_info or possible_match;
- the first 10 in `md5('b5:' || patient_id || nct_id)` order;
- not in B3 or B4.

**Method.**
- Pradyumna screens the first 5 from the criteria text and the patient record only, and the last 5 with Eligo's
  screen view (rule outcomes with reasons, and the lines Eligo did not encode).
- Minutes per pair are recorded, with any pair where his decision differs from Eligo's.

**Metric.** Median minutes per pair, per arm.

**Target.** None. One reader, 10 pairs, different pairs per arm, and a reader who knows the system: indicative only,
not a study.

**Output.** `reports/eval_timing.md`. **Owner and date.** Pradyumna, Thursday 17 December.

### B6: token cost and latency

**Question.** What does one extracted line, one agent answer and one API request cost in money and time?

**Method.**
- **Extraction:** tokens and `latency_ms` per entry from `outputs/cache` (interactive record, 625 entries,
  measured). Report the median and the 90th percentile.
- **Batch cost per line** from `reports/batch_spend.json`. It stays an estimate until the Anthropic Console bill
  confirms it. Batch entries have no latency.
- **Agent:** tokens and latency per call from `outputs/cache_agent`.
- **API:** run the FastAPI app locally in replay, send 20 requests each to:
  - `POST /screen`;
  - `GET /screen/{screen_id}/why`;
  - `GET /trials/{nct_id}/patients`.

  Report the median and 90th percentile, and name the machine.

**Target.** None.

**Output.** `reports/eval_cost_latency.md`. **Owner and date.** Pradyumna, Thursday 17 December.

## 12. TREC Clinical Trials (planned, not run before the final; stretch)

**Question.** On public patient topics with expert judgments, does Eligo exclude the trials judged "excluded" and
keep the trials judged "eligible"?

**Method, written out for later.**
1. **Data.** Take the TREC Clinical Trials track topics (synthetic patient descriptions) and qrels. Each judged
   trial is labelled not relevant, excluded or eligible (publisher-reported scheme; to be checked on the track
   page).
2. **Topics.** Keep topics whose patient fits Eligo's patient model: age, sex and coded conditions.
3. **Patients.** Convert each kept topic by hand into a structured patient. The person converting does not see
   Eligo's output.
4. **Trials.** Keep judged trials labelled excluded or eligible that are in our snapshot.
5. **Run.** Extract their lines (recording needs cost approval first) and run matching.
6. **Metrics:**
   - share of "excluded" judgments that Eligo excludes;
   - share of "eligible" judgments that Eligo wrongly excludes.

**Limits.** TREC judges against free text. The hand conversion loses detail, and some trials have changed since
judging.

**Owner and date.** Not assigned; after the final.

## 13. Limits

- **Blinding is per line, not total.** Preksha ran the wide extraction, so she has seen AI output for the system
  as a whole. Rule 4 keeps her from the AI output of the drawn lines until her labels are committed; it cannot make
  her unaware of how extraction behaves. Pranav sees AI output (B1-P) only after his overlap labels are reconciled.
- **Pradyumna has seen AI output throughout** and decides text-term equivalence. Every such decision is written
  in `reports/golden_equivalence.csv`, so it can be checked.
- **B1 covers only lines that reach the LLM.** Lines the router triages before the LLM are outside it.
- **The matching checks (B3, B4, B5) use the 30-trial sample and 50 Synthea patients** generated for that diabetes
  sample.
- **Lab matching (#116) is stretch.** Unless it lands, lab rules stay unknown in matching, which shapes the
  possible_needs_info pairs in B3.

## 14. Changes after commit

None yet. Any change to a method after 15 December is logged here with the date and the reason (rule 2).
1. 16 Dec: A reconciled overlap line with no agreement keeps its row with `rules` and `decline_reason` empty and `NO_AGREEMENT` in `note` (the plan didn't say how the file marks it).

2. 16 Dec: A B1-P judge note is treated as an equivalence question only if it contains "?" (the plan defined no marker).

3. 16 Dec: Section 4's paragraph "Why precision is the primary metric" contradicts the metric definition: recall carries the B1 target, and precision's target is measured on B1-P. No target or metric changes.

4. 16 December 2026: B2 rule-level agreement is computed as matched pairs / (matched pairs + unpaired Preksha rules + unpaired Pranav rules), with rules paired one to one under the B1 equivalence rules. Reason: section 5 does not fix the formula; this one treats both labellers equally and counts each rule once. It has no target.

5. 17 December 2026: B4 (and B3 extended) use reports/match_summary.csv as of commit 9b7f814: 189 living patients, lab matching (#116) and the #142 mapping, instead of the frozen file named in sections 8 and 9, because the checks should judge the system as delivered. The freeze file's B4 counts are reported alongside. Section 13's "50 Synthea patients" and "lab matching is stretch" no longer describe these inputs. A pair with several failing rules counts as correct only if every failing rule is right. Decided before any pair was judged.

6. 17 December 2026: B5 draws its 10 pairs from reports/match_summary.csv as of commit 9b7f814, for the same reason as item 5 (judge the system as delivered). Decided before drawing.

7. 17 December 2026: the plan gives no B5 query. The draw applies section 11's three conditions as SQL, with the plan's B3 query for the B3 extended pairs and the 20 pairs of reports/eval_baseline_check.md for B4; the query is written into reports/eval_timing.md. Decided before timing.

---

# Appendix: B1 labelling guide (one page)

**Your task.** For each row of your label file, read `clean_text` (and `parent_text` if it is filled). Then fill:
- **labeller:** your name.
- **rules:** the rules a correct reading of the line gives. Leave it empty if you decline.
- **decline_reason:** one of out_of_catalog, subjective, administrative, not_patient_criterion, ambiguous. Leave it
  empty if you wrote rules.
- **note:** optional. Use these codes where they apply: OR, AND, COHORT, PARTIAL (see below), plus any comment.

Fill exactly one of rules and decline_reason. Do not look at any AI output (section 1, rule 4).

**Rule format.** One rule is `field | op | value | unit | item | window`, with empty parts left blank. Separate rules
with `;`.

| field | op | value | unit | item | window |
|---|---|---|---|---|---|
| age | gte, lte, gt, lt, eq | number | years, months, weeks or days | | |
| sex | eq | male or female | | | |
| condition_present | present | short condition term | | | |
| condition_absent | absent | short condition term | | | |
| pregnancy | present or absent | | | | |
| lab_range | gte, lte, gt, lt, eq | number | unit as written (%, mg/dL, mmol/mol) | lab test name | |
| medication_within | present or absent | short medication term | days, weeks, months or years | | number |
| procedure_within | present or absent | short procedure term | days, weeks, months or years | | number |

**Six reading rules.**
1. **Write what the line says; never invert it.**
   - On an exclusion line, "Active tuberculosis" is `condition_present`.
   - `condition_absent` is only for a line that says "no", "without" or "free of".
2. **Each rule must be true on its own.** Eligo applies every rule on a line separately, and any rule that fails
   excludes the patient. Use `section` only for this test.
   - **Inclusion "A or B":** a rule for A alone would wrongly require A. Decline as `ambiguous`, note OR.
   - **Exclusion list "A, B or C":** write one rule each. Each one alone excludes, which is what the line means.
   - **Exclusion "A and B together"** (women over 50 with diabetes): decline as `ambiguous`, note AND. The
     exception is when one part implies the other: "Women who are pregnant" is `pregnancy | present` alone, with no
     sex rule, because a sex rule alone would exclude every woman.
3. **A range is two rules** (gte and lte). "18 to 45", "18-45" and "between 18 and 45" include both ends. "Over 18"
   and "> 18" are gt. "Under 65" and "< 65" are lt. "Up to 65" is lte.
4. **If any part of the line needs something outside the table** (breastfeeding, contraception, BMI, ECOG,
   duration of a disease, a score or stage), decline the whole line as `out_of_catalog`. If the rest could be
   encoded, add note PARTIAL.
5. **The parent line gives context only.** For example, it can give the window ("within 90 days prior to
   screening:"). A line or parent that applies to only one cohort or arm ("for healthy controls:") is declined as
   `ambiguous`, note COHORT.
6. **No sex rule for "men and women"** or "male or female". Encode the rest of the line. If nothing else is on the
   line, decline as `ambiguous`.

**Decline reasons.**
- **subjective:** depends on an investigator's judgment.
- **administrative:** consent, visits, language, logistics.
- **not_patient_criterion:** about a caregiver, donor or site.
- **ambiguous:** cannot be read one way, cannot be written as rules that are each true on their own, or not a
  criterion.

**Worked examples.** These are real lines that are not in the sheet.

| line | section | label |
|---|---|---|
| NCT07420023 line 4: "Be between 18 and 45 years of age." | inclusion | `age \| gte \| 18 \| years \| \| ; age \| lte \| 45 \| years \| \|` |
| NCT06694155 line 3: "Males and females ages 50-70 years." | inclusion | `age \| gte \| 50 \| years \| \| ; age \| lte \| 70 \| years \| \|` (no sex rule) |
| NCT07549373 line 12: "Women who are pregnant" | exclusion | `pregnancy \| present \| \| \| \|` (no sex rule) |
| NCT07083336 line 45: "Pregnant or breastfeeding women;" | exclusion | decline out_of_catalog, note PARTIAL |
| NCT06805786 line 8: "Baseline HbA1c ≥ 7.5%" | inclusion | `lab_range \| gte \| 7.5 \| % \| HbA1c \|` |
| NCT07053293 line 7: "HbA1c = 7.0-11%" | inclusion | `lab_range \| gte \| 7.0 \| % \| HbA1c \| ; lab_range \| lte \| 11 \| % \| HbA1c \|` |
| NCT05000996 line 10: "A history of coronary artery disease, stroke, heart failure, HIV infection, or untreated viral hepatitis" | exclusion | five rules: `condition_present \| present \| coronary artery disease \| \| \|` and the same for stroke, heart failure, HIV infection, untreated viral hepatitis |
| NCT07889388 line 4: "Diagnosis of type 1 diabetes mellitus, type 2 diabetes mellitus, or gestational diabetes mellitus." | inclusion | decline ambiguous, note OR |
| NCT07605572 line 12: "Patients who have undergone cataract surgery or vitrectomy within the past 6 months." | exclusion | `procedure_within \| present \| cataract surgery \| months \| \| 6 ; procedure_within \| present \| vitrectomy \| months \| \| 6` |
| NCT07881458 line 17, parent "Have taken any of the following within 90 days prior to screening": "insulin" | exclusion | `medication_within \| present \| insulin \| days \| \| 90` |
| NCT07420023 line 16: "Have had antibiotic treatment within three months before baseline." | exclusion | `medication_within \| present \| antibiotic \| months \| \| 3` |
| NCT07911007 line 16, parent "for healthy controls:": "age >30 years" | inclusion | decline ambiguous, note COHORT |
| NCT07083336 line 46: "Any other conditions deemed unsuitable for trial participation by the investigator." | exclusion | decline subjective |
| NCT05651919 line 5: "Patient attending a scheduled cardiology or endocrinology follow-up visit" | inclusion | decline administrative |
