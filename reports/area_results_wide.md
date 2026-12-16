# Wide sample: results per disease area

Snapshot 20261201T0531Z; 9,918 trials (`reports/sample_wide.json`), 50 living Synthea patients; extraction prompt v1. Every number is measured by `src/eligo/area_results.py` from `reports/sample_wide.json`, `reports/sample_wide_areas.csv`, `data/flat/<snapshot>/mesh.parquet`, `reports/match_summary_wide.csv` and `reports/agreement_wide.csv`.

How to read it:

- A trial is in an area when one of its MeSH conditions or their ancestors is that area (the rule `src/eligo/sample_wide.py` used to draw the sample). A trial can sit in several areas, so the rows add up to more than the sample. "No MeSH term" holds the trials with no MeSH condition.
- trials reconciles with `in_final_sample` in `reports/sample_wide_areas.csv`: every area matches.
- rule lines: criteria lines that became matchable rules (`rule_lines` in `reports/match_summary_wide.csv`), summed over the area's trials.
- crosscheck: agree / (agree + boundary + disagree + llm_only), the LLM's age and sex rules against the registry fields, over rows where the LLM produced a rule (the definition in `src/eligo/crosscheck.py`).
- rollups: patient x trial pairs, each of the patients against each trial in the area.

**The 50 Synthea patients were generated for the diabetes sample** (`params.yaml` `patients`), so the rollups outside diabetes say little about how Eligo would screen patients of those areas. The comparison row at the end (Diabetes Mellitus, Type 2, a MeSH term, not an area) is the closest to what the patients were built for.

| area | trials | rule lines | crosscheck, all fields | crosscheck, sex | pairs | excluded | possible_needs_info | possible_match | no_rules |
|---|---|---|---|---|---|---|---|---|---|
| Neoplasms | 2,371 | 7,810 | 2,008/2,464 = 0.815 | 145/260 = 0.558 | 118,550 | 14,944 | 65,820 | 19,386 | 18,400 |
| Nervous System Diseases | 1,907 | 3,656 | 1,538/1,885 = 0.816 | 32/80 = 0.400 | 95,350 | 16,783 | 38,266 | 17,751 | 22,550 |
| Cardiovascular Diseases | 1,187 | 2,718 | 846/1,068 = 0.792 | 17/46 = 0.370 | 59,350 | 7,052 | 28,353 | 11,645 | 12,300 |
| Urogenital Diseases | 1,097 | 2,670 | 921/1,136 = 0.811 | 150/187 = 0.802 | 54,850 | 10,339 | 24,784 | 7,777 | 11,950 |
| Digestive System Diseases | 974 | 2,551 | 736/907 = 0.811 | 8/37 = 0.216 | 48,700 | 4,670 | 25,565 | 8,615 | 9,850 |
| Mental Disorders | 1,207 | 2,333 | 1,156/1,303 = 0.887 | 33/58 = 0.569 | 60,350 | 13,842 | 21,731 | 11,127 | 13,650 |
| Immune System Diseases | 1,029 | 3,383 | 852/1,062 = 0.802 | 15/58 = 0.259 | 51,450 | 8,225 | 27,507 | 7,218 | 8,500 |
| Respiratory Tract Diseases | 985 | 2,445 | 780/981 = 0.795 | 9/55 = 0.164 | 49,250 | 6,362 | 24,366 | 9,072 | 9,450 |
| Female Urogenital Diseases and Pregnancy Complications | 878 | 2,136 | 696/872 = 0.798 | 101/133 = 0.759 | 43,900 | 7,453 | 20,310 | 5,937 | 10,200 |
| Nutritional and Metabolic Diseases | 907 | 2,278 | 740/925 = 0.800 | 32/61 = 0.525 | 45,350 | 10,871 | 18,192 | 6,837 | 9,450 |
| Skin and Connective Tissue Diseases | 904 | 2,482 | 787/989 = 0.796 | 94/143 = 0.657 | 45,200 | 7,568 | 22,566 | 7,316 | 7,750 |
| Hemic and Lymphatic Diseases | 756 | 2,867 | 588/741 = 0.793 | 13/47 = 0.277 | 37,800 | 6,025 | 20,826 | 3,899 | 7,050 |
| Endocrine System Diseases | 770 | 2,188 | 643/797 = 0.807 | 39/70 = 0.557 | 38,500 | 7,674 | 18,572 | 5,754 | 6,500 |
| Congenital, Hereditary, and Neonatal Diseases and Abnormalities | 983 | 1,774 | 613/855 = 0.717 | 30/68 = 0.441 | 49,150 | 9,040 | 17,318 | 6,192 | 16,600 |
| Infections | 830 | 1,948 | 638/813 = 0.785 | 24/48 = 0.500 | 41,500 | 7,510 | 17,619 | 7,671 | 8,700 |
| Musculoskeletal Diseases | 831 | 1,603 | 681/825 = 0.826 | 19/44 = 0.432 | 41,550 | 7,787 | 17,314 | 6,799 | 9,650 |
| Eye Diseases | 661 | 1,364 | 452/562 = 0.804 | 4/20 = 0.200 | 33,050 | 5,123 | 14,943 | 5,034 | 7,950 |
| Stomatognathic Diseases | 684 | 1,586 | 591/700 = 0.844 | 6/25 = 0.240 | 34,200 | 5,415 | 16,725 | 5,810 | 6,250 |
| Otorhinolaryngologic Diseases | 613 | 1,358 | 517/628 = 0.823 | 2/21 = 0.095 | 30,650 | 4,785 | 13,440 | 5,725 | 6,700 |
| Wounds and Injuries | 735 | 1,265 | 621/763 = 0.814 | 20/45 = 0.444 | 36,750 | 6,681 | 13,781 | 7,688 | 8,600 |
| Chemically-Induced Disorders | 605 | 1,338 | 589/659 = 0.894 | 16/33 = 0.485 | 30,250 | 5,258 | 12,771 | 6,621 | 5,600 |
| Disorders of Environmental Origin | 4 | 8 | 5/6 = 0.833 | no LLM rule rows | 200 | 100 | 74 | 26 | 0 |
| Occupational Diseases | 55 | 64 | 31/34 = 0.912 | 2/2 = 1.000 | 2,750 | 243 | 618 | 789 | 1,100 |
| No MeSH term | 600 | 1,460 | 543/646 = 0.841 | 31/49 = 0.633 | 30,000 | 5,441 | 14,020 | 4,789 | 5,750 |
| Diabetes Mellitus, Type 2 (comparison) | 130 | 440 | 121/145 = 0.835 | 2/5 = 0.400 | 6,500 | 2,508 | 2,498 | 744 | 750 |
| All trials (each once) | 9,918 | 23,802 | 8,275/10,069 = 0.822 | 362/689 = 0.525 | 495,900 | 85,033 | 225,579 | 83,838 | 101,450 |

The last row is the whole sample, each trial counted once. Its crosscheck counts equal `reports/agreement_wide.md`, its rule lines equal the `rule` category in `reports/extract_stats_wide.json`, and its rollups are every row of `reports/match_summary_wide.csv`.
