# Ontology audit (Part 3)

Written by `python src/eligo/ontology_audit.py` from the local build summaries of `src/eligo/ontology.py` (step 3) and `src/eligo/ancestors.py` (step 4). Counts and codes only: the build files come from licensed UMLS content and stay in `data/vocab/build/` (ignored by Git and DVC). Descriptions below are Synthea's own (`mappings/synthea_condition_codes.csv`).

## Versions

| Item | Value |
|---|---|
| UMLS release | 2026AB (release date 20261009) |
| SNOMED CT | SNOMEDCT_US_2026_09_01 |
| MeSH | MSH2027_2026_09_18 |
| UMLS file SHA-256 checked during the build | yes |
| Synthea jar SHA-256 | `1f3db1eba5fc4bb0808e1eab7a863801ddf77887ab71705f142ea9092390c15f` |

## Counts

| Item | Count |
|---|---|
| Condition codes Synthea can generate (seeds) | 333 |
| ... of which at least one living patient has | 153 |
| Seeds not found in SNOMED CT | 0 |
| SNOMED CT codes in UMLS | 543259 |
| SNOMED CT active "is a" links in UMLS | 650757 |
| Suppressed (retired) "is a" rows skipped | 615420 |
| Slice concepts (seeds plus all ancestors) | 1670 |
| Slice "is a" links | 3090 |
| Slice concepts with a MeSH heading (same UMLS concept) | 430 |
| Ancestor rows (code, ancestor, distance; self included) | 24468 |
| Longest chain to the top ("is a" steps) | 10 |
| Slice codes with more than one parent | 1002 |
| Synthea codes with 44054006 (type 2 diabetes) as an ancestor | 0 |

## Checks

Each check stops the build and writes nothing if it fails.

| Check | Result |
|---|---|
| Every UMLS row has the expected number of fields | passed |
| UMLS file SHA-256 equals params.yaml | passed |
| Every "is a" row's atoms are found in MRCONSO | passed |
| Known pair: 73211009 is an ancestor of 44054006, not the reverse | passed |
| No link to a concept outside the slice | passed |
| No code is its own parent; no loops | passed |
| Known child: 44054006 reaches 73211009 and the top (138875005) | passed |

## Retired seed codes (exact match only)

These Synthea codes are inactive in the SNOMED CT release above, so they have no active parent. A patient with one of them matches only a rule mapped to that exact code. Decision A: kept as is and listed here; SNOMED history links (`replaced_by`, `same_as`) are not followed.

| Code | Synthea description | Living patients | Module(s) |
|---|---|---|---|
| 6525002 | Dependent drug abuse (disorder) | 8 | modules/opioid_addiction.json |
| 46177005 | End-stage renal disease (disorder) | 0 | modules/metabolic_syndrome/kidney_conditions.json |
| 62106007 | Concussion with no loss of consciousness (disorder) | 1 | modules/injuries.json |
| 274531002 | Abnormal findings diagnostic imaging heart+coronary circulat (finding) | 12 | modules/heart/cabg/cabg_referral.json |
| 698303004 | Awaiting transplantation of bone marrow (situation) | 1 | modules/bone_marrow_transplant.json |
| 698306007 | Awaiting transplantation of kidney (situation) | 0 | modules/kidney_transplant.json |

## Independent check (RDF and SPARQL)

From `reports/ontology_rdf_check.json` (`python src/eligo/ontology_rdf.py`, rdflib 7.6.0): the slice written as RDF (1670 classes, 3090 `rdfs:subClassOf` statements, codes only; the file stays local in `data/vocab/build/`) and queried with SPARQL (`rdfs:subClassOf*`) gives 24468 code and ancestor pairs; `ancestors.csv` has 24468. Pairs only in `ancestors.csv`: 0; only in SPARQL: 0. All 293 rows of the expanded mapping have the rule code at or above the patient code. Not checked this way: distances (SPARQL gives the set of ancestors, not the number of steps); ancestors.py checks them.

| Check | Result |
|---|---|
| RDF file has one subClassOf statement per slice link and one class per code | passed |
| SPARQL ancestors equal ancestors.csv for every code | passed |
| Every expanded mapping row: rule code at or above patient code | passed |
| Direction: no rule code below its patient code | passed |
| Synthea codes under 44054006: SPARQL equals ancestors.csv | passed |
| Prediabetes 714628002 not under 73211009 | passed |

## MeSH to SNOMED CT crosswalk (sample)

