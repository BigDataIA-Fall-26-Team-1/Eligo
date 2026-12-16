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
| Neoplasms | 2,371 | 7,810 | 2,008/2,464 = 0.815 | 145/260 = 0.558 | 118,550 | 15,256 | 65,134 | 19,760 | 18,400 |
| Nervous System Diseases | 1,907 | 3,656 | 1,538/1,885 = 0.816 | 32/80 = 0.400 | 95,350 | 17,171 | 37,524 | 18,105 | 22,550 |
| Cardiovascular Diseases | 1,187 | 2,718 | 846/1,068 = 0.792 | 17/46 = 0.370 | 59,350 | 7,269 | 27,923 | 11,858 | 12,300 |
| Urogenital Diseases | 1,097 | 2,670 | 921/1,136 = 0.811 | 150/187 = 0.802 | 54,850 | 10,613 | 24,280 | 8,007 | 11,950 |
| Digestive System Diseases | 974 | 2,551 | 736/907 = 0.811 | 8/37 = 0.216 | 48,700 | 4,930 | 24,985 | 8,935 | 9,850 |
| Mental Disorders | 1,207 | 2,333 | 1,156/1,303 = 0.887 | 33/58 = 0.569 | 60,350 | 14,091 | 21,209 | 11,400 | 13,650 |
| Immune System Diseases | 1,029 | 3,383 | 852/1,062 = 0.802 | 15/58 = 0.259 | 51,450 | 8,655 | 26,936 | 7,359 | 8,500 |
| Respiratory Tract Diseases | 985 | 2,445 | 780/981 = 0.795 | 9/55 = 0.164 | 49,250 | 6,618 | 23,789 | 9,393 | 9,450 |
| Female Urogenital Diseases and Pregnancy Complications | 878 | 2,136 | 696/872 = 0.798 | 101/133 = 0.759 | 43,900 | 7,649 | 19,902 | 6,149 | 10,200 |
| Nutritional and Metabolic Diseases | 907 | 2,278 | 740/925 = 0.800 | 32/61 = 0.525 | 45,350 | 12,250 | 16,275 | 7,375 | 9,450 |
| Skin and Connective Tissue Diseases | 904 | 2,482 | 787/989 = 0.796 | 94/143 = 0.657 | 45,200 | 7,724 | 22,310 | 7,416 | 7,750 |
| Hemic and Lymphatic Diseases | 756 | 2,867 | 588/741 = 0.793 | 13/47 = 0.277 | 37,800 | 6,112 | 20,695 | 3,943 | 7,050 |
| Endocrine System Diseases | 770 | 2,188 | 643/797 = 0.807 | 39/70 = 0.557 | 38,500 | 8,300 | 17,671 | 6,029 | 6,500 |
| Congenital, Hereditary, and Neonatal Diseases and Abnormalities | 983 | 1,774 | 613/855 = 0.717 | 30/68 = 0.441 | 49,150 | 9,182 | 17,052 | 6,316 | 16,600 |
| Infections | 830 | 1,948 | 638/813 = 0.785 | 24/48 = 0.500 | 41,500 | 7,711 | 17,311 | 7,778 | 8,700 |
| Musculoskeletal Diseases | 831 | 1,603 | 681/825 = 0.826 | 19/44 = 0.432 | 41,550 | 7,981 | 16,761 | 7,158 | 9,650 |
| Eye Diseases | 661 | 1,364 | 452/562 = 0.804 | 4/20 = 0.200 | 33,050 | 5,191 | 14,842 | 5,067 | 7,950 |
| Stomatognathic Diseases | 684 | 1,586 | 591/700 = 0.844 | 6/25 = 0.240 | 34,200 | 5,443 | 16,620 | 5,887 | 6,250 |
| Otorhinolaryngologic Diseases | 613 | 1,358 | 517/628 = 0.823 | 2/21 = 0.095 | 30,650 | 4,831 | 13,197 | 5,922 | 6,700 |
| Wounds and Injuries | 735 | 1,265 | 621/763 = 0.814 | 20/45 = 0.444 | 36,750 | 6,798 | 13,450 | 7,902 | 8,600 |
| Chemically-Induced Disorders | 605 | 1,338 | 589/659 = 0.894 | 16/33 = 0.485 | 30,250 | 5,395 | 12,458 | 6,797 | 5,600 |
| Disorders of Environmental Origin | 4 | 8 | 5/6 = 0.833 | no LLM rule rows | 200 | 100 | 74 | 26 | 0 |
| Occupational Diseases | 55 | 64 | 31/34 = 0.912 | 2/2 = 1.000 | 2,750 | 256 | 605 | 789 | 1,100 |
| No MeSH term | 600 | 1,460 | 543/646 = 0.841 | 31/49 = 0.633 | 30,000 | 5,789 | 13,320 | 5,141 | 5,750 |
| Diabetes Mellitus, Type 2 (comparison) | 130 | 440 | 121/145 = 0.835 | 2/5 = 0.400 | 6,500 | 2,858 | 2,081 | 811 | 750 |
| All trials (each once) | 9,918 | 23,802 | 8,275/10,069 = 0.822 | 362/689 = 0.525 | 495,900 | 87,999 | 219,995 | 86,456 | 101,450 |

The last row is the whole sample, each trial counted once. Its crosscheck counts equal `reports/agreement_wide.md`, its rule lines equal the `rule` category in `reports/extract_stats_wide.json`, and its rollups are every row of `reports/match_summary_wide.csv`.
