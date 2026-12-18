# Part 10: B1 golden set, B1-P precision sample and B2 inter-labeller agreement

Scored by `src/eligo/eval_golden.py` on 2026-12-17. Spec: `docs/evaluation_plan.md` sections 4, 4a, 5 and the appendix. Every number is measured from the input files below.

## Targets (fixed in the plan before labelling)

| Benchmark | Metric | Target |
|---|---|---|
| B1 | primary recall (rule-category AI rules) | at least 0.70 (target) |
| B1 | primary precision on the 120 lines (second precision) | none |
| B1-P | precision of the 78 judged AI rules | at least 0.90 (target, README 9.1) |
| B2 | Cohen's kappa on the 40 overlap lines | at least 0.70 (target) |

## Inputs

HEAD: `047f579`

| File | Last commit | Working tree |
|---|---|---|
| `reports/golden_sheet.csv` | `b6f5509` | clean |
| `reports/golden_labels_preksha.csv` | `f7925cd` | clean |
| `reports/golden_labels_pranav.csv` | `b484857` | clean |
| `reports/golden_labels.csv` | `9f17758` | clean |
| `reports/golden_precision_sheet.csv` | `93e82a4` | clean |
| `reports/golden_equivalence.csv` | `25baa26` | uncommitted changes |
| `reports/coverage.csv` | `4587338` | clean |
| `reports/coverage_wide.csv` | `not committed` | clean |
| `data/rules/20261201T0531Z/rules.parquet` | DVC md5 `9b74b7a2a06518cf289bbd346d81a44b.dir` (dvc.lock) | |
| `data/rules_wide/20261201T0531Z/rules.parquet` | DVC md5 `cf3ef1c8aec598a507d5fe12c1a4765a.dir` (dvc.lock) | |

## Validation

No problems found in the label files or the equivalence file.

## B1: golden set

### Gold standard (plan section 4)

- Lines in the sheet: 120.
- Scored: 120 (80 from Preksha outside the overlap, 40 reconciled overlap lines).
- Left out: 0 with no agreement (NO_AGREEMENT), 0 invalid, 0 missing.
- Gold lines with rules: 26; gold declines: 94.

### Primary (rule-category AI rules)

- **Recall:** 17 of 40 = 0.425 (95% Wilson interval 0.285 to 0.578). **target missed** against 0.70.
- **Precision (second precision, no target):** 17 of 24 = 0.708 (95% Wilson interval 0.508 to 0.851).

| Sample | Precision | Recall |
|---|---|---|
| diabetes30 | 4 of 4 = 1.000 (95% Wilson interval 0.510 to 1.000) | 4 of 6 = 0.667 (95% Wilson interval 0.300 to 0.903) |
| wide | 13 of 20 = 0.650 (95% Wilson interval 0.433 to 0.819) | 13 of 34 = 0.382 (95% Wilson interval 0.239 to 0.550) |

| Field | Precision (AI field) | Recall (gold field) |
|---|---|---|
| age | 7 of 8 (count only, fewer than 10) | 7 of 7 (count only, fewer than 10) |
| condition_present | 6 of 7 (count only, fewer than 10) | 6 of 23 = 0.261 (95% Wilson interval 0.125 to 0.465) |
| condition_absent | 0 of 0 (not defined) | 0 of 1 (count only, fewer than 10) |
| pregnancy | 0 of 2 (count only, fewer than 10) | 0 of 0 (not defined) |
| lab_range | 3 of 6 (count only, fewer than 10) | 3 of 7 (count only, fewer than 10) |
| medication_within | 1 of 1 (count only, fewer than 10) | 1 of 1 (count only, fewer than 10) |
| procedure_within | 0 of 0 (not defined) | 0 of 1 (count only, fewer than 10) |

- AI rules on gold-decline lines (they count against precision): 6 on 5 line(s).
- Gold rules on lines where the AI line category is not `rule` (they count against recall): decline:ambiguous 4, decline:out_of_catalog 10, low_confidence 2, schema_refused:both_rule_and_decline 3.

### Secondary (no target)

- Precision with low_confidence rules added: 17 of 38 = 0.447 (95% Wilson interval 0.301 to 0.603).
- Recall with low_confidence rules added: 17 of 40 = 0.425 (95% Wilson interval 0.285 to 0.578).
- Lenient precision (field and op only): 18 of 24 = 0.750 (95% Wilson interval 0.551 to 0.880).
- Line decision, rules or decline: 95 of 120 = 0.792 (95% Wilson interval 0.711 to 0.855).
- Line decision, exact (rules, or the same decline reason): 69 of 120 = 0.575 (95% Wilson interval 0.486 to 0.660).
- Lines whose AI category is neither rules nor a decline (counted as disagreement): schema_refused:both_rule_and_decline 5.
- Note codes on scored gold lines: OR 6, AND 2, COHORT 5, PARTIAL 22; NO_AGREEMENT lines 0.

