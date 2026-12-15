# Wide sample: why sex agreement is 0.525

Source: the 327 sex rows with outcome `disagree` in `reports/agreement_wide.csv` (measured; snapshot 20261201T0531Z, extraction prompt v1). Each row is one trial. For each, the LLM's sex rules (line_category rule or low_confidence, as the crosscheck uses) come from `data/rules_wide/20261201T0531Z/rules.parquet`, and the full line text and section from `data/flat/20261201T0531Z/criteria_lines.parquet`. Every count below is measured from those files; the cause rules are mine and are written out so they can be repeated. The files were only read.

Sex agreement on the wide sample is 362 / 689 = 0.525 (measured, `reports/agreement_wide.md`): 362 agree and 327 disagree among the trials where the LLM wrote a sex rule. 8,600 trials have no sex limit on either side and 629 have a registry limit but no LLM rule; both are outside the rate.

## How the crosscheck reads a sex rule (polarity)

The LLM writes a sex rule as the sex the line names, in the line's section. The crosscheck turns it into the sex the trial admits (`SEX_RULE` in `src/eligo/crosscheck.py`): an inclusion "female" means FEMALE; an exclusion "female" means the trial excludes women, so MALE. A registry value of ALL with any LLM sex rule is a disagreement. So an exclusion line "Females who are pregnant" with a rule `sex = female` is read as "this trial is male only".

## Causes

Rules, applied in this order, so each row is counted once:

1. **Cohort lines:** after polarity, the LLM's sex rules for the trial imply both sexes.
2. **Registry ALL vs an LLM sex rule:** the registry says ALL and the LLM rules imply one sex. Split by the full text of the line(s):
   - (i) no subgroup keyword in the line;
   - (ii) a subgroup line: the line contains one of these word stems (case ignored): pregnan, lactat, breastfeed / breast feed / breast-feed, nursing, childbearing / child-bearing, contracep, menopaus.
3. **Other:** the registry gives one sex and the LLM rules imply the other.

| cause | trials | share of 327 |
|---|---|---|
| 1. Cohort lines: after polarity the LLM's sex rules imply both sexes | 34 | 10.4% |
| 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword | 32 | 9.8% |
| 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | 246 | 75.2% |
| 3. Other: the registry gives one sex, the LLM rules give the other | 15 | 4.6% |
| total | 327 | 100.0% |

Registry value against the LLM's sex after polarity (measured):

| registry vs LLM | trials |
|---|---|
| ALL vs MALE | 191 |
| ALL vs FEMALE | 87 |
| ALL vs FEMALE \| MALE | 19 |
| FEMALE vs FEMALE \| MALE | 14 |
| FEMALE vs MALE | 14 |
| MALE vs FEMALE | 1 |
| MALE vs FEMALE \| MALE | 1 |

The 327 trials hold 390 sex rules. By cause and section (measured):

| cause | inclusion rules | exclusion rules |
|---|---|---|
| 1. Cohort lines | 56 | 33 |
| 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword | 24 | 8 |
| 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list) | 79 | 173 |
| 3. Other | 0 | 17 |

What the split shows (a reading of the line texts, not a judgment of each trial):

- **2 (ii), 246 trials (75% of the disagreements).** 173 of their 252 sex rules are on exclusion lines about pregnant, breastfeeding or nursing women ("Females who are pregnant or breastfeeding"): the line excludes a subgroup of women, but the rule `sex = female` on an exclusion line excludes all women. The other 79 are on inclusion lines that set a condition for women who join ("If female, is not pregnant or breastfeeding ...", "Female patients of childbearing potential must have negative pregnancy test ..."), which the rule turns into "women only". In both, the rule is stricter than the line; the line is not stricter than the registry. Pregnancy itself is a separate field that matching leaves unknown.
- **2 (i), 32 trials.** These are the candidates for real "text stricter than registry" cases: lines such as "Male sex", "Male participants only", "Be female." or "Female sex and age 18 years or older." under a registry value of ALL. The keyword rule does not catch every subgroup, so this group also holds subgroup lines without a keyword ("Males with hypogonadism", "CK levels > 3 x ULN in women over 70 years", "Women with positive blood human chorionic gonadotropin (hCG) ...") and header lines ("Female patient must:"). All of them are listed below.
- **1, 34 trials.** Two kinds, 17 each (measured): rules that name both sexes, from lines giving per-sex values or arms ("For men: 13.8 - 17.2 g/dL" and "For women: 12.1 - 15.1 g/dL"; "Female between 18 and 37 years old and male between 18 and 45 years old"), and rules that name one sex on both inclusion and exclusion lines ("Women aged between 18-50 ..." and "Women younger than 18 or older than 50 years."), where polarity reads the exclusion as the other sex. One sex rule per line cannot express either.
- **3, 15 trials.** The registry gives one sex, and every sex rule here is on an exclusion line. In 13 trials the line excludes a subgroup of the trial's own sex ("Women who are pregnant or breastfeeding", "Women with untreated hyperparathyroidism." in FEMALE trials), which polarity turns into the other sex. In 2 the line excludes the other sex but the rule names the trial's own sex ("Males will be excluded (hyperandrogenism is unique to females)" and "Not female", both with rule value female).

