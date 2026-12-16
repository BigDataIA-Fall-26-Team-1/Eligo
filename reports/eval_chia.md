# Part 10: Chia external comparison

Scored by `src/eligo/eval_chia.py` on 2026-12-16. Spec: `docs/evaluation_plan.md` section 6. Every count is measured from the files named here unless labelled otherwise. No LLM call, no recording.

## Source

- Citation: Kury F. et al. 2020, Chia, an annotated corpus of clinical trial eligibility criteria (Scientific Data), as cited in docs/evaluation_plan.md section 6.
- Licence: CC BY 4.0 (publisher-reported). The download has no licence file of its own.
- Read from `data/external/chia/without_scope` (git-ignored, never committed): 1,000 trials, 2,000 criteria files (inc and exc), 12,409 non-blank lines (measured).

## Sample used

- **chia**: the recorded section 6 fallback: every Chia trial in the snapshot.
- Trials: `reports/sample_chia.json`; Eligo rules: `data/rules_chia/20261201T0531Z/rules.parquet`; line categories: `reports/coverage_chia.csv`.

## Variant used: without_scope

In with_scope, a temporal or negation is often attached to a Scope that contains the concept, and some temporals are typed Observation, so "Drug with a Temporal" would need Scope traversal. without_scope links the relations to the concept directly.

| Count | with_scope | without_scope |
|---|---|---|
| Scope entities | 4,254 | 0 |
| Has_scope relations | 1,513 | 0 |
| Drug Has_temporal Temporal | 351 | 532 |
| Procedure Has_temporal Temporal | 656 | 857 |
| Condition Has_negation Negation | 296 | 380 |
| Has_temporal pointing at an Observation | 425 | 0 |
| lines other than T, R, * or blank | 335 | 0 |

## Inventory (without_scope)

- Line types: T 44,616; R 20,153; * 5,015. Empty `.ann` files (no annotation): 19.
- Entity types (44,616): Condition 12,039; Qualifier 4,157; Value 4,002; Drug 3,801; Procedure 3,595; Temporal 3,580; Measurement 3,305; Person 1,666; Observation 1,216; Reference_point 934; Negation 843; Non-query-able 786; Multiplier 671; Mood 616; Parsing_Error 608; Post-eligibility 485; Device 386; Non-representable 304; Undefined_semantics 265; Informed_consent 258; Subjective_judgement 241; Pregnancy_considerations 190; Visit 165; Context_Error 143; Line 100; Competing_trial 96; Grammar_Error 82; Not_a_criteria 76; Intoxication_considerations 5; c-Requires_causality 1.
- Relation types (20,153): Has_value 3,806; AND 3,715; Has_qualifier 3,535; Has_temporal 3,344; Subsumes 2,061; Has_index 905; Has_negation 849; Has_multiplier 632; Has_mood 527; multi 508; Has_context 223; causal 37; OR 7; v-AND 4.
- `*` lines: OR 5,011; NOT 4.
- Spans: 1,796 discontinuous; 2 cross a line break (assigned to the line where they start); 14 whose offsets do not give exactly the annotated text.

## Field map as implemented

Each concept belongs to the line where its first span starts. A concept is Arg1 of the relation.

| Eligo field | Chia detection | Chia concepts mapped |
|---|---|---|
| age | Person that is Arg1 of Has_value to a Value | 746 |
| sex | Person whose text has a whole word male(s), female(s), man, men, woman, women, boy(s), girl(s), sex(es) or gender | 683 |
| condition_present | Condition with no Has_negation, whose text does not contain "pregnan" | 11,216 |
| condition_absent | Condition that is Arg1 of Has_negation to a Negation, text not containing "pregnan" | 369 |
| pregnancy | Condition or Observation whose text contains "pregnan" (pregnancy only, no condition field) | 468 |
| lab_range | Measurement that is Arg1 of Has_value to a Value | 2,770 |
| medication_within | Drug that is Arg1 of Has_temporal to a Temporal | 508 |
| procedure_within | Procedure that is Arg1 of Has_temporal to a Temporal | 804 |

Has_value, Has_temporal and Has_negation by argument types (the map uses five of these pairs):