## Needs decision (text terms)

The script does not decide synonyms. Decide each pair with the plan's equivalence rules, then copy the row into `golden_equivalence.csv` (same = yes or no, with a reason). The list is also in `reports/golden_equivalence_pending.csv`. For a B2 pair, the ai_term column holds Preksha's term and gold_term Pranav's; a B2 decision is applied in either column order.

None.

## B1-P: precision sample (plan section 4a)

- Rows in the sheet: 78. Judged: 78 (correct 48, wrong 30). Not judged: 0 blank, 0 with an open equivalence question, 0 invalid.
- **Precision:** 48 of 78 = 0.615 (95% Wilson interval 0.504 to 0.716). **target missed** against 0.90.

| Field | Precision |
|---|---|
| age | 20 of 24 = 0.833 (95% Wilson interval 0.641 to 0.933) |
| condition_present | 17 of 26 = 0.654 (95% Wilson interval 0.462 to 0.806) |
| lab_range | 6 of 14 = 0.429 (95% Wilson interval 0.214 to 0.674) |
| medication_within | 2 of 5 (count only, fewer than 10) |
| pregnancy | 1 of 5 (count only, fewer than 10) |
| procedure_within | 1 of 2 (count only, fewer than 10) |
| sex | 1 of 2 (count only, fewer than 10) |

| Section | Precision |
|---|---|
| exclusion | 19 of 33 = 0.576 (95% Wilson interval 0.408 to 0.728) |
| inclusion | 29 of 45 = 0.644 (95% Wilson interval 0.498 to 0.768) |

Judge notes:

| sheet_id | Status | Decision | Note |
|---|---|---|---|
| P001 | no |  | Conditional lookup row of age/sex-stratified serum creatinine table; standalone age >= 10 excludes older/younger patients (reading rules 2 & 5). Decline whole line. |
| P002 | no |  | Conditional lookup row of age/sex-stratified serum creatinine table; standalone age < 13 excludes older patients (reading rules 2 & 5). Decline whole line. |
| P003 | no |  | Conditional lower cutoff (>700/mm3 if marrow/spleen lymphoma involvement) means >1,000/mm3 is not true on its own (reading rules 2 & 4); decline out_of_catalog (PARTIAL). |
| P004 | no | no | Drops "active" and omits qualitative lab criteria (HCV antibody+, HCV-RNA > LLOD; cf. G059). Is "HCV infection" equivalent to "active HCV infection"? |
| P006 | no |  | Reading rule 4 / worked example ("Pregnant or breastfeeding women;"): breastfeeding is out_of_catalog, so decline whole line (PARTIAL). |
| P021 | no |  | Reading rule 4: second clause ("or anticipation of need for such a vaccine during study treatment") is out_of_catalog; decline whole line (PARTIAL). |
| P028 | yes |  | Baseline timing note "(within 60 days prior to registration)" treated as screening context (lab_range has no window field). |
| P029 | no |  | Reading rule 4 explicitly lists BMI as out_of_catalog; decline whole line. |
| P030 | no |  | Reading rule 4 explicitly lists BMI as out_of_catalog; decline whole line. |
| P033 | yes | yes | Is "platelet count" equivalent to "mean platelet count" (average of measurements)? |
| P034 | no |  | Reading rule 2 (standalone sex=female wrongly excludes all women) and reading rule 4 ("nursing"/breastfeeding is out_of_catalog); decline whole line (PARTIAL). |
| P035 | no |  | Reading rule 4 ("nursing"/breastfeeding is out_of_catalog; same as worked example "Pregnant or breastfeeding women;"); decline whole line (PARTIAL). |
| P041 | no | no | Bundles two terms with "or" inside one value (reading rule 2) and drops "suspected". Is "active ocular or periocular infection" acceptable for "active or suspected ocular or periocular infection"? |
| P042 | no |  | Reading rule 4: "plan to become pregnant during the next 12 months" is future pregnancy planning (out_of_catalog); decline whole line (PARTIAL). |
| P049 | yes |  | Live vaccine mapped to medication_within (biological immunization product). |
| P050 | no |  | Reading rule 4 explicitly lists BMI as out_of_catalog; decline whole line. |
| P051 | no |  | Line states "Listed below are the exceptions to this criterion"; standalone rule wrongly excludes patients on allowed exceptions (reading rule 2). Decline whole line. |
| P054 | no |  | Reading rule 4 explicitly lists BMI as out_of_catalog; decline whole line. |
| P055 | no |  | Reading rule 4 / worked example ("Pregnant or breastfeeding women;"): breastfeeding and positive pregnancy test are out_of_catalog; decline whole line (PARTIAL). |
| P058 | no |  | Reading rule 2: inclusion disjunction ("or" list of 5 syndromes); separate rules require all 5. Decline ambiguous (OR). |
| P059 | no |  | Reading rule 2: inclusion disjunction ("or" list of 5 syndromes); separate rules require all 5. Decline ambiguous (OR). |
| P060 | no |  | Reading rule 2: inclusion disjunction ("or" list of 5 syndromes); separate rules require all 5. Decline ambiguous (OR). |
| P061 | no |  | Reading rule 2: inclusion disjunction ("or" list of 5 syndromes); separate rules require all 5. Decline ambiguous (OR). |
| P062 | no |  | Reading rule 2: inclusion disjunction ("or" list of 5 syndromes); separate rules require all 5. Decline ambiguous (OR). |
| P063 | yes |  | Line refers to 2013 ACR classification standard; core criterion is diffuse cutaneous systemic sclerosis. |
| P064 | no |  | Drops explicit exception "(excluding fungal infections of nail beds)", so rule wrongly excludes allowed nail-bed fungal infections (reading rule 2). |
| P065 | no |  | Reading rule 1 inversion: on an exclusion line, absent excludes patients who did NOT receive IV antibiotics within 2 weeks (also omits "new" and "IV therapy"). |
| P067 | no |  | Reading rule 2: inclusion disjunction ("serum creatinine <1.5 times ULN or eGFR >=60"); requiring both wrongly excludes patients meeting one. Decline ambiguous (OR). |
| P068 | no |  | Reading rule 2: inclusion disjunction ("serum creatinine <1.5 times ULN or eGFR >=60"); requiring both wrongly excludes patients meeting one. Decline ambiguous (OR). |
| P071 | no |  | Residency ("who reside in Pennsylvania") is administrative/out_of_catalog; per reading rule 4 and golden_labels.csv G043/G047, decline whole line (administrative, PARTIAL). |
| P072 | no |  | Residency ("who reside in Pennsylvania") is administrative/out_of_catalog; per reading rule 4 and golden_labels.csv G043/G047, decline whole line (administrative, PARTIAL). |
| P073 | yes |  | Baseline timing note "determined within 2 months prior to enrollment" treated as screening context (lab_range has no window field). |
| P076 | no |  | Reading rule 2 / worked example ("cataract surgery or vitrectomy"): two distinct therapies bundled with "or" in one value instead of two separate exclusion rules. |
| P077 | no |  | Reading rule 2: exclusion conjunction ("with") requires both cardiomyopathy AND LVEF <35%; standalone rule wrongly excludes cardiomyopathy with LVEF >=35% (decline ambiguous/out_of_catalog, AND). |
| P078 | no |  | Reading rule 2 (exclusion conjunction "with") and reading rule 4 (LVEF is an imaging measurement, not a lab test; cf. golden_labels.csv G008/G034). |

