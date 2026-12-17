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

HEAD: `579bad4`

| File | Last commit | Working tree |
|---|---|---|
| `reports/golden_sheet.csv` | `b6f5509` | clean |
| `reports/golden_labels_preksha.csv` | `30b0155` | clean |
| `reports/golden_labels_pranav.csv` | `b484857` | clean |
| `reports/golden_precision_sheet.csv` | `b6f5509` | clean |
| `reports/golden_equivalence.csv` | `not committed` | untracked |

`reports/golden_labels.csv` is not committed yet: B2 and B1-P are scored, B1 waits. The AI rules and coverage were not read.

## Validation

3 problem(s). Invalid rows are left out of scoring; nothing was fixed.

| File | sheet_id | Problem |
|---|---|---|
| golden_labels_preksha.csv | G076 | rule 1: medication_within needs a positive number as window, got '0' |
| golden_labels_preksha.csv | G083 | rule 1: medication_within needs a positive number as window, got '0' |
| golden_labels_preksha.csv | G088 | rule 1: procedure_within needs a positive number as window, got '0' |

## B1: golden set

Waiting for the reconciled overlap labels: `reports/golden_labels.csv` is not committed yet. B1 is scored after reconciliation (plan section 2).

## Needs decision (text terms)

The script does not decide synonyms. Decide each pair with the plan's equivalence rules, then copy the row into `golden_equivalence.csv` (same = yes or no, with a reason). The list is also in `reports/golden_equivalence_pending.csv`. For a B2 pair, the ai_term column holds Preksha's term and gold_term Pranav's; a B2 decision is applied in either column order.

None.

## B1-P: precision sample (plan section 4a)

- Rows in the sheet: 78. Judged: 0 (correct 0, wrong 0). Not judged: 78 blank, 0 with an open equivalence question, 0 invalid.
- **Precision:** 0 of 0 (not defined). **not defined (no items) (provisional, 78 of 78 rows not judged; can still change)** against 0.90.
- If every row not judged were correct: 1.000; if every one were wrong: 0.000.

| Field | Precision |
|---|---|

| Section | Precision |
|---|---|

Rows not judged (reported, not dropped):

| sheet_id | Status | correct as written |
|---|---|---|
| P001 | unjudged |  |
| P002 | unjudged |  |
| P003 | unjudged |  |
| P004 | unjudged |  |
| P005 | unjudged |  |
| P006 | unjudged |  |
| P007 | unjudged |  |
| P008 | unjudged |  |
| P009 | unjudged |  |
| P010 | unjudged |  |
| P011 | unjudged |  |
| P012 | unjudged |  |
| P013 | unjudged |  |
| P014 | unjudged |  |
| P015 | unjudged |  |
| P016 | unjudged |  |
| P017 | unjudged |  |
| P018 | unjudged |  |
| P019 | unjudged |  |
| P020 | unjudged |  |
| P021 | unjudged |  |
| P022 | unjudged |  |
| P023 | unjudged |  |
| P024 | unjudged |  |
| P025 | unjudged |  |
| P026 | unjudged |  |
| P027 | unjudged |  |
| P028 | unjudged |  |
| P029 | unjudged |  |
| P030 | unjudged |  |
| P031 | unjudged |  |
| P032 | unjudged |  |
| P033 | unjudged |  |
| P034 | unjudged |  |
| P035 | unjudged |  |
| P036 | unjudged |  |
| P037 | unjudged |  |
| P038 | unjudged |  |
| P039 | unjudged |  |
| P040 | unjudged |  |
| P041 | unjudged |  |
| P042 | unjudged |  |
| P043 | unjudged |  |
| P044 | unjudged |  |
| P045 | unjudged |  |
| P046 | unjudged |  |
| P047 | unjudged |  |
| P048 | unjudged |  |
| P049 | unjudged |  |
| P050 | unjudged |  |
| P051 | unjudged |  |
| P052 | unjudged |  |
| P053 | unjudged |  |
| P054 | unjudged |  |
| P055 | unjudged |  |
| P056 | unjudged |  |
| P057 | unjudged |  |
| P058 | unjudged |  |
| P059 | unjudged |  |
| P060 | unjudged |  |
| P061 | unjudged |  |
| P062 | unjudged |  |
| P063 | unjudged |  |
| P064 | unjudged |  |
| P065 | unjudged |  |
| P066 | unjudged |  |
| P067 | unjudged |  |
| P068 | unjudged |  |
| P069 | unjudged |  |
| P070 | unjudged |  |
| P071 | unjudged |  |
| P072 | unjudged |  |
| P073 | unjudged |  |
| P074 | unjudged |  |
| P075 | unjudged |  |
| P076 | unjudged |  |
| P077 | unjudged |  |
| P078 | unjudged |  |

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