| Arg1 | Relation | Arg2 | Count | Used by the map |
|---|---|---|---|---|
| Measurement | Has_value | Value | 2,799 | yes |
| Condition | Has_temporal | Temporal | 1,323 | no |
| Procedure | Has_temporal | Temporal | 857 | yes |
| Person | Has_value | Value | 752 | yes |
| Drug | Has_temporal | Temporal | 532 | yes |
| Condition | Has_negation | Negation | 380 | yes |
| Measurement | Has_temporal | Temporal | 286 | no |
| Observation | Has_temporal | Temporal | 166 | no |
| Procedure | Has_negation | Negation | 148 | no |
| Drug | Has_negation | Negation | 125 | no |
| Observation | Has_value | Value | 108 | no |
| Procedure | Has_value | Value | 71 | no |
| Observation | Has_negation | Negation | 70 | no |
| Qualifier | Has_temporal | Temporal | 55 | no |
| Qualifier | Has_negation | Negation | 53 | no |
| Condition | Has_value | Value | 46 | no |
| Person | Has_temporal | Temporal | 31 | no |
| Value | Has_temporal | Temporal | 24 | no |
| Device | Has_temporal | Temporal | 19 | no |
| Device | Has_negation | Negation | 18 | no |
| Mood | Has_negation | Negation | 16 | no |
| Mood | Has_temporal | Temporal | 15 | no |
| Measurement | Has_negation | Negation | 13 | no |
| Drug | Has_value | Value | 12 | no |
| Temporal | Has_temporal | Temporal | 11 | no |
| Qualifier | Has_value | Value | 9 | no |
| Value | Has_negation | Negation | 6 | no |
| Visit | Has_temporal | Temporal | 6 | no |
| Multiplier | Has_temporal | Temporal | 6 | no |
| Competing_trial | Has_temporal | Temporal | 5 | no |
| Temporal | Has_negation | Negation | 5 | no |
| Multiplier | Has_negation | Negation | 5 | no |
| Informed_consent | Has_negation | Negation | 4 | no |
| Person | Has_negation | Negation | 4 | no |
| Temporal | Has_value | Value | 3 | no |
| Grammar_Error | Has_temporal | Temporal | 3 | no |
| Device | Has_value | Value | 3 | no |
| Non-query-able | Has_temporal | Temporal | 3 | no |
| Value | Has_value | Value | 2 | no |
| Grammar_Error | Has_negation | Negation | 2 | no |
| Subjective_judgement | Has_temporal | Temporal | 1 | no |
| Multiplier | Has_value | Value | 1 | no |
| Context_Error | Has_temporal | Temporal | 1 | no |

Texts mapped to pregnancy:

| Type | Text | Count |
|---|---|---|
| Condition | pregnant | 230 |
| Condition | pregnancy | 195 |
| Condition | singleton pregnancy | 11 |
| Observation | pregnant | 5 |
| Condition | multiple pregnancy | 3 |
| Observation | become pregnant | 3 |
| Condition | pregnancies | 2 |
| Condition | hypertensive disorders of pregnancy | 2 |
| Condition | pregnancy test | 1 |
| Observation | partners are pregnant | 1 |
| Condition | pregnancy outcome | 1 |
| Condition | molar pregnancy | 1 |
| Observation | physiologically capable of becoming pregnant | 1 |
| Observation | desire/intent to become pregnant | 1 |
| Condition | singleton pregnancies | 1 |
| Condition | multifetal pregnancy | 1 |
| Condition | pregnants | 1 |
| Observation | pregnancy | 1 |
| Condition | hypertensive diseases of pregnancy | 1 |
| Condition | ectopic pregnancy | 1 |
| Observation | possible pregnancy | 1 |
| Condition | pregnancy loss | 1 |
| Observation | method to prevent pregnancy | 1 |
| Condition | intra-uterine pregnancy | 1 |
| Condition | multi-fetal pregnancy | 1 |

**Unmapped.**
- Entities that give no field: Qualifier 4,157; Value 4,002; Temporal 3,580; Drug 3,293; Procedure 2,791; Observation 1,202; Reference_point 934; Negation 843; Non-query-able 786; Multiplier 671; Mood 616; Parsing_Error 608; Measurement 535; Post-eligibility 485; Device 386; Non-representable 304; Person 284; Undefined_semantics 265; Informed_consent 258; Subjective_judgement 241; Pregnancy_considerations 190; Visit 165; Context_Error 143; Line 100; Competing_trial 96; Grammar_Error 82; Not_a_criteria 76; Intoxication_considerations 5; c-Requires_causality 1.
  This includes Persons with no Value and no sex word, Measurements with no Value, Drugs and Procedures with no Temporal, and every annotation and error type.
- Relations not used: AND 3,715; Has_qualifier 3,535; Subsumes 2,061; Has_index 905; Has_multiplier 632; Has_mood 527; multi 508; Has_context 223; causal 37; OR 7; v-AND 4; `*` lines: OR 5,011; NOT 4. Has_value, Has_temporal and Has_negation on other argument types are not used either.

