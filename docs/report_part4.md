# Part 4: rule extraction (draft for the team to rewrite)

Draft written from the repository on 15 December 2026. Every number is labelled:
- measured, with the file it comes from;
- estimate;
- publisher-reported;
- setting, a value in `params.yaml`.

Snapshot 20261201T0531Z, extraction prompt v1, model `claude-haiku-5-5`.

## 1. The problem

A trial's eligibility criteria are free text. To pre-screen patients, each criteria line has to become something
code can check: "Age between 18 and 75 years." becomes two rules, age at least 18 years and age at most 75 years.

Three constraints shape the design:
- **The LLM never decides eligibility.** It only turns one line into typed rules, or declines the line.
- **Every rule must be traceable to the words it came from,** so a coordinator can check it.
- **The run must be repeatable** without paying for the LLM again, and without an API key in CI.

## 2. Routing: which lines reach the LLM

Every criteria line gets exactly one category, checked in this order (`src/eligo/extract.py`). No LLM call happens
before step 7.

1. **Blank:** not_a_criterion.
2. **"No exclusion criteria":** none_declared.
3. **A heading:** not_a_criterion.
4. **No inclusion or exclusion section:** no_section_heading.
5. **A heading that names someone other than the patient:**
   - caregivers, donors, healthy volunteers and similar: non_patient_population;
   - any other cohort label outside a patient allowlist: cohort_specific.
6. **An item under an inclusion parent such as "at least one of the following":** inclusion_disjunction. These are
   alternatives, and matching treats every inclusion rule as required, so they are held back.
7. **Everything else goes to the LLM.** The result is rule, low_confidence (confidence below 0.7, a setting),
   decline:<reason>, schema_refused:<code>, or not_recorded (a replay cache miss).

Coverage always balances: every line in is accounted for. The wide sample has 218,361 lines in and 218,361
accounted for (measured, `reports/extract_stats_wide.json`).

## 3. The contract and the quote check

The LLM answers through one forced tool call and must return exactly `{"rules": [...], "decline": null}` or
`{"rules": [], "decline": {...}}` (`src/eligo/contract.py`).

**The catalog of fields is closed:**
- age, sex, condition_present, condition_absent, pregnancy, lab_range, medication_within, procedure_within.
- Operators: gte, lte, gt, lt, eq, present, absent. A range is two rules.
- Each rule carries a confidence from 0 to 1.
- A line outside the catalog (for example a performance score) is declined, not given a new field.

**Code checks every answer, and a failed answer is refused with one code:**
- unknown_field;
- bad_unit;
- span_not_found;
- both_rule_and_decline;
- malformed.

**The quote check is span_not_found.** Every rule carries a source_span, which must be a word-for-word substring of
the line's clean text. A rule whose quote is not in the line is refused, so every stored rule points at the words
it came from.

**Polarity comes from the line's section, never from the rule.** A rule says what the line says; matching and the
crosscheck apply inclusion or exclusion.

## 4. Record and replay

Every LLM answer is stored once, under a key: SHA-256 of [prompt version, model, effort, clean_text, parent_text]
(`src/eligo/llm_client.py`).
- **Replay is the default.** It needs no API key and never calls the API.
- **Recording** is a `--record` flag for the 30-trial sample, and `src/eligo/batch_record.py` for the wide sample.
- **Protection against silent changes.** A cached answer recorded with a different prompt, tool schema or message
  is refused, so a prompt change cannot silently reuse old answers. The version must be bumped.

**Two caches:**
- `outputs/cache/`, in Git: 624 entries, the 30-trial sample's 542 plus the fixture's 82 (measured,
  `docs/status.md`);
- `outputs/cache_wide/`, in DVC: 132,059 files, 160,478,088 bytes (measured, `outputs/cache_wide.dvc`).

Both samples replay with not_recorded 0 (measured, `reports/extract_stats.json` and
`reports/extract_stats_wide.json`). On 15 December 2026 both extract stages were re-run in replay with no API key,
and every output was byte-identical by md5 (measured, `docs/status.md`).

