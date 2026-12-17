# B4: registry-only baseline (Part 10, #123)

Measured 2026-12-17 by `src/eligo/eval_baseline.py`, as fixed in `docs/evaluation_plan.md` section 9. No LLM calls.

**Question (plan).** The registry already gives minimum age, maximum age and sex. Which exclusions does Eligo add beyond those, and are they right?

**Baseline (plan).** A pair is excluded by the registry when the patient's completed age at 2026-12-01 is below `min_age_years` or above `max_age_years`, or the trial's sex is FEMALE or MALE and the patient is the other sex.

**Inputs.** The sample, the score and the main counts use the current match outputs (189 living patients, lab matching #116, the #145 sex and pregnancy fixes, the #142 mapping). The plan named the frozen match_summary.csv of commit 77c2b80; its counts are a second table, with no sample.

## Result

**20 of 20 = 1.000 (95% Wilson interval 0.839 to 1.000) Eligo-only exclusions correct. Target at least 18 of 20: target met.** (measured, `reports/eval_baseline_check.md`)

## Counts on the current input (`reports/match_summary.csv`)

| count | pairs | source |
|---|---|---|
| rows in match_summary.csv | 5,670 | measured, `reports/match_summary.csv` |
| pairs joined to a living patient and a trial (the plan's query) | 5,670 (189 patients x 30 trials) | measured, `reports/match_summary.csv` |
| both exclude | 1,454 | measured, `reports/match_summary.csv` |
| Eligo-only exclusions | 1,505 | measured, `reports/match_summary.csv` |
| Eligo-only exclusions after the inline-cohort filter | 1,228 | measured, `reports/match_summary.csv` |
| registry-only exclusions | 417 | measured, `reports/match_summary.csv` |
| neither excludes | 2,294 | measured, `reports/match_summary.csv` |

The inline-cohort filter (NCT05651919, NCT07702890) removes 277 Eligo-only pairs (NCT05651919 137, NCT07702890 140).
Both + Eligo-only + registry-only + neither = 5,670, equal to the joined pairs.

### Registry-only exclusions by the registry field that excludes

| registry field | Eligo rollup | pairs | of which Eligo has a rule result for that field |
|---|---|---|---|
| max age | possible_needs_info | 193 | 0 |
| max age | no_rules | 138 | 0 |
| sex | possible_needs_info | 56 | 0 |
| sex | possible_match | 28 | 0 |
| min age | possible_needs_info | 2 | 0 |

Registry-only pairs where Eligo has an age rule result (min or max age) or a sex rule result (sex) in `reports/match_results.csv`: 0 of 417 (measured). The plan describes registry-only exclusions as pairs "where Eligo lacks an age or sex rule".

## Counts on the plan's original input (`git show 77c2b80:reports/match_summary.csv`, no sample)

| count | pairs | source |
|---|---|---|
| rows in match_summary.csv | 1,500 | measured, `git show 77c2b80:reports/match_summary.csv` |
| pairs joined to a living patient and a trial (the plan's query) | 1,500 (50 patients x 30 trials) | measured, `git show 77c2b80:reports/match_summary.csv` |
| both exclude | 352 | measured, `git show 77c2b80:reports/match_summary.csv` |
| Eligo-only exclusions | 330 | measured, `git show 77c2b80:reports/match_summary.csv` |
| Eligo-only exclusions after the inline-cohort filter | 256 | measured, `git show 77c2b80:reports/match_summary.csv` |
| registry-only exclusions | 101 | measured, `git show 77c2b80:reports/match_summary.csv` |
| neither excludes | 717 | measured, `git show 77c2b80:reports/match_summary.csv` |

The inline-cohort filter (NCT05651919, NCT07702890) removes 74 Eligo-only pairs (NCT05651919 34, NCT07702890 40).
Both + Eligo-only + registry-only + neither = 1,500, equal to the joined pairs.

## Sample

The first 20 Eligo-only exclusions in md5 order, the two inline-cohort trials left out. Drawn: 20 of 1,228 (measured, `reports/match_summary.csv`).

**Correct** (as for B3 excluded): the failing rule states what its line says, and the patient's record really fails that line. A pair with several failing rules is correct only if every failing rule is right.

Selection query (DuckDB, repo root; `docs/evaluation_plan.md` section 9, verbatim):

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

| # | patient | trial |
|---|---|---|
| 1 | 62f60bdb | NCT07881458 |
| 2 | 62beb9a9 | NCT07549373 |
| 3 | e08cd545 | NCT07467460 |
| 4 | aee51cc7 | NCT07083336 |
| 5 | 6f45f2e9 | NCT07549373 |
| 6 | 4aaa0001 | NCT07549373 |
| 7 | 86694380 | NCT07911007 |
| 8 | ae9588e2 | NCT07467460 |
| 9 | 623d58fd | NCT07662213 |
| 10 | 99177594 | NCT07881458 |
| 11 | c3197b59 | NCT07662213 |
| 12 | c0a47dee | NCT04101669 |
| 13 | f554427c | NCT07662213 |
| 14 | 942cb10d | NCT07467460 |
| 15 | b848f61c | NCT07889388 |
| 16 | 9d45409f | NCT06180837 |
| 17 | 221ab1a1 | NCT04101669 |
| 18 | 8e24bdd8 | NCT06805786 |
| 19 | 13680ca8 | NCT07467460 |
| 20 | 96008de5 | NCT07053293 |

### Judged rows (copied from the sheet)

| # | patient | trial | correct | note |
|---|---|---|---|---|
| 1 | 62f60bdb | NCT07881458 | yes | Type 2 diabetes is required and is not in the patient's record. |
| 2 | 62beb9a9 | NCT07549373 | yes | Patient meets the age and sex criteria but lacks the required type 2 diabetes diagnosis. |
| 3 | e08cd545 | NCT07467460 | yes | Alzheimer's diagnosis is required and absent. The alternative biomarker tests do not replace the diagnosis requirement. |
| 4 | aee51cc7 | NCT07083336 | yes | Both type 2 diabetes and NAFLD are required. Absence of type 2 diabetes is sufficient to fail. |
| 5 | 6f45f2e9 | NCT07549373 | yes | Both rules correctly fail: type 2 diabetes is absent and HbA1c 6.2% is below the 6.5% minimum. Lab unit and date are valid. |
| 6 | 4aaa0001 | NCT07549373 | yes | Patient meets the age and sex criteria but lacks the required type 2 diabetes diagnosis. |
| 7 | 86694380 | NCT07911007 | yes | Active type 2 diabetes (44054006) is a subtype of diabetes (73211009), violating the requirement of no previous diabetes diagnosis. |
| 8 | ae9588e2 | NCT07467460 | yes | Alzheimer's diagnosis is required and absent. Alternative biomarker tests do not replace the diagnosis requirement. |
| 9 | 623d58fd | NCT07662213 | yes | HbA1c 6% is below the 7% lower bound. Lab unit and date are valid. |
| 10 | 99177594 | NCT07881458 | yes | Type 2 diabetes is required and is not in the patient's record. |
| 11 | c3197b59 | NCT07662213 | yes | HbA1c 6.4% is below the 7% lower bound. Lab unit and date are valid. |
| 12 | c0a47dee | NCT04101669 | yes | Both rules correctly fail: type 2 diabetes is absent and HbA1c 6.3% is below the 7.5% minimum. The result from 2025-12-27 is within the one-year window. |
| 13 | f554427c | NCT07662213 | yes | HbA1c 5.4% is below the 7% lower bound. Lab unit and date are valid. |
| 14 | 942cb10d | NCT07467460 | yes | Alzheimer's diagnosis is required and absent. Alternative biomarker tests do not replace the diagnosis requirement. |
| 15 | b848f61c | NCT07889388 | yes | Hematocrit 29.9% is strictly below 30%, correctly triggering the exclusion. Lab unit and date are valid. |
| 16 | 9d45409f | NCT06180837 | yes | BMI 26.7 kg/m2 is below the 27.5 kg/m2 lower bound. Unit and date are valid. |
| 17 | 221ab1a1 | NCT04101669 | yes | Both rules correctly fail: type 2 diabetes is absent and BMI 27.8 kg/m2 is below the 30 kg/m2 minimum. Unit and date are valid. |
| 18 | 8e24bdd8 | NCT06805786 | yes | HbA1c 5.9% is below the 7.5% minimum. Lab unit and date are valid. |
| 19 | 13680ca8 | NCT07467460 | yes | Alzheimer's diagnosis is required and absent. Alternative biomarker tests do not replace the diagnosis requirement. |
| 20 | 96008de5 | NCT07053293 | yes | HbA1c 5.8% is below the 7% lower bound. Lab unit and date are valid. |

## Provenance

Git HEAD when measured: b069953.

| input | last commit or hash | state |
|---|---|---|
| reports/match_summary.csv | 9b7f814 | clean |
| reports/match_results.csv | 9b7f814 | clean |
| data/patients (DVC, data/patients.dvc) | 86f7b9357c9472f13a07cbdc3508ef84.dir | md5 |
| data/flat (DVC, dvc.lock) | 222b8f8bd4385219cf979c827647a2df.dir | md5 |

kept eval_baseline_check.md: 20 row(s) already judged (who is right / note filled); delete it to regenerate