## Alignment (plan section 6)

| Step | Count |
|---|---|
| Chia trials | 1,000 |
| in our snapshot (`data/flat/20261201T0531Z/trials.parquet`) | 999 |
| in the sample (chia: `reports/sample_chia.json`, 999 trials) | 999 |
| with any rule in `data/rules_chia/20261201T0531Z/rules.parquet` | 883 |
| aligned lines (exact after lowercasing and collapsing whitespace) | 10,623 |

- Diagnostic only, not adopted: 12 more line(s) in the sample's trials would match if a trailing ";" or "." were ignored.
- Diagnostic only, not the section 6 sample: against every trial in the snapshot, 10,623 of 12,409 non-blank Chia lines match exactly, in 952 trials; 12 more would match with a trailing ";" or "." ignored.

### Chia file against our section (aligned lines)

- inc on inclusion or exc on exclusion: 10,423. Mismatch: 113. Other: our section is none 87.

| nct_id | line_no | Chia file | Our section |
|---|---|---|---|
| NCT01009359 | 10 | exc | inclusion |
| NCT01352598 | 11 | inc | exclusion |
| NCT01352598 | 12 | inc | exclusion |
| NCT01352598 | 13 | inc | exclusion |
| NCT01352598 | 14 | inc | exclusion |
| NCT01352598 | 15 | inc | exclusion |
| NCT01352598 | 16 | inc | exclusion |
| NCT01352598 | 17 | inc | exclusion |
| NCT01944800 | 7 | inc | exclusion |
| NCT01944800 | 8 | inc | exclusion |
| NCT01944800 | 9 | inc | exclusion |
| NCT01944800 | 10 | inc | exclusion |
| NCT01944800 | 11 | inc | exclusion |
| NCT01944800 | 13 | inc | exclusion |
| NCT01944800 | 14 | inc | exclusion |
| NCT01944800 | 15 | inc | exclusion |
| NCT01944800 | 16 | inc | exclusion |
| NCT01944800 | 17 | inc | exclusion |
| NCT01944800 | 18 | inc | exclusion |
| NCT01944800 | 19 | inc | exclusion |
| NCT01944800 | 20 | inc | exclusion |
| NCT01944800 | 21 | inc | exclusion |
| NCT01944800 | 23 | inc | exclusion |
| NCT01944800 | 24 | inc | exclusion |
| NCT01944800 | 25 | inc | exclusion |
| NCT01944800 | 26 | inc | exclusion |
| NCT01944800 | 27 | inc | exclusion |
| NCT01944800 | 28 | inc | exclusion |
| NCT02042287 | 9 | inc | exclusion |
| NCT02042287 | 10 | inc | exclusion |
| NCT02042287 | 11 | inc | exclusion |
| NCT02042287 | 12 | inc | exclusion |
| NCT02042287 | 13 | inc | exclusion |
| NCT02256943 | 10 | inc | exclusion |
| NCT02256943 | 11 | inc | exclusion |
| NCT02256943 | 12 | inc | exclusion |
| NCT02256943 | 13 | inc | exclusion |
| NCT02256943 | 14 | inc | exclusion |
| NCT02256943 | 15 | inc | exclusion |
| NCT02256943 | 16 | inc | exclusion |
| NCT02256943 | 17 | inc | exclusion |
| NCT02256943 | 18 | inc | exclusion |
| NCT02256943 | 19 | inc | exclusion |
| NCT02256943 | 20 | inc | exclusion |
| NCT02256943 | 21 | inc | exclusion |
| NCT02256943 | 22 | inc | exclusion |
| NCT02256943 | 23 | inc | exclusion |
| NCT02256956 | 10 | inc | exclusion |
| NCT02256956 | 11 | inc | exclusion |
| NCT02256956 | 12 | inc | exclusion |
| NCT02256956 | 13 | inc | exclusion |
| NCT02256956 | 14 | inc | exclusion |
| NCT02256956 | 15 | inc | exclusion |
| NCT02256956 | 16 | inc | exclusion |
| NCT02256956 | 17 | inc | exclusion |
| NCT02256956 | 18 | inc | exclusion |
| NCT02256956 | 19 | inc | exclusion |
| NCT02256956 | 20 | inc | exclusion |
| NCT02256956 | 21 | inc | exclusion |
| NCT02256956 | 22 | inc | exclusion |
| NCT02256956 | 23 | inc | exclusion |
| NCT02457442 | 8 | inc | exclusion |
| NCT02457442 | 9 | inc | exclusion |
| NCT02457442 | 10 | inc | exclusion |
| NCT02457442 | 11 | inc | exclusion |
| NCT02457442 | 12 | inc | exclusion |
| NCT02457442 | 13 | inc | exclusion |
| NCT02457442 | 14 | inc | exclusion |
| NCT02457442 | 15 | inc | exclusion |
| NCT02457442 | 16 | inc | exclusion |
| NCT02504203 | 7 | inc | exclusion |
| NCT02504203 | 8 | inc | exclusion |
| NCT02944604 | 19 | inc | exclusion |
| NCT02944604 | 20 | inc | exclusion |
| NCT02944604 | 21 | inc | exclusion |
| NCT02944604 | 22 | inc | exclusion |
| NCT02944604 | 23 | inc | exclusion |
| NCT03156855 | 7 | inc | exclusion |
| NCT03156855 | 8 | inc | exclusion |
| NCT03156855 | 9 | inc | exclusion |
| NCT03156855 | 10 | inc | exclusion |
| NCT03156855 | 11 | inc | exclusion |
| NCT03156855 | 12 | inc | exclusion |
| NCT03156855 | 13 | inc | exclusion |
| NCT03156855 | 14 | inc | exclusion |
| NCT03256864 | 15 | exc | inclusion |
| NCT03256864 | 16 | exc | inclusion |
| NCT03256864 | 17 | exc | inclusion |
| NCT03256864 | 18 | exc | inclusion |
| NCT03278548 | 12 | inc | exclusion |
| NCT03278548 | 13 | inc | exclusion |
| NCT03278548 | 15 | inc | exclusion |
| NCT03278548 | 16 | inc | exclusion |
| NCT03278548 | 17 | inc | exclusion |
| NCT03278548 | 18 | inc | exclusion |
| NCT03278548 | 19 | inc | exclusion |
| NCT03278548 | 20 | inc | exclusion |
| NCT03278548 | 21 | inc | exclusion |
| NCT03278548 | 22 | inc | exclusion |
| NCT03278548 | 23 | inc | exclusion |
| NCT03278548 | 24 | inc | exclusion |
| NCT03278548 | 25 | inc | exclusion |
| NCT03278548 | 26 | inc | exclusion |
| NCT03278548 | 27 | inc | exclusion |
| NCT03278548 | 28 | inc | exclusion |
| NCT03350815 | 15 | inc | exclusion |
| NCT03350815 | 16 | inc | exclusion |
| NCT03350815 | 17 | inc | exclusion |
| NCT03350815 | 18 | inc | exclusion |
| NCT03350815 | 21 | inc | exclusion |
| NCT03350815 | 22 | inc | exclusion |
| NCT03350815 | 23 | inc | exclusion |
| NCT03350815 | 24 | inc | exclusion |

