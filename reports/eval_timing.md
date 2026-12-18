# B5: screening time with and without Eligo (Part 10, #124)

Written 2026-12-17 by `src/eligo/eval_timing.py` from the filled `reports/eval_timing_sheet.md`, as fixed in `docs/evaluation_plan.md` section 11, with section 14 item 6 (the current match outputs). No LLM calls.

**No target:** indicative only, one reader, 10 pairs, different pairs per arm. The plan adds that the reader knows the system; this is not a study.

## Result

| arm | pairs | median minutes per pair | minutes |
|---|---|---|---|
| text (pairs 1 to 5, criteria text and patient facts) | 5 | 0.8 | 0.75, 0.8, 0.4, 1, 1.03 |
| Eligo (pairs 6 to 10, plus the app's Screen a patient view) | 5 | 0.47 | 0.82, 0.88, 0.47, 0.3, 0.27 |

Measured: minutes and decisions from `reports/eval_timing_sheet.md` (one reader, Pradyumna).

### Pairs where my decision differs from Eligo's rollup (3 of 10)

| # | arm | patient | trial | my decision | Eligo rollup | note |
|---|---|---|---|---|---|---|
| 1 | text | 4c7fd028 | NCT06805786 | needs information | excluded |  |
| 4 | text | d56e0694 | NCT07911007 | needs information | excluded |  |
| 5 | text | 9aaa6406 | NCT07659574 | needs information | excluded |  |

### All pairs (copied from the sheet)

| # | arm | patient | trial | minutes | my decision | note |
|---|---|---|---|---|---|---|
| 1 | text | 4c7fd028 | NCT06805786 | 0.75 | needs information |  |
| 2 | text | 6ea170e1 | NCT06180837 | 0.8 | excluded | trial excludes diabetes, patient has it |
| 3 | text | 6fbddf55 | NCT04101669 | 0.4 | excluded | age outside the range |
| 4 | text | d56e0694 | NCT07911007 | 1 | needs information |  |
| 5 | text | 9aaa6406 | NCT07659574 | 1.03 | needs information |  |
| 6 | Eligo | d8d74606 | NCT07702890 | 0.82 | excluded | local; most of the time went to finding the trial in the list |
| 7 | Eligo | 7512bbb4 | NCT07053293 | 0.88 | excluded | local |
| 8 | Eligo | 8c022e9c | NCT06180837 | 0.47 | excluded | local |
| 9 | Eligo | cee1a231 | NCT06329375 | 0.3 | possible match | local |
| 10 | Eligo | 75d6a35c | NCT06805786 | 0.27 | possible match | local |

## Sample

| step | pairs | source |
|---|---|---|
| rows in match_summary.csv | 5,670 | measured, `reports/match_summary.csv` |
| rollup not excluded, possible_needs_info or possible_match (removed) | 567 | measured, `reports/match_summary.csv` |
| pool (the three rollups) | 5,103 | measured, `reports/match_summary.csv` |
| B3, 3 December: in the pool / removed | 20 of 20 / 20 | measured, the plan's 3 December list |
| B3 extended (the plan's B3 query, 60 pairs drawn): in the pool / removed | 60 / 60 | measured, `reports/match_summary.csv` |
| B4: in the pool / removed | 20 / 20 | measured, `reports/eval_baseline_check.md` |
| eligible after the three filters | 5,003 | measured |

"In the pool" counts the pairs a filter covers on its own; "removed" counts what it removes after the filters above it.

Draw query (DuckDB, repo root). The plan gives no B5 query; this one applies section 11's three conditions, with the plan's B3 query (section 8, verbatim) as the `b3_extended` CTE and the B4 pairs read from `reports/eval_baseline_check.md`:

```sql
WITH pool AS (
  SELECT patient_id, nct_id, rollup FROM read_csv('/home/prcherla/projects/eligo/reports/match_summary.csv', all_varchar = true)
  WHERE rollup IN ('excluded', 'possible_needs_info', 'possible_match')
),
b3_first AS (SELECT unnest(['922fb35e:NCT07467460', 'dd9da64b:NCT04101669', '144c2edf:NCT07827625', 'd57841fa:NCT07602036', '7512bbb4:NCT07881458', '982750f4:NCT07659574', '46976cf7:NCT07827625', 'dde1d9b3:NCT06180837', '24660ff1:NCT05000996', '5e7ebf2c:NCT07420023', 'e08cd545:NCT06694155', 'a2fb233f:NCT07083336', '24660ff1:NCT07083336', 'd15b23ed:NCT07602036', '9661a432:NCT06694155', 'd3cb6736:NCT04101669', '76b20010:NCT07467460', '2c167999:NCT06180837', '144c2edf:NCT02861781', '6f45f2e9:NCT07420023']) AS pair_key),
b3_extended AS (
  SELECT rollup, k, patient_id, nct_id FROM (
    SELECT rollup, patient_id, nct_id,
           row_number() OVER (PARTITION BY rollup
                              ORDER BY md5(patient_id || nct_id), patient_id, nct_id) AS k
    FROM read_csv('/home/prcherla/projects/eligo/reports/match_summary.csv', all_varchar = true)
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
),
b4 AS (SELECT unnest(['62f60bdb:NCT07881458', '62beb9a9:NCT07549373', 'e08cd545:NCT07467460', 'aee51cc7:NCT07083336', '6f45f2e9:NCT07549373', '4aaa0001:NCT07549373', '86694380:NCT07911007', 'ae9588e2:NCT07467460', '623d58fd:NCT07662213', '99177594:NCT07881458', 'c3197b59:NCT07662213', 'c0a47dee:NCT04101669', 'f554427c:NCT07662213', '942cb10d:NCT07467460', 'b848f61c:NCT07889388', '9d45409f:NCT06180837', '221ab1a1:NCT04101669', '8e24bdd8:NCT06805786', '13680ca8:NCT07467460', '96008de5:NCT07053293']) AS pair_key),
flagged AS (
  SELECT patient_id, nct_id, rollup,
         left(patient_id, 8) || ':' || nct_id IN (SELECT pair_key FROM b3_first) AS in_b3_first,
         patient_id || ':' || nct_id IN (SELECT patient_id || ':' || nct_id FROM b3_extended) AS in_b3_extended,
         left(patient_id, 8) || ':' || nct_id IN (SELECT pair_key FROM b4) AS in_b4
  FROM pool
)
SELECT patient_id, nct_id FROM flagged
WHERE NOT in_b3_first AND NOT in_b3_extended AND NOT in_b4
ORDER BY md5('b5:' || patient_id || nct_id), patient_id, nct_id
LIMIT 10
```

## Provenance

Git HEAD when written: 5e83caf.

| input | last commit or hash | state |
|---|---|---|
| reports/match_summary.csv | 9b7f814 | clean |
| reports/eval_baseline_check.md | 17de9df | clean |
| reports/eval_timing_sheet.md | 6eb66bb | uncommitted changes |
| data/patients (DVC, data/patients.dvc) | 86f7b9357c9472f13a07cbdc3508ef84.dir | md5 |
| data/flat (DVC, dvc.lock) | 222b8f8bd4385219cf979c827647a2df.dir | md5 |