## 5. The two samples

### 30-trial sample (Type 2 diabetes)

**Method.** From the recruiting trials with the MeSH condition "Diabetes Mellitus, Type 2", 720 trials (measured,
`reports/sample.json`), the first 30 by md5(nct_id) were taken. The order is fixed, so anyone gets the same 30.

**Results:**
- **Coverage:** 795 lines in, all accounted for. 572 reached the LLM: rule 114, low_confidence 60, declines 349,
  schema_refused 49 (measured, `reports/extract_stats.json`).
- **Rules:** 274 rules written, 172 of them from rule lines in 27 of the 30 trials. Matching uses only those 172
  (measured, `data/rules/20261201T0531Z/rules.parquet`).
- **Tokens:** 2,181,530 input and 70,811 output (measured, `reports/extract_stats.json`).
- **Cost:** about $0.25 (estimate, from those tokens at $0.10 / $0.50 per million tokens, publisher-reported).

### Wide sample (every disease area)

**Why.** One disease area does not show that the method generalises.

**Method.** For each of 23 top-level MeSH disease areas, the first 600 recruiting trials by md5(nct_id) were
taken, plus 600 trials with no MeSH term. Then one trial was added for every condition not yet covered.
- 9,918 trials: 8,659 by area and 1,259 added (measured, `reports/sample_wide.json`).
- Conditions covered: 4,180 of 4,180 (measured, `reports/sample_wide.json`).

**Batch API.** The wide sample was recorded through the Message Batches API with `src/eligo/batch_record.py`,
which sends the same requests and writes the same cache format as normal recording.
- `submit --max-usd` refuses to start if the estimate is higher than the cap.
- A trial run of 20 requests came first, then round 1 of 131,496 requests. All succeeded, with 0 errored, expired
  or canceled (measured, `reports/batch_spend.json`).
- The system prompt was written to the prompt cache once and read by every other request: cache write 3,776
  tokens, cache read 496,525,120 tokens in round 1 (measured, `reports/batch_spend.json`).

**Cost:** 0.0015 + 8.0024 = about 8.00 USD (estimate, `reports/batch_spend.json`). This is computed at
`batch.price_per_mtok`: $0.05 input and $0.25 output per million tokens, half the standard price, not yet checked
against the pricing page. It stays an estimate until the Anthropic Console bill is confirmed.

**Results:**
- **Coverage:** 218,361 lines, balanced.
  - Categories: not_a_criterion 64,978; rule 23,802; low_confidence 9,287; declines 101,913; schema_refused 7,750
    (measured, `reports/extract_stats_wide.json`).
  - 46,785 rules written, 31,641 of them from rule lines, in 7,889 trials (measured, `docs/status.md`).

## 6. Crosscheck: the LLM's age and sex rules against the registry

The registry has structured age and sex fields for every trial. The crosscheck compares them with the LLM's rules
for the same trial (`src/eligo/crosscheck.py`). Agreement is agree / (agree + boundary + disagree + llm_only), over
rows where the LLM wrote a rule.

| | 30-trial sample | wide sample |
|---|---|---|
| all fields | 32/36 = 0.889 | 8,275/10,069 = 0.822 |
| age_min | 19/20 | 5,463/6,397 = 0.854 |
| age_max | 12/14 | 2,450/2,983 = 0.821 |
| sex | 1/2 | 362/689 = 0.525 |

Measured, from `reports/agreement.md` and `reports/agreement_wide.md`.

**The 30-trial base is small.** Its 4 non-agreements were each read by hand (`docs/status.md`):
- a registry less complete than the text;
- an inline cohort merged into one bound;
- a boundary case.

**Age holds at scale; sex does not.** Age agreement stays above 0.8 on the wide sample. Sex drops to 0.525
(section 8).

## 7. Results per disease area

From `reports/area_results_wide.md` (measured, `src/eligo/area_results.py`):
- **Coverage of areas.** Every area's trial count matches the sample's own count. Areas overlap, because a trial can
  sit in several.