## Metrics (field presence only, no target)

Unit: an aligned line and a field (10,623 aligned lines x 8 fields). Chia has the field when a concept on the line maps to it; Eligo has it when a rule-category rule of that field is on the same nct_id and line_no. Precision = both / Eligo; recall = both / Chia. Values are not compared.
Threshold used: 200 aligned lines.

| Field | Chia | Eligo | Both | Precision | Recall |
|---|---|---|---|---|---|
| age | 546 | 454 | 435 | 435 of 454 = 0.958 (95% Wilson interval 0.936 to 0.973) | 435 of 546 = 0.797 (95% Wilson interval 0.761 to 0.828) |
| sex | 396 | 52 | 42 | 42 of 52 = 0.808 (95% Wilson interval 0.681 to 0.892) | 42 of 396 = 0.106 (95% Wilson interval 0.079 to 0.140) |
| condition_present | 5289 | 725 | 687 | 687 of 725 = 0.948 (95% Wilson interval 0.929 to 0.962) | 687 of 5289 = 0.130 (95% Wilson interval 0.121 to 0.139) |
| condition_absent | 287 | 28 | 19 | 19 of 28 = 0.679 (95% Wilson interval 0.493 to 0.821) | 19 of 287 = 0.066 (95% Wilson interval 0.043 to 0.101) |
| pregnancy | 390 | 279 | 200 | 200 of 279 = 0.717 (95% Wilson interval 0.661 to 0.766) | 200 of 390 = 0.513 (95% Wilson interval 0.463 to 0.562) |
| lab_range | 1604 | 423 | 408 | 408 of 423 = 0.965 (95% Wilson interval 0.942 to 0.978) | 408 of 1604 = 0.254 (95% Wilson interval 0.234 to 0.276) |
| medication_within | 395 | 115 | 74 | 74 of 115 = 0.643 (95% Wilson interval 0.553 to 0.725) | 74 of 395 = 0.187 (95% Wilson interval 0.152 to 0.229) |
| procedure_within | 645 | 39 | 36 | 36 of 39 = 0.923 (95% Wilson interval 0.797 to 0.973) | 36 of 645 = 0.056 (95% Wilson interval 0.041 to 0.076) |
| pooled | 9552 | 2115 | 1901 | 1901 of 2115 = 0.899 (95% Wilson interval 0.885 to 0.911) | 1901 of 9552 = 0.199 (95% Wilson interval 0.191 to 0.207) |

