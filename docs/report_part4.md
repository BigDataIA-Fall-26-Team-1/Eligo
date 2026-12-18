# Part 4: Rule extraction and the registry crosscheck

Labels used: **measured** (with its file), **estimate**, **publisher-reported**, **target**. Status labels:
**built**, **planned**, **stretch**.

## In one sentence

A coordinator cannot read the free-text criteria of every trial for every patient, so Eligo turns each criteria
line into typed rules that code can check, and says plainly which lines it could not turn into rules.

Example: "Age between 18 and 75 years." becomes two rules, age at least 18 years and age at most 75 years.

Three constraints shape the design:
- **The LLM never decides eligibility.** It only turns one line into typed rules, or declines the line.
- **Every rule must be traceable to the words it came from,** so a coordinator can check it.
- **The run must be repeatable** without paying for the LLM again, and without an API key in CI.

## Status

| Component | Status | Where |
|---|---|---|
| Routing, extraction, contract, record and replay (30-trial sample) | built | `src/eligo/extract.py`, `contract.py`, `llm_client.py`, `prompts/extract_v1.md` |
| Crosscheck against registry fields | built | `src/eligo/crosscheck.py` |
| Wide sample (9,918 trials) through the Message Batches API | built | `src/eligo/sample_wide.py`, `batch_record.py` |
| Chia scope (external comparison, Part 10) | built | `src/eligo/sample_chia.py`, `extract.py --scope chia` |
| Prompt v2 (OR inside a line, cohorts, partial lines) | planned, not built | candidates in `docs/status.md` |

## How it works

### 1. Routing in code, before any LLM call

Every line of `criteria_lines` gets exactly one category. Code checks these steps in order. Only a line that
reaches step 7 is sent to the model (`src/eligo/extract.py`, docstring and `route_line`).

1. Blank line: `not_a_criterion`.
2. "No exclusion criteria" style statement: `none_declared` (zero rules is the right answer).
3. Heading: `not_a_criterion`.
4. The trial has no inclusion or exclusion heading: `no_section_heading`. We never guess the section.
5. The heading names a non-patient group (caregiver, donor, healthy volunteer and similar): `non_patient_population`.
   Any other qualifier that is not patient-like: `cohort_specific`.
6. A nested inclusion line under a parent such as "at least one of the following": `inclusion_disjunction`.
   Matching treats every inclusion rule as required, so these OR items are held back.
7. The model is called. The result is one of: `rule`, `low_confidence`, `decline:<reason>`,
   `schema_refused:<code>`, or `not_recorded` (a replay cache miss).

Every line ends in exactly one category, and the stage stops with an error if lines in and lines accounted
for differ.

### 2. The closed catalog of 8 fields

The model may only use these fields (`CATALOG` in `src/eligo/contract.py`):

| Field | Operators | Value | Unit |
|---|---|---|---|
| `age` | gte, lte, gt, lt, eq | number | years, months, weeks or days |
| `sex` | eq | male or female | none |
| `condition_present` | present | text term | none |
| `condition_absent` | absent | text term | none |
| `pregnancy` | present, absent | none | none |
| `lab_range` | gte, lte, gt, lt, eq | number, plus a lab item | required (not yet checked against a list) |
| `medication_within` | present, absent | text term | time unit and a window |
| `procedure_within` | present, absent | text term | time unit and a window |

There is no `between`: "18 to 75 years" becomes two rules. Anything outside the catalog (for example ECOG
status) must be declined. The model cannot add a field.

### 3. The Pydantic contract

The model answers through one forced tool call, `record_line_output` (`src/eligo/llm_client.py`). The output
must have one of two shapes:

- `{"rules": [...], "decline": null}`
- `{"rules": [], "decline": {...}}`

Rules of the contract (`src/eligo/contract.py`):
- The model gets one line's clean text and its parent line only.
- Polarity comes from the line's section, never from the model. A rule states what the line says. Matching
  applies inclusion or exclusion.
- Every rule needs a `confidence` from 0 to 1. A rule below `review.confidence_threshold` 0.7 (a starting value,
  not tuned, `params.yaml`) sends its line to `low_confidence`. Those rules are kept but never used in matching.
- `nct_id`, line number, prompt version and model id are added by code, never taken from the model. Extra keys
  are refused.

### 4. Five refusal codes

`validate_output` either accepts the output or refuses it with exactly one code:

