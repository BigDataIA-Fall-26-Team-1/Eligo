# Part 5: Matching patients to trials

Labels used: **measured** (with its file), **estimate**, **publisher-reported**, **target**. Status labels:
**built**, **planned**, **stretch**.

## In one sentence

For each patient and trial, Eligo checks every extracted rule against the patient's record and gives pass, fail
or unknown with a reason and the exact criteria words, so a coordinator sees why a trial is a possible match, an
exclusion or a question. The coordinator still makes every decision.

## Status

| Component | Status | Where |
|---|---|---|
| Tri-state matching and rollup (`match` DVC stage) | built | `src/eligo/match.py` |
| Condition mapping, v1 (14 rows) and v2 with ontology expansion (112 rows, 293 patient codes) | built | `mappings/conditions_v1.csv`, `conditions_v2.csv`, `conditions_v2_expanded.csv` |
| Lab matching (#116), stretch in the plan, landed 17 December | built | `match.py`, `mappings/labs_v1.csv` |
| Sex and pregnancy fixes (#145, the matching freeze) | built | `match.py` |
| 189 living Synthea patients | built | `data/patients` (DVC), `reports/patient_expansion.json` |
| Live screening through the API, MCP server and app (same code as the stage) | built | `src/eligo/mcp_data.py`, `api.py`, `app/` |
| Medication and procedure matching | not built: always unknown | `match.py` |
| OR-groups in matching | planned | `docs/status.md` |
| TREC Clinical Trials comparison | stretch, not run | `docs/evaluation_plan.md` section 12 |

## How matching works

- Only rules from lines with category `rule` are used. Rules from `low_confidence` lines are kept out.
- Each rule gives **pass**, **fail** or **unknown**, always with a reason (`evaluate` in `src/eligo/match.py`).
- Missing data is `unknown`, never a guess:
  - a condition term with no mapping;
  - a lab item with no mapping, no result, a result older than 365 days, or a different unit;
  - medication and procedure rules (not built);
  - a pregnancy rule for a female patient, or a pregnancy rule that would fail a man (#145).
- Age is in completed units at the reference date 2026-12-01 (`params.yaml`, `patients.reference_date`).
  Exclusion flips the bound exactly as in the crosscheck.
- A reason names only the code the rule asks about, never the patient's other conditions.

**The rollup per patient and trial** (`rollup` in `src/eligo/match.py`):

| Rule outcomes | Rollup |
|---|---|
| any fail | excluded |
| no fail, at least one unknown | possible_needs_info |
| all pass | possible_match |
| the trial has no matchable rules | no_rules |

`possible_match` is not "eligible". Declined, refused and low-confidence lines are never judged by code: they are
counted as "lines that need manual review" and shown to the coordinator.

**"Not in record" counts as absent.** Synthea writes the complete record for the conditions it models, so a
mapped code missing from a synthetic record really is absent. Real health records are incomplete. There a
missing code would have to be unknown. This rule is for synthetic data only (`docs/status.md`, matching
decisions).

## Worked example: patient 08917fa9 and trial NCT07083336

The patient is 29 years old and female (Synthea record, `data/patients/csv/patients.csv`). The trial's registry
fields say minimum age 18, no maximum, sex ALL (`data/flat/20261201T0531Z/trials.parquet`). The trial has 46
criteria lines. 5 are rule lines; the rest are headings or lines for manual review.

Every row below is from `reports/match_results.csv` (measured). The line text is `clean_text` from
`data/flat/20261201T0531Z/criteria_lines.parquet`.

| Line | Section | Line text | Rule | Outcome | Reason |
|---|---|---|---|---|---|
| 3 | inclusion | "Patients diagnosed with type 2 diabetes and NAFLD." | condition_present, "Patients diagnosed with type 2 diabetes" | **fail** | not in record (active, 1 mapped code) |
| 3 | inclusion | same line | condition_present, "NAFLD" | **unknown** | term 'nafld' not mapped |
| 4 | inclusion | "Age between 18 and 75 years." | age >= 18 years | **pass** | age 29 years, allowed >= 18 years |
| 4 | inclusion | same line | age <= 75 years | **pass** | age 29 years, allowed <= 75 years |
| 5 | inclusion | "Body mass index (BMI) > 18.0 kg/m2" | lab_range, BMI > 18 kg/m2 | **pass** | 39156-5 26.1 kg/m2 on 2026-04-14, rule > 18 kg/m2 |
| 39 | exclusion | "Currently suffering from uncontrolled thyroid dysfunction;" | condition_present | **unknown** | term 'uncontrolled thyroid dysfunction' not mapped |
| 45 | exclusion | "Pregnant or breastfeeding women;" | pregnancy present | **unknown** | pregnancy not matched in prototype |

How to read it:
- Line 3 has two rules from one line ("type 2 diabetes **and** NAFLD"). The patient has no active type 2 diabetes
  code, so the first rule fails. That one fail is enough for the rollup.
- Line 4 is a range, so it became two rules. Both pass. The text says 75 is the upper limit, while the registry
  has none. The crosscheck flags exactly this case (Part 4).
- Line 5 is decided by lab matching (#116): the latest BMI result, within 365 days, in the same unit.
- Lines 39 and 45 stay unknown: no mapping for the thyroid term, and pregnancy is not decided for a female
  patient.

**Rollup** (measured, `reports/match_summary.csv`): excluded, with 3 pass, 1 fail and 3 unknown over 7 rules.
Of the 46 lines, 5 are rule lines, 6 low_confidence, 25 declined, 0 triaged and 5 refused, so 36 lines need
manual review (6 + 25 + 5). The agent's answer for this pair (question R03 in `reports/agent_eval.md`) cites the
same line 3 fail and the same three unknowns.

One caution on line 5: in the B1 labelling guide, BMI is out of catalog. The model encoded it as `lab_range`
anyway, and `mappings/labs_v1.csv` maps it to LOINC 39156-5. B1-P counted 4 BMI rules as wrong for this reason
(`docs/status.md`, from `reports/golden_precision_sheet.csv`; see Part 10).

### The output files: header and two real rows

`reports/match_results.csv` (one row per patient, trial and rule):

```
patient_id,nct_id,line_no,rule_index,field,outcome,reason,source_span
08917fa9-c6ca-7569-27d5-b655cb688998,NCT07083336,3,0,condition_present,fail,"not in record (active, 1 mapped code)",Patients diagnosed with type 2 diabetes
08917fa9-c6ca-7569-27d5-b655cb688998,NCT07083336,5,0,lab_range,pass,"39156-5 26.1 kg/m2 on 2026-04-14, rule > 18 kg/m2",Body mass index (BMI) > 18.0 kg/m2
```

`reports/match_summary.csv` (one row per patient and trial):

```
patient_id,nct_id,rollup,n_pass,n_fail,n_unknown,rules_evaluated,lines_in,rule_lines,low_confidence_lines,declined_lines,triaged_lines,refused_lines
08917fa9-c6ca-7569-27d5-b655cb688998,NCT07083336,excluded,3,1,3,7,46,5,6,25,0,5
```

## Condition mapping and the ontology expansion

- **Mapping v1** (`mappings/conditions_v1.csv`, 14 rows): each rule term maps to Synthea condition codes.
  - Every code was checked against our records or a named Synthea module file. No code was taken from memory.
  - `match_on` is `active` (no stop date) or `ever` (any record); `ever` is used where every rule for the term
    says "history of".
  - Prediabetes (714628002) is never mapped to diabetes.
- **Mapping v2 with expansion** (Part 3, built; `mappings/conditions_v2.csv`, 112 rows):
  - the 14 v1 rows, 5 rows that expand to child codes, and 93 rows for wide-sample terms (#142);
  - expanded through a SNOMED CT "is a" slice to 293 patient-code rows (`mappings/conditions_v2_expanded.csv`);
  - a person approves every row. The Chroma index only suggests candidates.
- Effect on the 30-trial sample with 189 patients (measured, `reports/ontology_match_diff.json`):
  - 945 of 32,508 rule outcomes changed, all from unknown;
  - 41 pairs moved from possible_needs_info to excluded;
  - unknowns from unmapped condition terms fell from 6,615 to 5,670.

## Lab matching (#116)

- `mappings/labs_v1.csv`: 23 hand-made rows (measured, row count of the file). Each maps a rule's lab item to a
  LOINC code and the unit Synthea records, plus listed spellings of the same unit.
- No unit conversion ever. A different unit gives unknown.
- The latest result on or before the reference date is used, if it is no older than `patients.lab_max_age_days`
  365 (a choice, not tuned, `params.yaml`). Polarity stays literal.
- Before and after on the 30-trial sample, measured with the 50 patients of that time (`docs/status.md`, from
  `reports/match_results.csv` and `match_summary.csv` before and after):

| | Before #116 | After #116 |
|---|---|---|
| lab rule outcomes | 2,650 unknown | pass 984, fail 271, unknown 1,395 |
| excluded | 682 | 750 |
| possible_match | 107 | 126 |
| possible_needs_info | 561 | 474 |
| no_rules | 150 | 150 |

- The 1,395 lab unknowns after #116: item not mapped 600, no result 384, older than 365 days 261, rule unit
  differs 150 (measured, `docs/status.md`).
- Pairs only moved from possible_needs_info: 68 to excluded and 19 to possible_match. Every non-lab result row
  was unchanged.

## Patients: 189 living Synthea patients

- 203 records, 189 living. Deceased patients are left out (measured, `reports/patient_expansion.json`,
  `docs/status.md`).
- 50 come from the first population (seed 42, Massachusetts, ages 18 to 90). 139 were added in condition-targeted
  batches (HIV, type 2 diabetes, cancers, heart failure, dementia and others) so more trials have a relevant
  patient. Several batches got fewer patients than requested, because Synthea ran out of attempts (listed in
  `reports/patient_expansion.json`).
- 189 patients x 30 trials = 5,670 pairs (measured, `reports/match_summary.csv`):

| Rollup | Pairs |
|---|---|
| excluded | 2,959 |
| possible_needs_info | 1,716 |
| no_rules | 567 |
| possible_match | 428 |

- Rule outcomes: 32,508. Pass 14,326, fail 5,195, unknown 12,987 (measured, `reports/match_results.csv`).
- Where the 12,987 unknowns come from (measured, `docs/status.md`): condition terms with no mapping 5,670, lab
  rules 4,650, pregnancy 1,344, medications 1,134, procedures 189.

## Accuracy (details in Part 10)

- B3, first measurement: 19 of 20 exclusions correct (measured, `reports/spot_check_matching.md`, 3 December
  2026). The one error was an OR inside one line.
- B3 extended: excluded 19 of 20, possible_needs_info 20 of 20, possible_match 19 of 20; target at least 18 of 20
  each; all met (measured, `reports/eval_matching.md`).
- B4: 20 of 20 Eligo-only exclusions correct; target at least 18 of 20; met (measured,
  `reports/eval_baseline_check.md`).

## Limits

- **Synthetic patients only.** "Not in record" counts as absent only because Synthea records are complete for
  what they model. With real records that becomes unknown. The app says "Synthetic patients only, not for
  clinical use" on every page.
- **Inline cohorts.** NCT05651919 has "without T2D" and "diagnosed with T2D" for two cohorts, so every patient
  fails one of them. Such trials are left out of the hand checks and named in the results.
- **OR inside one line** is treated as AND (the 3 December error, NCT07602036 line 3).
- **Medications and procedures** are always unknown.
- **Labs:** no conversion, and no subgroup check, so a sex-split threshold ("50 kg for male and 45 kg for female")
  applies to everyone.
- **Mapping coverage:** on the 30-trial sample, 15 of 42 condition terms are mapped (measured,
  `reports/ontology_match_diff.json`). Unmapped terms stay unknown.
- `match_on` is per term, not per rule. "Probable" Alzheimer's disease maps to the coded diagnosis, and Synthea
  does not record diagnostic certainty.
- **Wide sample:** the patients were generated for the diabetes sample, so rollups in other disease areas say
  little (`docs/status.md`).
