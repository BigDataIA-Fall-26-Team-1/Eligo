# Sex disagreements: hand-check sheet (wide sample)

For a person to fill in. The two right-hand columns are empty on purpose; Claude did not judge these rows.

Source: the 327 sex `disagree` rows of `reports/agreement_wide.csv`, grouped into causes as in `reports/sex_disagreement_wide.md` (rules, sections and line texts from `data/rules_wide/20261201T0531Z/rules.parquet` and `data/flat/20261201T0531Z/criteria_lines.parquet`).

Selection rule (deterministic): 20 rows. Each cause (1, 2 (i), 2 (ii), 3) gets 2 rows; the other 12 are shared in proportion to the number of rows per cause, rounded down, and any row left over goes to the largest remainder. Within a cause, rows are taken in md5(nct_id) order, then nct_id. Result: 1. Cohort lines 3 of 34, 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword 3 of 32, 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) 11 of 246, 3. Other 3 of 15.

"LLM (after polarity)" is the sex the crosscheck reads from the LLM's rules: an exclusion rule `sex = female` reads as MALE. "section" and "line text" give every sex rule of the trial.

| # | cause | nct_id | registry | LLM (after polarity) | section | line text | who is right (registry / LLM / both partly) | note |
|---|---|---|---|---|---|---|---|---|
| 1 | 1. Cohort lines | NCT07012161 | FEMALE | FEMALE \| MALE | line 3: inclusion (female)<br>line 5: inclusion (female)<br>line 15: exclusion (female)<br>line 17: exclusion (female) | line 3: ".Women aged between 18-50 not currently pregnant, lactating, or planning to conceive during the study period."<br>line 5: "Women with a confirmed diagnosis of uterine fibroids (leiomyoma) through ultrasound."<br>line 15: "Women younger than 18 or older than 50 years."<br>line 17: "Women without a confirmed diagnosis of uterine fibroids (leiomyoma) through imaging." | | |
| 2 | 1. Cohort lines | NCT06899594 | ALL | FEMALE \| MALE | line 40: exclusion (male)<br>line 41: exclusion (female) | line 40: "For men: 13.8 - 17.2 g/dL"<br>line 41: "For women: 12.1 - 15.1 g/dL" | | |
| 3 | 1. Cohort lines | NCT05429138 | ALL | FEMALE \| MALE | line 5: inclusion (female)<br>line 5: inclusion (male) | line 5: "Female between 18 and 37 years old and male between 18 and 45 years old"<br>line 5: "Female between 18 and 37 years old and male between 18 and 45 years old" | | |
| 4 | 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword | NCT07766395 | ALL | FEMALE | line 3: inclusion (female) | line 3: "Be female." | | |
| 5 | 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword | NCT07264595 | ALL | MALE | line 28: exclusion (female) | line 28: "Women with positive blood human chorionic gonadotropin (hCG) at the pre-treatment visit" | | |
| 6 | 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword | NCT06885853 | ALL | MALE | line 3: inclusion (male) | line 3: "Men aged over 18 years" | | |
| 7 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT06159634 | ALL | MALE | line 13: exclusion (female) | line 13: "Patient is a pregnant woman." | | |
| 8 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT07633288 | ALL | FEMALE | line 8: inclusion (female) | line 8: "Females of childbearing potential with a negative pregnancy test at screening and baseline" | | |
| 9 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT05870163 | ALL | MALE | line 14: exclusion (female) | line 14: "Female patients who are pregnant or nursing," | | |
| 10 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT06769490 | ALL | MALE | line 24: exclusion (female) | line 24: "Female subjects who are pregnant or breast-feeding." | | |
| 11 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT06338995 | ALL | MALE | line 37: exclusion (female) | line 37: "Female participant who is pregnant, breastfeeding, or is planning to become pregnant, or to breastfeed during the study." | | |
| 12 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT07059650 | ALL | MALE | line 44: exclusion (female) | line 44: "Women who are pregnant or breastfeeding." | | |
| 13 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT07668323 | ALL | MALE | line 21: exclusion (female) | line 21: "Female patients who are pregnant, lactating, or have a positive pregnancy test at hospital admission." | | |
| 14 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT05293470 | ALL | MALE | line 16: exclusion (female) | line 16: "Female subjects who are pregnant and nursing (lactating)" | | |
| 15 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT06182657 | ALL | MALE | line 16: exclusion (female) | line 16: "Female patients who are pregnant" | | |
| 16 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT05672251 | ALL | MALE | line 96: exclusion (female) | line 96: "Females only: Pregnant or breastfeeding." | | |
| 17 | 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | NCT05364606 | ALL | MALE | line 14: exclusion (female) | line 14: "For female subjects, pregnancy;" | | |
| 18 | 3. Other | NCT04606914 | FEMALE | MALE | line 41: exclusion (female) | line 41: "Women who are pregnant or breastfeeding" | | |
| 19 | 3. Other | NCT03371641 | FEMALE | MALE | line 16: exclusion (female) | line 16: "Female under 18" | | |
| 20 | 3. Other | NCT07309692 | FEMALE | MALE | line 7: exclusion (female) | line 7: "• Women with postmenopausal bleeding." | | |