| Code | Meaning |
|---|---|
| `both_rule_and_decline` | rules and a decline at the same time |
| `unknown_field` | a field outside the catalog |
| `bad_unit` | a unit missing, not allowed, or given where none is allowed |
| `malformed` | bad JSON, a missing or extra key, a wrong operator, confidence outside 0 to 1, or neither rules nor decline |
| `span_not_found` | the quoted `source_span` is not word for word in the line |

When several problems are present, the first in this order wins: both_rule_and_decline, unknown_field,
bad_unit, malformed, span_not_found.

### 5. The quote check

Every rule must carry a `source_span`, and the span must appear word for word in the line's `clean_text`.
Otherwise the line is refused as `span_not_found`. So every rule points to the exact words it came from. The
check runs in code, not in the model.

### 6. Record once, replay forever

- Model: `claude-haiku-5-5`, effort low, prompt `prompts/extract_v1.md` (`params.yaml`, `llm`).
- Each answer is stored in one file per cache key. The key is the SHA-256 of prompt version, model, effort,
  `clean_text` and `parent_text` (`cache_key` in `src/eligo/llm_client.py`).
- A cached answer is refused if the prompt file or the tool schema changed without a version bump.
- Replay is the default and needs no API key. CI and the tests only replay.
- A line with no cached answer in replay becomes `not_recorded`. It is never guessed.
- The wide sample was recorded through the Message Batches API (`src/eligo/batch_record.py`), which sends the
  same requests and writes the same cache format. `submit --max-usd` refuses to start if the estimate is higher
  than the cap. A trial run of 20 requests came first.
- In the batch, the system prompt was written to the prompt cache once and read by every other request: cache
  write 3,776 tokens, cache read 496,525,120 tokens in round 1 (measured, `reports/batch_spend.json`).
- Two caches:
  - `outputs/cache/`, in Git: 624 entries, the 30-trial sample's 542 plus the fixture's 82 (measured,
    `docs/status.md`);
  - `outputs/cache_wide/`, in DVC: 132,059 files, 160,478,088 bytes (measured, `outputs/cache_wide.dvc`).
- Both samples replay with not_recorded 0 (measured, `reports/extract_stats.json`,
  `reports/extract_stats_wide.json`). On 15 December 2026 both extract stages were re-run in replay with no API
  key, and every output was byte-identical by md5 (measured, `docs/status.md`).

## The two samples

### 30-trial Type 2 diabetes sample (built)

- Trials: 720 recruiting trials carry the MeSH condition term "Diabetes Mellitus, Type 2". 30 were chosen by
  `md5(nct_id)` order (measured, `reports/sample.json`).
- Lines: 795 in, 795 accounted for (measured, `reports/extract_stats.json`).
- Before the model: not_a_criterion 218, no_section_heading 5.
- 572 lines reached the model:
  - rule 114, low_confidence 60;
  - declines 349 (out_of_catalog 121, ambiguous 86, administrative 75, subjective 56, not_patient_criterion 11);
  - refused 49 (both_rule_and_decline 37, malformed 9, bad_unit 3).
  - not_recorded 0.
- Rules written: 274. 172 come from `rule` lines in 27 of the 30 trials and are used in matching (measured,
  `reports/extract_stats.json` and `docs/status.md`).

Matchable rules by field (measured, `docs/status.md`, from `data/rules/20261201T0531Z/rules.parquet`):

| Field | Rules | Trials |
|---|---|---|
| lab_range | 53 | 16 |
| condition_present | 52 | 20 |
| age | 42 | 20 |
| pregnancy | 12 | 11 |
| medication_within | 6 | 4 |
| condition_absent | 4 | 2 |
| sex | 2 | 2 |
| procedure_within | 1 | 1 |

### Wide sample, 9,918 trials (built)

- Why: one disease area does not show the method generalises.
- Selection: 600 recruiting trials by `md5(nct_id)` from each of 23 top-level MeSH disease areas and from a group
  of trials with no MeSH term (`reports/sample_wide_areas.csv`). Areas overlap, so this gives 8,659 trials. Then
  1,259 trials were added so every condition is covered once. 9,918 trials; 4,180 of 4,180 conditions covered
  (measured, `reports/sample_wide.json`).