- **Agreement is steady across areas, sex is not.**
  - Agreement over all fields stays in a narrow band: from 613/855 = 0.717 (Congenital, Hereditary, and Neonatal
    Diseases and Abnormalities) to 589/659 = 0.894 (Chemically-Induced Disorders), among the 22 areas with at
    least 600 trials.
  - Sex agreement varies much more: from 2/21 = 0.095 (Otorhinolaryngologic Diseases) to 150/187 = 0.802
    (Urogenital Diseases).
- **Rollups.** The table gives the rollup counts per area (excluded, possible_needs_info, possible_match, no_rules)
  over 50 patients x the area's trials. The 50 Synthea patients were generated for the diabetes sample, so the
  rollups outside diabetes say little. The comparison row "Diabetes Mellitus, Type 2" has 130 trials in the wide
  sample.

[Insert the table from `reports/area_results_wide.md`, or a shortened version.]

## 8. The sex finding

From `reports/sex_disagreement_wide.md`, all counts measured from `reports/agreement_wide.csv`, the wide rules and
the criteria lines.

**How the crosscheck reads polarity.** It reads an exclusion rule `sex = female` as "this trial admits men only".

The 327 sex disagreements fall into four groups:

| cause | trials |
|---|---|
| Registry ALL; the LLM wrote a sex rule from a subgroup line (pregnant, breastfeeding, childbearing potential) | 246 (75.2%) |
| Cohort lines: the rules imply both sexes after polarity | 34 |
| Registry ALL; a single-sex line with no subgroup keyword | 32 |
| Registry gives one sex, the rules give the other | 15 |

**The main cause is the extraction, not the registry.**
- A line like "Females who are pregnant or breastfeeding" excludes a subgroup of women. The LLM wrote it as an
  exclusion rule `sex = female`, which excludes all women. 173 of the 252 sex rules in this group are on exclusion
  lines like that; the other 79 are on inclusion lines that set conditions for women who join.
- Matching uses these rules: in those 246 trials, 4,158 of 12,250 patient x trial pairs are excluded by the sex rule
  alone (measured, `reports/match_results_wide.csv`).
- Only the 32 lines with no subgroup keyword are candidates for a trial text that is stricter than the registry.

**Hand check.** 20 of the 327, chosen by md5(nct_id) across the causes, are set out in
`reports/sex_disagreement_check.md` for a person to judge. [Add the result once filled in.]

## 9. Known limits

- **Mixed lines are refused whole.** A line partly inside and partly outside the catalog is refused as
  both_rule_and_decline, so its in-catalog rules are lost: 6,212 of 218,361 lines in the wide sample (2.8%) and 37
  of 795 in the 30-trial sample (4.7%) (measured, `docs/status.md`).
- **Sex rules from subgroup lines** (section 8).
- **Many outcomes are unknown.** In the wide sample, 1,032,600 of 1,582,050 rule outcomes are unknown, mainly
  condition terms the mapping does not cover (measured, `docs/status.md`). The patients were generated for
  diabetes.
- **Some structure is not detected:**
  - disjunctions written as top-level lines rather than nested items;
  - cohort labels written inside a line's text;
  - several criteria on one line.
- **Units are not validated.** lab_range requires a unit, but the unit is not checked against a list.
- **The review threshold is untuned.** The 0.7 confidence threshold is a starting value (setting).

## 10. Prompt v2 candidates (listed, not built)

**Decision (15 December 2026):** extraction stays on prompt v1 for both samples. A v2 prompt would invalidate both
caches and the agent's recorded answers. The candidates are kept for later.

Candidates from the 30-trial sample (`docs/status.md`):
- medication or procedure with no time window;
- condition recency given by a parent line;
- labs with no unit written;
- mixed lines;
- bare condition lines declined as ambiguous.

Candidate from the wide sample:
- do not turn a line about a subgroup of one sex (pregnancy, breastfeeding, childbearing potential) into a
  whole-sex rule. Pregnancy has its own field.

  This comes from section 8 and is to be confirmed by the hand check.
