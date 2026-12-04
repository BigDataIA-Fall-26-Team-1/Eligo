# Spot check: excluded patient-trial pairs

A hand check of the matcher (Part 5 prototype). Each pair was judged by reading the full criteria line (`clean_text`) against the patient's age, sex and the failing rule.

**Result: 19 of 20 exclusions correct.** Checked by hand by Pradyumna on 3 December 2026.

**The one error (row 4):** NCT07602036 line 3 says "Women with diagnosed pregestational type 2 diabetes **or** HbA1c >6.5% in the 1st trimester". The LLM encoded only the first half of the OR as a required condition, so a woman without a diabetes diagnosis was excluded even though she could still qualify through the HbA1c route. This is a new error class: an OR inside a single line. Disjunction triage in `extract.py` only catches ORs across nested lines. Logged as a known limit and a prompt v2 candidate.

- Snapshot 20261201T0531Z; patients from `data/patients/csv` (Synthea seed 42); mapping `mappings/conditions_v1.csv`.
- Pairs from `reports/match_summary.csv` (rollup `excluded`); failing rules (outcome `fail`) from `reports/match_results.csv`; criteria text is `clean_text` from `data/flat/20261201T0531Z/criteria_lines.parquet`.
- Age is completed years at `patients.reference_date` 2026-12-01; sex is Synthea `GENDER`. Patient ids are the first 8 characters (unique among the 50 living patients).
- "Not in record" counts as absent because Synthea records are complete for the conditions it models; with real records it would be unknown (see `docs/status.md`).
- NCT05651919 and NCT07702890 are left out (inline-cohort known limit, see `docs/status.md`).
- Measured: 578 excluded pairs remain after that filter; the first 20 in md5 order are shown.

Selection query (DuckDB, run from the repo root):

```sql
SELECT patient_id, nct_id
FROM read_csv('reports/match_summary.csv', all_varchar = true)
WHERE rollup = 'excluded' AND nct_id NOT IN ('NCT05651919', 'NCT07702890')
ORDER BY md5(patient_id || nct_id), patient_id, nct_id
LIMIT 20
```