- Lines: 218,361 in, 218,361 accounted for; not_recorded 0 (measured, `reports/extract_stats_wide.json`).
  - Routed before the model: not_a_criterion 64,978; no_section_heading 4,847; cohort_specific 4,205;
    inclusion_disjunction 964; non_patient_population 602; none_declared 13.
  - 142,752 lines reached the model: rule 23,802; low_confidence 9,287; declines 101,913; refused 7,750
    (both_rule_and_decline 6,212; malformed 872; bad_unit 474; span_not_found 192).
- Rules written: 46,785 (measured, `reports/extract_stats_wide.json`). 31,641 of them come from `rule` lines, in
  7,889 trials (measured, `docs/status.md`).

## The crosscheck against registry fields (built)

**What it checks.** The registry has structured fields the model never sees: `min_age_years`, `max_age_years`,
`max_age_unbounded` and `sex`. The crosscheck compares the model's age and sex rules with them
(`src/eligo/crosscheck.py`).

- Exclusion flips side and strictness. An exclusion "age < 18" means a lower bound of 18, inclusive.
- Several bounds on one side are combined, and the tightest one is compared.
- Six outcomes: agree, boundary (same value, different strictness, or one unit apart), disagree, llm_only,
  structured_only and both_unrestricted.
- The agreement rate is agree / (agree + boundary + disagree + llm_only), so only rows where the model wrote a
  rule count.

**Results.**

| Sample | Agreement | Target | Result |
|---|---|---|---|
| 30 trials | 32 of 36 = 0.889 (measured, `reports/agreement.md`) | at least 0.85 (target, README 9.1) | target met |
| Wide, 9,918 trials | 8,275 of 10,069 = 0.822 (measured, `reports/agreement_wide.md`) | at least 0.85 (target) | **target missed** |

Wide sample by field (measured, `reports/agreement_wide.md`):
- age_min 5,463 of 6,397 = 0.854;
- age_max 2,450 of 2,983 = 0.821;
- sex 362 of 689 = 0.525.
- Age alone (age_min plus age_max) is 7,913 of 9,380 = 0.844 (measured, computed from the same file). It is also
  below the target, so sex is the main reason for the miss but not the only one.

**On 30 trials, the 4 rows that are not "agree" were each read by hand** (`docs/status.md`):
- NCT07083336 age_max: the text says "Age between 18 and 75 years", while the registry has no upper limit.
  The text is stricter than the registry.
- NCT07702890 age_max and sex: four cohorts written as plain text ("Part 1", "Part 2", ...) were merged into one
  rule. This is the inline-cohort limit, and the crosscheck caught it.
- NCT07911007 age_min (boundary): "age at diabetes diagnosis > 30 years" was encoded as age, a real error. It
  was flagged low_confidence, so it was kept out of matching.

**Why sex agreement is 0.525** (measured, `reports/sex_disagreement_wide.md`). There are 327 sex disagreements:

| Cause | Trials | Share |
|---|---|---|
| Registry says ALL; the model wrote a sex rule from a subgroup line (pregnancy, breastfeeding, childbearing potential, contraception, menopause) | 246 | 75.2% |
| Cohort lines: the model's rules imply both sexes | 34 | 10.4% |
| Registry says ALL; the line has no subgroup keyword | 32 | 9.8% |
| Other: the registry gives one sex, the model the other | 15 | 4.6% |

How the crosscheck reads polarity: an exclusion rule `sex = female` means "this trial admits men only".

The typical case is a line like "Females who are pregnant or breastfeeding". The line excludes a subgroup of women,
but the model wrote an exclusion rule `sex = female`, which excludes all women. 173 of the 252 sex rules in this
group are on exclusion lines (measured, `reports/sex_disagreement_wide.md`). Only the 32 lines with no subgroup
keyword are candidates for a trial text that is stricter than the registry.

A person checked 20 of the 327, drawn by `md5(nct_id)` across the causes: registry right 18, model right 2, both
partly 0 (measured, `reports/sex_disagreement_check.md`, judged by Pradyumna on 16 December 2026).