## Examples

The first 3 trials of each cause in md5(nct_id) order (the order `src/eligo/sample_wide.py` uses).

### 1. Cohort lines: after polarity the LLM's sex rules imply both sexes

| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |
|---|---|---|---|
| NCT07012161 | FEMALE | FEMALE \| MALE | line 3 (inclusion, rule says female): ".Women aged between 18-50 not currently pregnant, lactating, or planning to conceive during the study period."<br>line 5 (inclusion, rule says female): "Women with a confirmed diagnosis of uterine fibroids (leiomyoma) through ultrasound."<br>line 15 (exclusion, rule says female): "Women younger than 18 or older than 50 years."<br>line 17 (exclusion, rule says female): "Women without a confirmed diagnosis of uterine fibroids (leiomyoma) through imaging." |
| NCT06899594 | ALL | FEMALE \| MALE | line 40 (exclusion, rule says male): "For men: 13.8 - 17.2 g/dL"<br>line 41 (exclusion, rule says female): "For women: 12.1 - 15.1 g/dL" |
| NCT05429138 | ALL | FEMALE \| MALE | line 5 (inclusion, rule says female): "Female between 18 and 37 years old and male between 18 and 45 years old"<br>line 5 (inclusion, rule says male): "Female between 18 and 37 years old and male between 18 and 45 years old" |

### 2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword

| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |
|---|---|---|---|
| NCT07766395 | ALL | FEMALE | line 3 (inclusion, rule says female): "Be female." |
| NCT07264595 | ALL | MALE | line 28 (exclusion, rule says female): "Women with positive blood human chorionic gonadotropin (hCG) at the pre-treatment visit" |
| NCT06885853 | ALL | MALE | line 3 (inclusion, rule says male): "Men aged over 18 years" |

### 2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list)

| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |
|---|---|---|---|
| NCT06159634 | ALL | MALE | line 13 (exclusion, rule says female): "Patient is a pregnant woman." |
| NCT07633288 | ALL | FEMALE | line 8 (inclusion, rule says female): "Females of childbearing potential with a negative pregnancy test at screening and baseline" |
| NCT05870163 | ALL | MALE | line 14 (exclusion, rule says female): "Female patients who are pregnant or nursing," |

### 3. Other: the registry gives one sex, the LLM rules give the other

| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |
|---|---|---|---|
| NCT04606914 | FEMALE | MALE | line 41 (exclusion, rule says female): "Women who are pregnant or breastfeeding" |
| NCT03371641 | FEMALE | MALE | line 16 (exclusion, rule says female): "Female under 18" |
| NCT07309692 | FEMALE | MALE | line 7 (exclusion, rule says female): "• Women with postmenopausal bleeding." |

## Every trial of cause 2 (i)

All 32 trials, in md5(nct_id) order.

| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |
|---|---|---|---|
| NCT07766395 | ALL | FEMALE | line 3 (inclusion, rule says female): "Be female." |
| NCT07264595 | ALL | MALE | line 28 (exclusion, rule says female): "Women with positive blood human chorionic gonadotropin (hCG) at the pre-treatment visit" |
| NCT06885853 | ALL | MALE | line 3 (inclusion, rule says male): "Men aged over 18 years" |
| NCT07485530 | ALL | MALE | line 5 (inclusion, rule says male): "male pitchers aged between 18 and 35 years" |
| NCT07101926 | ALL | MALE | line 3 (inclusion, rule says male): "- Male Patient" |
| NCT07702890 | ALL | MALE | line 13 (inclusion, rule says male): "Male participants, aged between 18-55 years" |
| NCT06880224 | ALL | MALE | line 6 (inclusion, rule says male): "Male birth sex of any current gender identity" |
| NCT03659708 | ALL | MALE | line 10 (exclusion, rule says female): "women with obstetrical complications only, with no history of VTE (pre-eclampsia, HELLP[ Hemolysis, Elevated Liver enzymes, Low Platelet count],intra-uterine growth retardation, miscarriage, etc)," |
| NCT07810270 | ALL | FEMALE | line 3 (inclusion, rule says female): "Female sex and age 18 years or older." |
| NCT04356209 | ALL | MALE | line 22 (exclusion, rule says female): "CK levels > 3 x ULN in women over 70 years" |
| NCT04546399 | ALL | MALE | line 34 (inclusion, rule says male): "13 to < 16 years: 1.5 (male), 1.4 (female)" |
| NCT07578584 | ALL | MALE | line 34 (inclusion, rule says male): "Male aged 18-55 years (both inclusive) at screening." |
| NCT06652438 | ALL | FEMALE | line 30 (inclusion, rule says female): "Female patient must:" |
| NCT06155708 | ALL | FEMALE | line 3 (inclusion, rule says female): "All female participants will report female sex assigned at birth" |
| NCT07810205 | ALL | FEMALE | line 3 (inclusion, rule says female): "Female sex and age 18 years or older." |
| NCT07642752 | ALL | MALE | line 4 (inclusion, rule says male): "Male participants only" |
| NCT02432625 | ALL | FEMALE | line 43 (exclusion, rule says male): "Males" |
| NCT07187531 | ALL | FEMALE | line 15 (inclusion, rule says female): "Female participants:" |
| NCT06244472 | ALL | MALE | line 27 (inclusion, rule says male): "Male aged from 18 to 40" |
| NCT07908979 | ALL | MALE | line 4 (inclusion, rule says male): "Urothelial carcinoma of the prostatic urethra in men is allowed" |
| NCT06561451 | ALL | FEMALE | line 3 (inclusion, rule says female): "Age of women 20-37 years at the time of ovarian stimulation for ICSI" |
| NCT02703220 | ALL | FEMALE | line 10 (exclusion, rule says male): "Males with hypogonadism" |
| NCT06791343 | ALL | MALE | line 10 (exclusion, rule says female): "Women under 18 or over 45 years old." |
| NCT07123727 | ALL | MALE | line 14 (inclusion, rule says male): "For male participants," |
| NCT05962437 | ALL | FEMALE | line 20 (exclusion, rule says male): "Male sex" |
| NCT07527221 | ALL | FEMALE | line 15 (inclusion, rule says female): "Female volunteers:" |
| NCT06453447 | ALL | FEMALE | line 11 (inclusion, rule says female): "Patient identifies as female;" |
| NCT06280807 | ALL | FEMALE | line 43 (inclusion, rule says female): "Female, referring to sex assigned at birth (cis gender)" |
| NCT05437575 | ALL | MALE | line 11 (exclusion, rule says female): "Females <50 years of age" |
| NCT07859787 | ALL | MALE | line 6 (inclusion, rule says male): "Males with suspected Delayed Puberty (DP), defined by testicular volume <4 mL by 14 years of age." |
| NCT06545721 | ALL | FEMALE | line 3 (inclusion, rule says female): "Women aged 18-45 years in the reproductive period;" |
| NCT07925021 | ALL | FEMALE | line 3 (inclusion, rule says female): "Female participants aged ≥ 18 years (as of the date of signed informed consent)." |

## Effect on matching (cause 2 (ii))

Matching reads the LLM's sex rules, not the registry sex field (`_sex` in `src/eligo/match.py`; only line_category rule is matched). The 246 trials of cause 2 (ii), against the 50 living Synthea patients:

Before #145 (measured 15 December 2026 from `reports/match_results_wide.csv`, before the change):

- 199 of the trials had a sex rule that matching uses (line_category rule); the others have only low_confidence sex rules, which matching does not use (`data/rules_wide/.../rules.parquet`).
- 4,862 of their 12,250 patient x trial pairs had a failed sex rule.
- In 4,158 pairs the sex rule was the only failed rule, so the sex rule alone made the rollup excluded.

Since #145, a sex rule whose whole criteria line matches the keyword list above is unknown, with a reason that asks for the rule to be reviewed (`SUBGROUP_RE` in `src/eligo/match.py`, the same list this report uses). Now (measured from `reports/match_results_wide.csv` after the change):

- 199 of the trials have a sex rule that matching uses.
- Sex rule outcomes in these trials: pass 24, fail 26, unknown 10,150.
- 26 of their 12,250 pairs have a failed sex rule; in 21 the sex rule is the only failed rule.

## Cost of the conservative rule

The keyword rule makes every matched sex rule unknown, including real single-sex criteria ("Postmenopausal women aged ≥ 50", NCT07160504 line 3, an inclusion line). All 238 sex rules with line_category rule in the wide sample whose line matches the keyword list, in 232 trials (measured, `data/rules_wide/20261201T0531Z/rules.parquet`, `criteria_lines.parquet` and the registry `sex` in `trials.parquet`). "Registry agrees" counts rules whose sex after polarity equals the registry's single sex: real single-sex criteria that are now unknown instead of decided. That column is the cost. The rest are subgroup lines, where unknown is the intended result. The column can undercount: a real single-sex line in a trial whose registry says ALL is not counted. Keyword is the first keyword in the line.

| keyword | section | sex rules made unknown | registry agrees (cost) |
|---|---|---|---|
| pregnan | exclusion | 159 | 0 |
| pregnan | inclusion | 43 | 8 |
| lactat | exclusion | 1 | 0 |
| breastfeed | exclusion | 5 | 0 |
| breastfeed | inclusion | 1 | 0 |
| childbearing | exclusion | 2 | 0 |
| childbearing | inclusion | 8 | 0 |
| contracep | inclusion | 1 | 0 |
| menopaus | exclusion | 1 | 0 |
| menopaus | inclusion | 17 | 13 |
| total | | 238 | 21 |

Whether each sex rule in the 327 disagreements is right or wrong is for the hand check.

## What this does not say

- Which side is right for each trial. That needs a person to read the trial; 20 trials are set out for that in `reports/sex_disagreement_check.md`.
