# Part 3: ontology (draft for the team to rewrite)

Draft written from the repository on 18 December 2026 (`main` at `5a458e2`, which includes the Part 3 refresh
merged in #174). Every number is labelled:
- measured, with the file it comes from;
- estimate;
- setting, a value in `params.yaml` or another repo file.

Vocabulary versions (setting, `params.yaml` `ontology:`): UMLS 2026AB (release date 20261009), SNOMED CT
SNOMEDCT_US_2026_09_01, MeSH MSH2027_2026_09_18. Snapshot 20261201T0531Z, 30 trials, 189 living Synthea patients
(measured, `reports/patient_expansion.json`).

## 1. What Part 3 had to deliver

A rule says a condition in words ("heart disease", "malignant disease"). A patient record holds SNOMED CT codes.
Before Part 3, a rule term matched only the exact codes in a hand-made list (`mappings/conditions_v1.csv`, 14 rows,
measured), so most condition terms gave "unknown".

Part 3 had to:
- link rule terms to patient codes through a medical hierarchy, so that a more specific patient code meets a broader
  rule term ("atrial fibrillation" meets "heart disease"), never the reverse;
- keep matching deterministic: code decides, no LLM at match time;
- keep a person in charge of every link from a rule term to a code;
- keep the licensed vocabulary files out of Git, DVC and the Docker images;
- show the effect on matching, measured before and after.

## 2. The vocabulary slice

**Sources.** SNOMED CT (the codes Synthea writes into patient records) and MeSH (the terms ClinicalTrials.gov uses),
both read from the UMLS release above. A SNOMED CT code and a MeSH heading are linked when they sit in the same UMLS
concept.

**Seeds: codes, not trial terms.** The slice starts from the 333 condition codes Synthea can generate, read from
242 module files of the Synthea jar, plus the v1 mapping codes (measured, `mappings/synthea_condition_codes.csv` and
`docs/status.md`). Because the seeds are codes, the slice does not change when trials are added.

**Build** (`src/eligo/ontology.py`; counts measured, `reports/ontology_audit.md`):
- SNOMED CT codes in UMLS: 543,259; active "is a" links: 650,757; suppressed (retired) "is a" rows skipped: 615,420.
- Seeds not found in SNOMED CT: 0.
- Slice (seeds plus every "is a" ancestor): 1,670 concepts, 3,090 links; 430 of the concepts have a MeSH heading.
- 6 Synthea codes are inactive in this release, so they have no active parent and match only a rule mapped to that
  exact code (listed in the audit).

**Checks during the build** (each stops the build and writes nothing if it fails; measured, `reports/ontology_audit.md`):
every UMLS row has the expected fields; the UMLS file SHA-256 equals `params.yaml`; every "is a" row's atoms are
found in MRCONSO; no link leaves the slice; no loops; the known pair holds (73211009 diabetes mellitus is an
ancestor of 44054006 type 2 diabetes, not the reverse).

**Licence handling.**
- The UMLS files and everything built from them stay in `data/vocab/`, which is ignored by Git (`.gitignore`) and DVC
  (`.dvcignore`). Committed files hold codes and counts only.
- Docker images: `.dockerignore` excludes everything and lets back in only listed folders; `data/vocab` is not one of
  them, and `tests/test_dockerignore.py` checks the file.
- Tests use constructed UMLS fixtures (`tests/fixtures/umls/`). All tests passed with `data/vocab/` renamed
  (measured, 349 tests on 12 December 2026, `docs/status.md`).
- Decided exception: the `description` of the 5 parent rows added in the first round of `conditions_v2.csv` is the
  SNOMED CT preferred term (5 ordinary disease names), recorded in `docs/status.md`. The 93 later rows use Synthea's
  own text for Synthea codes and leave the description empty for parent codes.
- UMLS names of intermediate codes are never shown, so a path in a match reason is printed as codes.

## 3. The ancestors table: a child code satisfies a parent rule

`src/eligo/ancestors.py` writes, for every code in the slice, each of its ancestors and the number of "is a" steps
between them (local, `data/vocab/build/ancestors.csv`).

Counts (measured, `reports/ontology_audit.md`):
- 24,468 rows (code, ancestor, distance; each code is also its own ancestor at distance 0);
- longest chain to the top: 10 steps;
- 1,002 codes have more than one parent;
- 0 Synthea codes have 44054006 (type 2 diabetes) as an ancestor.

**How matching uses it.** `src/eligo/expand_mapping.py` turns each mapping row into the patient codes it covers:
- `expand = self`: only that code;
- `expand = children`: that code and every Synthea code below it, each with its shortest path.

The result, `mappings/conditions_v2_expanded.csv`, has 293 rows, with distances from 0 to 6 steps (measured).
`src/eligo/match.py` reads it through `patients.match_mapping` (setting). A match below the rule code names the
path, for example `found 254837009 (active), a kind of 363346000 (254837009 > 188361007 > 363346000)` (measured,
`reports/match_results.csv`): a patient with malignant neoplasm of breast meets a rule for "malignant disease".

**Independent check** (measured, `reports/ontology_rdf_check.json`): the slice was written as RDF and queried with
SPARQL (`rdfs:subClassOf*`, rdflib 7.6.0). SPARQL gives 24,468 code and ancestor pairs, the same as
`ancestors.csv`, with 0 differences. All 293 expanded rows have the rule code at or above the patient code, and
prediabetes 714628002 is not under 73211009. Distances are not checked this way; `ancestors.py` checks them.

## 4. Chroma candidate codes and the hand-checked mapping

**Candidates.** `src/eligo/candidates.py` embeds the slice's concept names with `all-MiniLM-L6-v2` into a local
Chroma index and returns up to 10 candidate codes for a rule term (settings, `params.yaml` `ontology.embedding_model`
and `candidates_k`). The index is local because it holds UMLS names. It only suggests: nothing it returns reaches
matching without a person. How often the right code is among the 10 is not in a committed report.

**Review sheets.** `src/eligo/mapping_review.py` (first round) and `src/eligo/wide_review.py` (wide sample) write
local sheets with the candidates, the number of Synthea codes at or below each candidate (0 means it can never
match), and the guards, for a person to fill in.

**The mapping** (measured, `mappings/conditions_v2.csv`): 112 rows for 107 terms, 40 with `expand = self` and 72 with
`expand = children`.
- First round: the 14 v1 rows unchanged, plus 5 parent rows: heart failure, diabetes, secondary forms of diabetes,
  malignant disease and heart disease (`docs/status.md`).
- Wide-sample round (#142, merged as #156): 93 rows for 92 of the 200 most frequent wide-sample condition terms. Each
  code is a Chroma candidate from the review sheet, suggested by Claude and approved by Preksha; the
  `compared_against` column names the sheet. "dialysis" was dropped, because trial rules mean chronic dialysis and
  the only Synthea code is acute renal failure on dialysis (`docs/status.md`).

**Checks on the mapping** (`tests/test_conditions_v2.py`, `src/eligo/expand_mapping.py`):
- the column format, and every `self` code is a code Synthea can generate;
- one `match_on` (active or ever) per term;
- type 2 diabetes terms map to 44054006 only, with `expand = self`;
- prediabetes 714628002 and history of myocardial infarction 399211009 are never mapped or expanded;
- expansion stops if a row reaches no Synthea code.

## 5. Effect on matching, before and after, 189 living patients

Both runs use the same rules, patients, labs and code; only the condition mapping differs: `conditions_v1.csv`
(before, exact codes) and `conditions_v2_expanded.csv` (after, the hierarchy). The "after" counts equal
`reports/match_summary.csv`. Measured, `reports/ontology_match_diff.json` (rerun 17 December 2026):

| 30-trial sample, 189 patients | Before | After |
|---|---|---|
| Condition terms with a mapping (of 42) | 11 | 15 |
| Rule outcomes pass / fail / unknown | 13,569 / 5,007 / 13,932 | 14,326 / 5,195 / 12,987 |
| Unknowns because the condition term is not mapped | 6,615 | 5,670 |
| Rollups excluded / possible_needs_info | 2,918 / 1,757 | 2,959 / 1,716 |
| Rollups possible_match / no_rules | 428 / 567 | 428 / 567 |

- 945 of 32,508 rule outcomes changed, all from unknown (757 to pass, 188 to fail); 704 more kept their outcome
  with a new reason.
- 41 patient-trial pairs moved from possible_needs_info to excluded, for 38 patients in NCT06180837, NCT07420023
  and NCT07911007.
- Type 2 diabetes terms: 0 changes.
- 188 rule outcomes are decided through the hierarchy (reason "a kind of"), 107 of them in the two inline-cohort
  trials (section 8) (measured, `reports/match_results.csv` and `docs/status.md`).

**Two examples where the hierarchy alone decides the result** (measured, `reports/ontology_match_diff.csv`; in each,
it is the pair's only failed rule in `reports/match_results.csv`):
- Patient 1dd852e2, NCT07420023 line 29, "Have a malignant disease": before, "term 'malignant disease' not mapped";
  after, found 254837009 (malignant neoplasm of breast), a kind of 363346000.
- Patient f32a088b, NCT06180837 line 11, "Clinically diagnosed diabetes": before, "term 'diabetes' not mapped";
  after, found 44054006 (type 2 diabetes), a kind of 73211009.

**Wide sample.** The wide rows raised mapped condition terms from 15 to 107 of 4,252 and mapped condition rules from
415 to 2,172 of 9,214 (measured, `reports/mapping_coverage_wide.csv` and `docs/status.md`). On 50 patients, before lab
matching, unknown rule outcomes fell from 965,954 to 878,104, and "term not mapped" from 439,950 to 352,100 (measured
on 16 December 2026, `docs/status.md`). The wide before and after was not measured again for 189 patients.

**Scale.** 112 reviewed rows cover 293 patient codes (measured, `mappings/conditions_v2_expanded.csv`). One row such
as "malignant disease" covers 19 cancer codes that would otherwise each need a hand-made row.

**What limits the effect on the 30-trial sample** (measured, `reports/match_results.csv`, 17 December 2026): of
12,987 unknown rule outcomes, 5,670 are condition terms with no mapping (27 of 42 terms, 30 rules), 4,650 lab rules,
1,344 pregnancy, 1,134 medications and 189 procedures. The hierarchy acts only on mapped condition terms. The 30-trial
sample is about type 2 diabetes, whose common conditions were already exact codes in v1, so its gain is small by
nature; the wide sample shows the larger gain.

## 6. Design choices and why

- **Only "is a" links.** "Is a" means "a kind of". Other link types such as "due to" would make, for example, a
  kidney complication count as type 2 diabetes. They are not followed (`reports/ontology_audit.md`).
- **A child satisfies its parent, never the reverse.** A patient coded only "diabetes" must not meet a rule that asks
  for "type 2 diabetes".
- **A person approves every mapping row; Chroma only suggests.** Matching must be explainable and repeatable, so no
  model output reaches matching unchecked.
- **Matching stays deterministic.** The hierarchy is precomputed into a file; `match.py` only looks codes up.
- **Seeds are codes, not trial terms.** The slice covers every trial and is rebuilt only for a new UMLS release or
  Synthea jar, not for the daily trial refresh.
- **Two mapping settings.** `patients.match_mapping` (the expanded file) is used for matching only;
  `patients.conditions_mapping` stays `conditions_v1.csv` for labels, patient summaries and the app's condition
  picker, so no new condition name is shown to a user.
- **Type 2 diabetes guard.** No Synthea code is below 44054006 in this release, but the guard stays, so a future
  release cannot change type 2 diabetes matching.
- **An independent check instead of an OWL reasoner or SHACL.** SPARQL over RDF recomputes the ancestors a second
  way. An OWL reasoner and SHACL would repeat that check and the mapping tests, so they were not built.
- **Retired codes stay exact-match only.** SNOMED history links (replaced by, same as) are not followed.

## 7. Problems met and fixes

- **Licensed content.** UMLS files may not be shared. Fix: `data/vocab/` stays local, tests use constructed fixtures,
  the Docker build cannot see the folder, and committed reports hold codes and counts only.
- **Matching changed after Part 3 was built,** so the before and after script drifted from `match.py`:
  - after the sex and pregnancy fix (#145), `match.py` reads each rule's line text; the diff script now loads rules
    the same way;
  - after lab matching (#116), `match.py` passes lab results; the diff script now passes the same labs to both runs,
    so its "after" equals `reports/match_summary.csv` again (17 December 2026).
- **Counting mistakes found and fixed in the report script:**
  - "unknown because the term is not mapped" also counted lab rules ("lab item '...' not mapped") after lab matching;
    it now counts condition rules only;
  - "condition terms with a mapping" counted every term in the mapping file (107 after the wide rows); it now counts
    only terms used by matchable rules (11 to 15), with the file total reported separately.
- **The wide rows also changed the test fixture.** NCT00052104 line 3 "dementia" became mapped, so two fixture pairs
  moved and the agent's recorded answers went stale. The fixture test was updated, and the agent was re-recorded once
  after the mapping rows (`docs/status.md`).
- **A wrong meaning caught in review.** "dialysis" pointed to acute renal failure on dialysis; the row was dropped.
- **A risky code guarded.** History of myocardial infarction (399211009) is a Synthea code; a guard stops expansion if
  it is ever pulled under "myocardial infarction".

## 8. Limits and what is not done

- 27 of 42 condition terms in the 30-trial rules have no mapping (measured, `reports/mapping_coverage.csv`). Adding
  rows changes matching, so the agent's recorded answers would need another re-record.
- Inline-cohort trials (NCT05651919, NCT07911007, NCT07702890): one group's rule is applied to every patient. 107 of
  the 188 hierarchy decisions come from NCT05651919 line 48 and NCT07911007 line 17. This is an extraction limit,
  not a hierarchy error.
- `match_on` (active or ever) is one value per term, not per rule.
- Broad parents match broadly by design: "malignant disease" covers 19 codes.
- "Not in record" counts as absent only because Synthea records are complete for what Synthea models; with real
  records it would be unknown.
- Five test-result terms (hepatitis B surface antigen, HIV antibody, hepatitis C antibody) map to the diagnosis:
  Synthea has no test results, and a hepatitis C antibody test stays positive after a cleared infection.
- The MeSH to SNOMED CT crosswalk sample (20 of 444 pairs) gives 16 same, 3 broader, 1 narrower, 0 wrong (0.80), but
  the verdicts were given by Claude and not reviewed by a person; it is not used in matching (measured,
  `reports/crosswalk_precision.json`). Do not cite 0.80 as measured precision until a person reviews it.
- Distances are checked by one method only (`ancestors.py`).
- The `living_patients` column of `mappings/synthea_condition_codes.csv` still counts the original 50 patients (153
  of the 333 codes occur there); it was not regenerated after the agent re-record.
- The wide-sample before and after was measured on 50 patients before lab matching, not on 189.
- Not done: rows for the remaining terms; hierarchies for other fields (LOINC classes for labs, RxNorm or ATC classes
  for medications), where most remaining unknowns sit.
