# UMLS fixture (constructed)

Small constructed files in the real UMLS RRF layout, so the ontology tests run with no licensed files.

- `META/MRCONSO.RRF`, `META/MRREL.RRF`: codes and names only. The two diabetes rows use the real CUIs and
  atom ids seen in step 3.1 (C0011849, C0011860); every other CUI (C9000xxx) and atom id (A9000xxx) is made up.
  The "is a" links are simplified (for example Disease is the direct parent of Cerebrovascular accident) and
  are not a copy of SNOMED CT.
- Codes 999999001 and 999999002 are made up: one inactive seed, one concept outside the slice.
- `synthea_condition_codes.csv`, `conditions_mapping.csv`: the seed files used by `--fixture`; 888888888 is a
  made-up code that is not in the fixture MRCONSO (a missing seed).
- `terms.csv`: five condition terms for `src/eligo/candidates.py --fixture` (in place of
  `reports/mapping_coverage.csv`).
- `conditions_v2.csv`: three constructed mapping rows for `src/eligo/expand_mapping.py --fixture`.

Nothing here is copied from a UMLS release file.