Aligned lines by Eligo line category (`reports/coverage_chia.csv`; a line the router or the LLM declined has no Eligo rule by design): decline:out_of_catalog 2,973; rule 2,015; decline:ambiguous 1,439; decline:subjective 1,377; decline:administrative 920; low_confidence 881; schema_refused:both_rule_and_decline 444; decline:not_patient_criterion 162; schema_refused:malformed 104; cohort_specific 93; no_section_heading 87; schema_refused:bad_unit 60; inclusion_disjunction 46; schema_refused:span_not_found 11; non_patient_population 11.

### On aligned lines Eligo encoded as rules (breakdown, no target)

2,015 of 10,623 aligned lines have Eligo category `rule` in `reports/coverage_chia.csv`. The all-lines table above is the main result; this table only breaks it down.

| Field | Chia | Eligo | Both | Precision | Recall |
|---|---|---|---|---|---|
| age | 439 | 454 | 435 | 435 of 454 = 0.958 (95% Wilson interval 0.936 to 0.973) | 435 of 439 = 0.991 (95% Wilson interval 0.977 to 0.996) |
| sex | 187 | 52 | 42 | 42 of 52 = 0.808 (95% Wilson interval 0.681 to 0.892) | 42 of 187 = 0.225 (95% Wilson interval 0.171 to 0.290) |
| condition_present | 877 | 725 | 687 | 687 of 725 = 0.948 (95% Wilson interval 0.929 to 0.962) | 687 of 877 = 0.783 (95% Wilson interval 0.755 to 0.809) |
| condition_absent | 32 | 28 | 19 | 19 of 28 = 0.679 (95% Wilson interval 0.493 to 0.821) | 19 of 32 = 0.594 (95% Wilson interval 0.423 to 0.745) |
| pregnancy | 203 | 279 | 200 | 200 of 279 = 0.717 (95% Wilson interval 0.661 to 0.766) | 200 of 203 = 0.985 (95% Wilson interval 0.957 to 0.995) |
| lab_range | 488 | 423 | 408 | 408 of 423 = 0.965 (95% Wilson interval 0.942 to 0.978) | 408 of 488 = 0.836 (95% Wilson interval 0.801 to 0.866) |
| medication_within | 77 | 115 | 74 | 74 of 115 = 0.643 (95% Wilson interval 0.553 to 0.725) | 74 of 77 = 0.961 (95% Wilson interval 0.892 to 0.987) |
| procedure_within | 72 | 39 | 36 | 36 of 39 = 0.923 (95% Wilson interval 0.797 to 0.973) | 36 of 72 = 0.500 (95% Wilson interval 0.387 to 0.613) |
| pooled | 2375 | 2115 | 1901 | 1901 of 2115 = 0.899 (95% Wilson interval 0.885 to 0.911) | 1901 of 2375 = 0.800 (95% Wilson interval 0.784 to 0.816) |

Eligo and Both equal the all-lines table (every Eligo rule is on a rule line), so precision is the same and only Chia and recall differ.

## Limits

- Chia annotates text spans; Eligo writes typed rules. Only field presence is compared, never values.
- Chia was annotated on the registry text of its time. Alignment uses today's `clean_text`, so lines whose text changed since are not in the sample.
- Chia annotates spans inside OR, AND and cohort-specific lines, which Eligo declines by design.
- "Men and women" gives Chia sex spans; Eligo writes no sex rule for it (labelling guide rule 6).
- A text containing "pregnan" maps to pregnancy even when it names a condition (for example a disorder of pregnancy); every such text is listed above.
- The chia sample is every Chia trial in the snapshot, extracted only for this comparison (the section 6 fallback), with the same prompt, model and schema as the wide sample; it is not part of the wide sample's results.
