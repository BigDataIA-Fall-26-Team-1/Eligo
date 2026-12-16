# Part 10: Chia external comparison

Scored by `src/eligo/eval_chia.py` on 2026-12-16. Spec: `docs/evaluation_plan.md` section 6. Every count is measured from the files named here unless labelled otherwise. No LLM call, no recording.

## Source

- Citation: Kury F. et al. 2020, Chia, an annotated corpus of clinical trial eligibility criteria (Scientific Data), as cited in docs/evaluation_plan.md section 6.
- Licence: CC BY 4.0 (publisher-reported). The download has no licence file of its own.
- Read from `data/external/chia/without_scope` (git-ignored, never committed): 1,000 trials, 2,000 criteria files (inc and exc), 12,409 non-blank lines (measured).

## Sample used

- **wide**: the section 6 sample. `reports/sample_chia.json` exists, but these do not exist yet: `data/rules_chia/20261201T0531Z/rules.parquet`, `reports/coverage_chia.csv`. So the Chia fallback is not used (record it with batch_record.py --scope chia, then replay extract.py --scope chia).
- Trials: `reports/sample_wide.json`; Eligo rules: `data/rules_wide/20261201T0531Z/rules.parquet`; line categories: `reports/coverage_wide.csv`.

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
| in the sample (wide: `reports/sample_wide.json`, 9,918 trials) | 0 |
| with any rule in `data/rules_wide/20261201T0531Z/rules.parquet` | 0 |
| aligned lines (exact after lowercasing and collapsing whitespace) | 0 |

- Diagnostic only, not adopted: 0 more line(s) in the sample's trials would match if a trailing ";" or "." were ignored.
- Diagnostic only, not the section 6 sample: against every trial in the snapshot, 10,623 of 12,409 non-blank Chia lines match exactly, in 952 trials; 12 more would match with a trailing ";" or "." ignored.

### Chia file against our section (aligned lines)

- inc on inclusion or exc on exclusion: 0. Mismatch: 0. Other: none.

## Result: stopped (fewer than 200 aligned lines)

Only 0 line(s) align, fewer than the 200 the plan needs, so no metric is computed. The plan's fallback is to extract the missing Chia trials; it needs the user's cost approval first, and this script does no extraction and no recording.

- Size of the fallback: 999 Chia trials in the snapshot but not in the wide sample, with 18,734 criteria lines in `data/flat/20261201T0531Z/criteria_lines.parquet` (measured).
- Cost per line: 8.0024 USD / 131,496 batch entries = 0.0000609 USD (estimate, from `reports/batch_spend.json`).
- Fallback cost: at most 1.14 USD (estimate; an upper bound, because the router triages some lines before the LLM).

## Limits

- Chia annotates text spans; Eligo writes typed rules. Only field presence is compared, never values.
- Chia was annotated on the registry text of its time. Alignment uses today's `clean_text`, so lines whose text changed since are not in the sample.
- Chia annotates spans inside OR, AND and cohort-specific lines, which Eligo declines by design.
- "Men and women" gives Chia sex spans; Eligo writes no sex rule for it (labelling guide rule 6).
- A text containing "pregnan" maps to pregnancy even when it names a condition (for example a disorder of pregnancy); every such text is listed above.
- The wide sample holds recruiting trials only (params `sample_wide.status`), while Chia's trials are older; that decides how many trials reach the sample.