| # | patient | age | sex | trial | failing rule(s): section, line, field, reason, source_span | clean_text of the line(s) | correct? (yes/no) | note |
|---|---|---|---|---|---|---|---|---|
| 1 | 922fb35e | 39 | F | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). | yes | No Alzheimer's diagnosis, so she cannot qualify; the biomarker part does not change that |
| 2 | dd9da64b | 40 | F | NCT04101669 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Diagnosis of type 2 diabetes" | line 5: Diagnosis of type 2 diabetes | yes | Required diagnosis absent |
| 3 | 144c2edf | 81 | M | NCT07827625 | inclusion, line 3, age: age 81 years, allowed <= 70 years; span "aged 50-70 years" | line 3: Patients aged 50-70 years | yes | 81 is above 70 |
| 4 | d57841fa | 28 | F | NCT07602036 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "diagnosed pregestational type 2 diabetes" | line 3: Women with diagnosed pregestational type 2 diabetes or HbA1c >6.5% in the 1st trimester (ADA, PTD) | no | OR inside one line: only the diagnosis half was encoded; she could still qualify through the HbA1c route |
| 5 | 7512bbb4 | 54 | F | NCT07881458 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Have type 2 diabetes" | line 3: Have type 2 diabetes | yes | Required diagnosis absent |
| 6 | 982750f4 | 37 | F | NCT07659574 | inclusion, line 4, condition_present: not in record (active, 1 mapped code); span "Diagnosed with type 2 diabetes mellitus (T2DM)" | line 4: Diagnosed with type 2 diabetes mellitus (T2DM) for at least 3 months in accordance with the 2019 World Health Organization (WHO) criteria; | yes | Required diagnosis absent; the duration part does not matter without it |
| 7 | 46976cf7 | 49 | F | NCT07827625 | inclusion, line 3, age: age 49 years, allowed >= 50 years; span "aged 50-70 years" | line 3: Patients aged 50-70 years | yes | 49 is below 50 |
| 8 | dde1d9b3 | 58 | F | NCT06180837 | inclusion, line 3, age: age 58 years, allowed <= 45 years; span "Age: 18-45 years old" | line 3: Age: 18-45 years old; equal numbers of men and women | yes | 58 is above 45 |
| 9 | 24660ff1 | 66 | M | NCT05000996 | exclusion, line 10, condition_present: found 414545008 (on record); span "A history of coronary artery disease" | line 10: A history of coronary artery disease, stroke, heart failure, HIV infection, or untreated viral hepatitis | yes | Relies on the coronary artery disease to ischemic heart disease mapping |
| 10 | 5e7ebf2c | 51 | F | NCT07420023 | inclusion, line 4, age: age 51 years, allowed <= 45 years; span "Be between 18 and 45 years of age" | line 4: Be between 18 and 45 years of age. | yes | 51 is above 45 |
| 11 | e08cd545 | 78 | M | NCT06694155 | inclusion, line 3, age: age 78 years, allowed <= 70 years; span "ages 50-70 years" | line 3: Males and females ages 50-70 years. | yes | 78 is above 70 |
| 12 | a2fb233f | 26 | M | NCT07083336 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Patients diagnosed with type 2 diabetes" | line 3: Patients diagnosed with type 2 diabetes and NAFLD. | yes | The line needs diabetes and NAFLD; diabetes alone is absent |
| 13 | 24660ff1 | 66 | M | NCT07083336 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "Patients diagnosed with type 2 diabetes" | line 3: Patients diagnosed with type 2 diabetes and NAFLD. | yes | Same as row 12 |
| 14 | d15b23ed | 51 | M | NCT07602036 | inclusion, line 3, sex: GENDER M, rule requires F; span "Women"<br>inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "diagnosed pregestational type 2 diabetes"<br>inclusion, line 4, age: age 51 years, allowed <= 45 years; span "Age 18-45 years" | line 3: Women with diagnosed pregestational type 2 diabetes or HbA1c >6.5% in the 1st trimester (ADA, PTD)<br>line 4: Age 18-45 years | yes | Male and 51, so excluded either way; the diagnosis rule has the same OR problem as row 4 |
| 15 | 9661a432 | 75 | M | NCT06694155 | inclusion, line 3, age: age 75 years, allowed <= 70 years; span "ages 50-70 years" | line 3: Males and females ages 50-70 years. | yes | 75 is above 70 |
| 16 | d3cb6736 | 31 | M | NCT04101669 | inclusion, line 5, condition_present: not in record (active, 1 mapped code); span "Diagnosis of type 2 diabetes" | line 5: Diagnosis of type 2 diabetes | yes | Required diagnosis absent |
| 17 | 76b20010 | 81 | M | NCT07467460 | inclusion, line 12, condition_present: not in record (active, 1 mapped code); span "diagnosis of probable Alzheimer's disease" | line 12: Patients with AD will be included following a diagnosis of probable Alzheimer's disease according to the McKhann criteria (2011), supported by positive biomarkers for amyloidopathy (amyloid PET or cerebrospinal fluid amyloid assay). | yes | Same as row 1 |
| 18 | 2c167999 | 46 | M | NCT06180837 | inclusion, line 3, age: age 46 years, allowed <= 45 years; span "Age: 18-45 years old" | line 3: Age: 18-45 years old; equal numbers of men and women | yes | 46 completed years is above 45 |
| 19 | 144c2edf | 81 | M | NCT02861781 | inclusion, line 4, age: age 81 years, allowed <= 65 years; span "Age 18 - 65 years" | line 4: Age 18 - 65 years inclusive at surgery | yes | Age at surgery would be later still, so excluded either way |
| 20 | 6f45f2e9 | 57 | M | NCT07420023 | inclusion, line 4, age: age 57 years, allowed <= 45 years; span "Be between 18 and 45 years of age" | line 4: Be between 18 and 45 years of age. | yes | 57 is above 45 |