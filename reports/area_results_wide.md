# Wide sample: results per disease area

Snapshot 20261201T0531Z; 9,918 trials (`reports/sample_wide.json`), 189 living Synthea patients; extraction prompt v1. Every number is measured by `src/eligo/area_results.py` from `reports/sample_wide.json`, `reports/sample_wide_areas.csv`, `data/flat/<snapshot>/mesh.parquet`, `reports/match_summary_wide.csv` and `reports/agreement_wide.csv`.

How to read it:

- A trial is in an area when one of its MeSH conditions or their ancestors is that area (the rule `src/eligo/sample_wide.py` used to draw the sample). A trial can sit in several areas, so the rows add up to more than the sample. "No MeSH term" holds the trials with no MeSH condition.
- trials reconciles with `in_final_sample` in `reports/sample_wide_areas.csv`: every area matches.
- rule lines: criteria lines that became matchable rules (`rule_lines` in `reports/match_summary_wide.csv`), summed over the area's trials.
- crosscheck: agree / (agree + boundary + disagree + llm_only), the LLM's age and sex rules against the registry fields, over rows where the LLM produced a rule (the definition in `src/eligo/crosscheck.py`).
- rollups: patient x trial pairs, each of the patients against each trial in the area.

**The 189 Synthea patients were generated for the diabetes sample** (`params.yaml` `patients`), so the rollups outside diabetes say little about how Eligo would screen patients of those areas. The comparison row at the end (Diabetes Mellitus, Type 2, a MeSH term, not an area) is the closest to what the patients were built for.

| area | trials | rule lines | crosscheck, all fields | crosscheck, sex | pairs | excluded | possible_needs_info | possible_match | no_rules |
|---|---|---|---|---|---|---|---|---|---|
| Neoplasms | 2,371 | 7,810 | 2,008/2,464 = 0.815 | 145/260 = 0.558 | 448,119 | 75,446 | 227,666 | 75,455 | 69,552 |
| Nervous System Diseases | 1,907 | 3,656 | 1,538/1,885 = 0.816 | 32/80 = 0.400 | 360,423 | 77,529 | 126,701 | 70,954 | 85,239 |
| Cardiovascular Diseases | 1,187 | 2,718 | 846/1,068 = 0.792 | 17/46 = 0.370 | 224,343 | 36,275 | 95,409 | 46,165 | 46,494 |
| Urogenital Diseases | 1,097 | 2,670 | 921/1,136 = 0.811 | 150/187 = 0.802 | 207,333 | 46,751 | 84,302 | 31,109 | 45,171 |
| Digestive System Diseases | 974 | 2,551 | 736/907 = 0.811 | 8/37 = 0.216 | 184,086 | 26,201 | 87,091 | 33,561 | 37,233 |
| Mental Disorders | 1,207 | 2,333 | 1,156/1,303 = 0.887 | 33/58 = 0.569 | 228,123 | 69,927 | 61,129 | 45,470 | 51,597 |
| Immune System Diseases | 1,029 | 3,383 | 852/1,062 = 0.802 | 15/58 = 0.259 | 194,481 | 45,716 | 88,961 | 27,674 | 32,130 |
| Respiratory Tract Diseases | 985 | 2,445 | 780/981 = 0.795 | 9/55 = 0.164 | 186,165 | 35,358 | 78,520 | 36,566 | 35,721 |
| Female Urogenital Diseases and Pregnancy Complications | 878 | 2,136 | 696/872 = 0.798 | 101/133 = 0.759 | 165,942 | 32,636 | 71,011 | 23,739 | 38,556 |
| Nutritional and Metabolic Diseases | 907 | 2,278 | 740/925 = 0.800 | 32/61 = 0.525 | 171,423 | 51,472 | 56,402 | 27,828 | 35,721 |
| Skin and Connective Tissue Diseases | 904 | 2,482 | 787/989 = 0.796 | 94/143 = 0.657 | 170,856 | 36,897 | 76,378 | 28,286 | 29,295 |
| Hemic and Lymphatic Diseases | 756 | 2,867 | 588/741 = 0.793 | 13/47 = 0.277 | 142,884 | 30,055 | 71,335 | 14,845 | 26,649 |
| Endocrine System Diseases | 770 | 2,188 | 643/797 = 0.807 | 39/70 = 0.557 | 145,530 | 36,279 | 61,902 | 22,779 | 24,570 |
| Congenital, Hereditary, and Neonatal Diseases and Abnormalities | 983 | 1,774 | 613/855 = 0.717 | 30/68 = 0.441 | 185,787 | 39,046 | 60,346 | 23,647 | 62,748 |
| Infections | 830 | 1,948 | 638/813 = 0.785 | 24/48 = 0.500 | 156,870 | 36,351 | 57,368 | 30,265 | 32,886 |
| Musculoskeletal Diseases | 831 | 1,603 | 681/825 = 0.826 | 19/44 = 0.432 | 157,059 | 35,469 | 57,820 | 27,293 | 36,477 |
| Eye Diseases | 661 | 1,364 | 452/562 = 0.804 | 4/20 = 0.200 | 124,929 | 22,101 | 52,785 | 19,992 | 30,051 |
| Stomatognathic Diseases | 684 | 1,586 | 591/700 = 0.844 | 6/25 = 0.240 | 129,276 | 25,093 | 59,454 | 21,104 | 23,625 |
| Otorhinolaryngologic Diseases | 613 | 1,358 | 517/628 = 0.823 | 2/21 = 0.095 | 115,857 | 21,332 | 47,410 | 21,789 | 25,326 |
| Wounds and Injuries | 735 | 1,265 | 621/763 = 0.814 | 20/45 = 0.444 | 138,915 | 31,569 | 44,256 | 30,582 | 32,508 |
| Chemically-Induced Disorders | 605 | 1,338 | 589/659 = 0.894 | 16/33 = 0.485 | 114,345 | 33,371 | 33,384 | 26,422 | 21,168 |
| Disorders of Environmental Origin | 4 | 8 | 5/6 = 0.833 | no LLM rule rows | 756 | 378 | 294 | 84 | 0 |
| Occupational Diseases | 55 | 64 | 31/34 = 0.912 | 2/2 = 1.000 | 10,395 | 1,214 | 1,737 | 3,286 | 4,158 |
| No MeSH term | 600 | 1,460 | 543/646 = 0.841 | 31/49 = 0.633 | 113,400 | 25,677 | 46,153 | 19,835 | 21,735 |
| Diabetes Mellitus, Type 2 (comparison) | 130 | 440 | 121/145 = 0.835 | 2/5 = 0.400 | 24,570 | 11,573 | 6,950 | 3,212 | 2,835 |
| All trials (each once) | 9,918 | 23,802 | 8,275/10,069 = 0.822 | 362/689 = 0.525 | 1,874,502 | 405,102 | 753,813 | 332,106 | 383,481 |

The last row is the whole sample, each trial counted once. Its crosscheck counts equal `reports/agreement_wide.md`, its rule lines equal the `rule` category in `reports/extract_stats_wide.json`, and its rollups are every row of `reports/match_summary_wide.csv`.
