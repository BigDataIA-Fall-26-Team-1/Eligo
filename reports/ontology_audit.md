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

## Type 2 diabetes guard

No Synthea code has 44054006 as an "is a" ancestor in this release; other link types (such as `due_to`) are not followed. The guard stays anyway, so a future release cannot change type 2 diabetes matching. The guard (planned, step 7): type 2 diabetes rows in `conditions_v2.csv` use `expand = self` (this code only), checked by a test.

## Governance and freshness

- Licence: UMLS and SNOMED CT files, and everything read from them, stay local in `data/vocab/` (ignored by Git and DVC). Committed files hold codes and counts only. Tests use constructed fixtures (`tests/fixtures/umls/`).
- Only SNOMED CT "is a" links are used. Other link types (`due_to`, `finding_site`, history links) are skipped.
- The slice is built from codes, not trial terms, so it covers every trial and does not change when trials are added. Rebuild it only when the UMLS release or the Synthea jar changes (UMLS has a new release twice a year); the daily trial refresh does not need it.
- To rebuild: `python src/eligo/ontology.py`, `python src/eligo/ancestors.py`, `python src/eligo/ontology_audit.py`. The UMLS file hashes in `params.yaml` must match.