From `reports/crosswalk_precision.json` and `.csv` (`python src/eligo/crosswalk_sample.py`): SNOMED CT code and MeSH main heading in the same UMLS concept (CUI), from ontology.py. 444 such pairs in the slice; 20 chosen by ORDER BY md5(snomed_code || '|' || mesh_code), first 20. 16 of 20 pairs same, on a 20-pair sample (precision 0.8); broader 3, narrower 1, wrong 0. Who gave the verdicts: Verdicts by Claude (LLM), not reviewed by a person. Not used in matching: matching uses the person-approved rows of `mappings/conditions_v2.csv`.

## Effect on matching

From `reports/ontology_match_diff.json` and `.csv` (`python src/eligo/ontology_match_diff.py`): the same rules, patients and code, matched with `mappings/conditions_v1.csv` (before, exact codes) and `mappings/conditions_v2_expanded.csv` (after, the "is a" hierarchy). Matching uses the after mapping (`params.yaml` `patients.match_mapping`).

| Item | Before | After | Change |
|---|---|---|---|
| Condition terms with a mapping | 11 | 15 | +4 |
| Terms in the mapping file (any sample) | 11 | 107 | +96 |
| rollup excluded | 2918 | 2959 | +41 |
| rollup no_rules | 567 | 567 | +0 |
| rollup possible_match | 428 | 428 | +0 |
| rollup possible_needs_info | 1757 | 1716 | -41 |
| rule outcome fail | 5007 | 5195 | +188 |
| rule outcome pass | 13569 | 14326 | +757 |
| rule outcome unknown | 13932 | 12987 | -945 |
| rule outcome unknown because the condition term is not mapped | 6615 | 5670 | -945 |

945 of 32508 rule outcomes changed; another 704 kept their outcome with a new reason text. 41 of 5670 patient-trial rollups changed (possible_needs_info -> excluded: 41), for 38 patient(s) in NCT06180837, NCT07420023, NCT07911007.

| Term | Change | Rule outcomes |
|---|---|---|
| diabetes | unknown -> fail | 64 |
| diabetes | unknown -> pass | 314 |
| heart disease | unknown -> fail | 75 |
| heart disease | unknown -> pass | 114 |
| heart failure | reason only | 704 |
| malignant disease | unknown -> fail | 49 |
| malignant disease | unknown -> pass | 140 |
| secondary forms of diabetes | unknown -> pass | 189 |

Checks (the diff script stops and writes nothing if one fails): same rule outcomes and pairs: passed; only condition rules change: passed; only touched terms change: passed; type 2 diabetes terms changes: 0; no outcome becomes unknown: passed.

Inline-cohort trials (known limit): one group's rule is applied to every patient, so a change there can be right for the words of the rule but wrong for the trial. Keep these out of the demo.

| Trial | Why | Changed rule outcomes |
|---|---|---|
| NCT05651919 | two cohorts in one inclusion section: one requires type 2 diabetes, one excludes it | heart disease (line 48) unknown -> fail: 75; heart disease (line 48) unknown -> pass: 114 |
| NCT07911007 | three groups written as plain-text labels (line 3 LADA, line 9 T2D, line 14 healthy controls); line 17 "no previous diagnosis of any form of diabetes" is the healthy-control rule | diabetes (line 17) unknown -> fail: 32; diabetes (line 17) unknown -> pass: 157 |

## Type 2 diabetes guard

No Synthea code has 44054006 as an "is a" ancestor in this release; other link types (such as `due_to`) are not followed. The guard stays anyway, so a future release cannot change type 2 diabetes matching. The guard: type 2 diabetes terms map to 44054006 only, with `expand = self`, in `conditions_v2.csv`; 44054006 never has `expand = children`; prediabetes 714628002 is never mapped. Checked by `tests/test_conditions_v2.py`, `src/eligo/expand_mapping.py` and `tests/test_match_ontology.py`. In matching, type 2 diabetes terms had 0 changes (`reports/ontology_match_diff.json`).

## Governance and freshness

- Licence: UMLS and SNOMED CT files, and everything read from them, stay local in `data/vocab/` (ignored by Git and DVC). Committed files hold codes and counts only. Tests use constructed fixtures (`tests/fixtures/umls/`).
- Only SNOMED CT "is a" links are used. Other link types (`due_to`, `finding_site`, history links) are skipped.
- The slice is built from codes, not trial terms, so it covers every trial and does not change when trials are added. Rebuild it only when the UMLS release or the Synthea jar changes (UMLS has a new release twice a year); the daily trial refresh does not need it.
- To rebuild: `python src/eligo/ontology.py`, `python src/eligo/ancestors.py`, `python src/eligo/ontology_audit.py`. The UMLS file hashes in `params.yaml` must match.