What we changed (#145, in matching, not in extraction): a sex rule from a subgroup line now gives `unknown`. In
the 246 trials, pairs that failed on the sex rule alone went from 4,158 to 21 (measured, `docs/status.md`, from
`reports/match_results_wide.csv`).

## Results per disease area

From `reports/area_results_wide.md` (measured, `src/eligo/area_results.py`):
- Every area's trial count matches the sample's own count. Areas overlap, because a trial can sit in several.
- **Agreement is steady across areas; sex is not.**
  - Agreement over all fields runs from 613/855 = 0.717 (Congenital, Hereditary, and Neonatal Diseases and
    Abnormalities) to 589/659 = 0.894 (Chemically-Induced Disorders), among the 22 areas with at least 600 trials.
  - Sex agreement runs from 2/21 = 0.095 (Otorhinolaryngologic Diseases) to 150/187 = 0.802 (Urogenital Diseases).
- The file also gives rollup counts per area over 50 patients. Those patients were generated for the diabetes
  sample, so the rollups outside diabetes say little. The comparison row "Diabetes Mellitus, Type 2" has 130 trials.

## Cost and speed

| Run | Lines (entries) | Total | Per line | Label |
|---|---|---|---|---|
| 30-trial sample, one call at a time | 542 unique calls | about $0.25 | not computed | estimate: 2,181,530 input and 70,811 output tokens (measured, `reports/extract_stats.json`) at $0.10 and $0.50 per million tokens (publisher-reported), `docs/status.md` |
| Wide trial run (batch) | 20 | $0.0015 | $0.000075 | estimate, `reports/batch_spend.json`, `reports/eval_cost_latency.md` |
| Wide round 1 (batch) | 131,496 | $8.0024 | $0.000061 | estimate, same files |
| Chia scope (batch) | 11,652 | $0.7045 | $0.000060 | estimate, same files |

- Batch costs use `batch.price_per_mtok` in `params.yaml`: $0.05 input and $0.25 output per million tokens, half
  the standard price, with prompt-cache multipliers. They stay an estimate until the Anthropic Console bill
  confirms them. The repo does not record a confirmed bill.
- All 131,516 wide batch requests succeeded, with 0 errored, expired or canceled (measured,
  `reports/batch_spend.json`).
- Speed of one interactive call: `latency_ms` median 793 ms, 90th percentile 1,215 ms, over 624 cache entries
  (measured, `reports/eval_cost_latency.md`; it includes SDK retries).

## Limits

- **Inline cohorts.** Cohort labels written inside the text (not as headings) are not detected. Rules from
  different cohorts get mixed (NCT05651919, NCT07702890, NCT07911007 line 17). Known, not fixed.
- **OR inside one line.** "Type 2 diabetes or HbA1c above 6.5%" becomes two rules that matching treats as AND. In
  B1-P this caused 7 of the 30 wrong rules (`docs/status.md`, from `reports/golden_precision_sheet.csv`). The
  3 December matching check found the same error (NCT07602036 line 3). OR is only detected through a parent line
  ("at least one of the following"), one level deep.
- **Partly out-of-catalog lines.** Some are refused as `both_rule_and_decline` (37 of 795 lines on 30 trials;
  6,212 of 218,361 on the wide sample), so their in-catalog rules are lost. Others were encoded only in part and
  not declined whole (7 of the 30 wrong B1-P rules, `docs/status.md`). Both are prompt v2 candidates.
- **Prompt v1 only.** Decided 15 December 2026: a v2 prompt would invalidate both caches and the agent recording,
  so it was not built before the final (`docs/status.md`, open decisions).
- **Other structure not detected:** OR items written as top-level lines rather than nested items, and several
  criteria on one line.
- **Units.** `lab_range` requires a unit but does not check it against a list.
- **The review threshold is untuned.** 0.7 is a starting value (`params.yaml`).
- **Many wide-sample outcomes are unknown.** 878,104 of 1,582,050 rule outcomes, 352,100 of them from condition
  terms the mapping does not cover (measured, `docs/status.md`, after #145 and #142). The patients were generated
  for the diabetes sample.
- **Precision and recall are below target.** Of the rules the model writes, 48 of 78 are exactly right (B1-P
  0.615, target missed). It also misses many rules a person would write, mostly by declining lines (B1 recall
  0.425, target missed). See Part 10.

## Prompt v2 candidates (listed, not built)

Decided 15 December 2026: extraction stays on prompt v1 for both samples (`docs/status.md`). The candidates:
- from the 30-trial sample (`docs/status.md`, evidence in `reports/coverage.csv`): medication or procedure with no
  time window; condition recency given by a parent line; labs with no unit written; mixed lines; bare condition
  lines declined as ambiguous;
- from the wide sample: do not turn a line about a subgroup of one sex (pregnancy, breastfeeding, childbearing
  potential) into a whole-sex rule, because pregnancy has its own field;
- from Part 10: OR inside one line, and lines only partly inside the catalog (see Part 10).
