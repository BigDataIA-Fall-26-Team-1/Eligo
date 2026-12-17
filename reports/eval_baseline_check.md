# B4 hand check: Eligo-only exclusions (Part 10, #123)

Drawn 2026-12-17 by `src/eligo/eval_baseline.py` with the query in `docs/evaluation_plan.md` section 9 (copied in `reports/eval_baseline.md`).
20 of 1,228 Eligo-only exclusions after the inline-cohort filter (measured, `reports/match_summary.csv`).

- Pairs: rollup `excluded` in `reports/match_summary.csv` that the registry fields do not exclude.
- Failing rules: outcome `fail` in `reports/match_results.csv`; section and `clean_text` from `data/flat/20261201T0531Z/criteria_lines.parquet`.
- Age: completed years at 2026-12-01; sex: Synthea `GENDER`.
- "Not in record" counts as absent (Synthea records are complete for the conditions it models).

**Correct** (plan section 9, "as for B3 excluded"): the failing rule states what its line says, and the patient's record really fails that line.

**A pair with several failing rules is correct only if every failing rule is right.**

Fill `correct? (yes/no)` with yes or no for every row; `note` is optional. Once any cell is filled, a rerun keeps this file unchanged and scores it when every row is judged.

| # | patient | age | sex | trial | failing rule(s): section, line, field, reason, source_span | clean_text of the line(s) | correct? (yes/no) | note |
|---|---|---|---|---|---|---|---|---|
| 1 | 62f60bdb | 46 | F | NCT07881458 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Have type 2 diabetes" | line 3: Have type 2 diabetes |  |  |
| 2 | 62beb9a9 | 47 | F | NCT07549373 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Type 2 diabetics" | line 5: Type 2 diabetics between the ages of 25 years and 60 years will be chosen; both male and female patients |  |  |
| 3 | e08cd545 | 78 | M | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). |  |  |
| 4 | aee51cc7 | 28 | M | NCT07083336 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Patients diagnosed with type 2 diabetes" | line 3: Patients diagnosed with type 2 diabetes and NAFLD. |  |  |
| 5 | 6f45f2e9 | 57 | M | NCT07549373 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Type 2 diabetics"<br>inclusion, line 7, lab_range: 4548-4 6.2 % on 2026-07-27, rule >= 6.5 %; span "HbA1c (glycated haemoglobin) ≥ 6.5%" | line 5: Type 2 diabetics between the ages of 25 years and 60 years will be chosen; both male and female patients<br>line 7: HbA1c (glycated haemoglobin) ≥ 6.5% |  |  |
| 6 | 4aaa0001 | 35 | M | NCT07549373 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Type 2 diabetics" | line 5: Type 2 diabetics between the ages of 25 years and 60 years will be chosen; both male and female patients |  |  |
| 7 | 86694380 | 47 | F | NCT07911007 | inclusion, line 17, condition_absent: found 44054006 (active), a kind of 73211009 (44054006 > 73211009); span "no previous diagnosis of any form of diabetes" | line 17: no previous diagnosis of any form of diabetes |  |  |
| 8 | ae9588e2 | 85 | F | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). |  |  |
| 9 | 623d58fd | 60 | M | NCT07662213 | inclusion, line 5, lab_range: 4548-4 6 % on 2026-04-22, rule >= 7 %; span "HbA1c value of ≥ 7%" | line 5: HbA1c value of ≥ 7% to ≤ 10.5% (53 to 91.3 mmol/mol) |  |  |
| 10 | 99177594 | 64 | M | NCT07881458 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Have type 2 diabetes" | line 3: Have type 2 diabetes |  |  |
| 11 | c3197b59 | 72 | F | NCT07662213 | inclusion, line 5, lab_range: 4548-4 6.4 % on 2026-07-01, rule >= 7 %; span "HbA1c value of ≥ 7%" | line 5: HbA1c value of ≥ 7% to ≤ 10.5% (53 to 91.3 mmol/mol) |  |  |
| 12 | c0a47dee | 39 | M | NCT04101669 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Diagnosis of type 2 diabetes"<br>inclusion, line 6, lab_range: 4548-4 6.3 % on 2025-12-27, rule >= 7.5 %; span "HbA1c ≥ 7.5%" | line 5: Diagnosis of type 2 diabetes<br>line 6: HbA1c ≥ 7.5% and ≤10% |  |  |
| 13 | f554427c | 74 | M | NCT07662213 | inclusion, line 5, lab_range: 4548-4 5.4 % on 2026-04-11, rule >= 7 %; span "HbA1c value of ≥ 7%" | line 5: HbA1c value of ≥ 7% to ≤ 10.5% (53 to 91.3 mmol/mol) |  |  |
| 14 | 942cb10d | 56 | F | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). |  |  |
| 15 | b848f61c | 63 | F | NCT07889388 | exclusion, line 16, lab_range: 4544-3 29.9 % on 2026-05-06, rule < 30 %; span "Hematocrit below 30%" | line 16: Hematocrit below 30%. |  |  |
| 16 | 9d45409f | 27 | M | NCT06180837 | inclusion, line 4, lab_range: 39156-5 26.7 kg/m2 on 2026-07-21, rule >= 27.5 kg/m2; span "Body mass index (BMI): 27.5-34.9 kg/m2" | line 4: Body mass index (BMI): 27.5-34.9 kg/m2 |  |  |
| 17 | 221ab1a1 | 61 | F | NCT04101669 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Diagnosis of type 2 diabetes"<br>inclusion, line 7, lab_range: 39156-5 27.8 kg/m2 on 2026-11-22, rule >= 30 kg/m2; span "BMI ≥30kg/m2" | line 5: Diagnosis of type 2 diabetes<br>line 7: BMI ≥30kg/m2 and ≤ 50kg/m2 |  |  |
| 18 | 8e24bdd8 | 80 | F | NCT06805786 | inclusion, line 8, lab_range: 4548-4 5.9 % on 2026-11-14, rule >= 7.5 %; span "Baseline HbA1c ≥ 7.5%" | line 8: Baseline HbA1c ≥ 7.5% |  |  |
| 19 | 13680ca8 | 31 | F | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). |  |  |
| 20 | 96008de5 | 46 | M | NCT07053293 | inclusion, line 7, lab_range: 4548-4 5.8 % on 2026-03-24, rule >= 7 %; span "HbA1c = 7.0-11%" | line 7: HbA1c = 7.0-11% |  |  |