## B2: inter-labeller agreement (plan section 5)

Preksha's and Pranav's committed label files, before reconciliation. Each line gets one category per labeller: rules, or one of the 5 decline reasons.

- Lines used: n = 40 of 40 overlap lines. Left out: 0 invalid (none), 0 with no usable row in one file (see Validation).
- **Cohen's kappa:** 0.726 (observed agreement 0.800, expected agreement 0.270, n = 40). **target met** against 0.70.
- Kappa has no Wilson interval: it is not a proportion.
- Raw agreement (no target): 32 of 40 = 0.800 (95% Wilson interval 0.652 to 0.895).
- Rule-level agreement on the 6 line(s) where both wrote rules (no target): 8 of 8 = 1.000 (95% Wilson interval 0.676 to 1.000). Formula: matched pairs / (matched pairs + unpaired Preksha rules + unpaired Pranav rules), paired one to one with the B1 equivalence rules. Preksha 8 rules, Pranav 8 rules, 8 matched pair(s).

Confusion table (rows Preksha, columns Pranav):

| Preksha \ Pranav | rules | out_of_catalog | subjective | administrative | not_patient_criterion | ambiguous | total |
|---|---|---|---|---|---|---|---|
| rules | 6 | 3 | 0 | 0 | 0 | 2 | 11 |
| out_of_catalog | 1 | 14 | 1 | 0 | 0 | 0 | 16 |
| subjective | 0 | 0 | 2 | 0 | 0 | 0 | 2 |
| administrative | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| not_patient_criterion | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ambiguous | 1 | 0 | 0 | 0 | 0 | 4 | 5 |
| total | 8 | 17 | 3 | 6 | 0 | 6 | 40 |

Lines where the categories differ:

| sheet_id | Preksha | Pranav |
|---|---|---|
| G001 | rules | out_of_catalog |
| G031 | rules | out_of_catalog |
| G035 | out_of_catalog | subjective |
| G036 | ambiguous | rules |
| G051 | rules | ambiguous |
| G052 | rules | out_of_catalog |
| G059 | out_of_catalog | rules |
| G060 | rules | ambiguous |
