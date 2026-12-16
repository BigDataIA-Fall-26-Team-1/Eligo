# Pregnancy rules in the two fail directions for a man (wide sample)

First-pass verdicts by AI-assisted reading on 15 December 2026 (not human labels); spot check by Pradyumna on 16 December 2026: 10 of 10 agreed (10 rows marked below)

Why this exists: issue #145 Fix 2 first decided pregnancy rules for a male patient in all four directions. These are the two directions that would fail him (inclusion `present`, exclusion `absent`). Each line was read to decide whether the rule is encoded right: a right rule requires pregnancy (inclusion present) or excludes non-pregnant people (exclusion absent). Because 58 of 133 are wrong, `src/eligo/match.py` now leaves these two directions unknown for a man and decides only the two pass directions.

Source: `data/rules_wide/20261201T0531Z/rules.parquet`, `data/flat/20261201T0531Z/criteria_lines.parquet` (line text is `clean_text`; heading is the `raw_text` of the nearest earlier `heading` line) and `data/flat/20261201T0531Z/trials.parquet` (registry sex).

## Selection query

```sql
SELECT r.nct_id, r.line_no, r.section, r.op, c.clean_text AS line_text, t.sex AS registry_sex
FROM 'data/rules_wide/20261201T0531Z/rules.parquet' r
JOIN 'data/flat/20261201T0531Z/criteria_lines.parquet' c USING (nct_id, line_no)
JOIN 'data/flat/20261201T0531Z/trials.parquet' t USING (nct_id)
WHERE r.field = 'pregnancy' AND r.line_category = 'rule'
  AND ((r.section = 'inclusion' AND r.op = 'present') OR (r.section = 'exclusion' AND r.op = 'absent'))
ORDER BY r.section, r.op, md5(r.nct_id || ':' || r.line_no), r.nct_id, r.line_no
```

## Counts (measured; verdicts by reading)

| Direction | Rules | Right | Wrong | Judgement calls |
|---|---|---|---|---|
| exclusion, absent | 32 | 4 | 28 | 2 |
| inclusion, present | 101 | 71 | 30 | 14 |
| Total | 133 | 75 | 58 | 16 |

Judgement calls (marked **yes** in the table): rows where the line does not settle the verdict on its own, for example a line that accepts pregnancy or another state (postpartum, breastfeeding, another group), or a line whose section is decided from its neighbours.

## Spot check
10 rows for Pradyumna, chosen by `md5(nct_id || ':' || line_no)`: the first 5 with verdict wrong and the first 5 with verdict right in that order. They are marked **yes** in the Spot check column. Checked by Pradyumna on 16 December 2026 by reading each line and its neighbouring lines in `criteria_lines`.


| # | nct_id | line | Verdict | md5 | Pradyumna |
|---|---|---|---|---|---|
| 34 | NCT06676826 | 12 | wrong | `0b5e5cd5f26217c002aa1e82b05a578a` | agree: "Exclusion Criteria" is joined to the end of line 9, so the heading was missed and lines 10 to 15 are exclusions filed as inclusion |
| 1 | NCT06570824 | 18 | wrong | `10da0b7d3112ab3ed6a55fbb039023b6` | agree: "must not be pregnant" stored as exclusion/absent would fail every man |
| 37 | NCT07203391 | 10 | wrong | `124ef81760eacc3abceb91dec805e859` | agree: the line says pregnant or lactating women are prohibited, so it is an exclusion |
| 39 | NCT06737549 | 9 | wrong | `1616c09c5cc9252def9fce5dc9dfc43f` | agree, judgement call: it is in the inclusion list in the source, but the trial enrols men and women aged 18 to 80, so requiring pregnancy makes no sense; likely misplaced by the sponsor |
| 2 | NCT05481658 | 22 | wrong | `1c532e16419397673e7245957bb88d45` | agree: same pattern as row 1 |
| 33 | NCT07422181 | 3 | right | `04553d557b67fddaf3e2dd4581626e0e` | agree: the line requires pregnancy |
| 35 | NCT06777771 | 6 | right | `0d57cfb4201e126ee210678e2c06a029` | agree: the line requires pregnancy at 11 to 22 weeks |
| 36 | NCT07569783 | 3 | right | `0f1d4d612d6708fcc3c3def892620dc1` | agree: a full-term pregnancy study; registry sex ALL is loose, the rule is fine |
| 38 | NCT04252066 | 5 | right | `12628c278daa265e9b15efe31b9507cc` | agree: line 3 limits the trial to female patients and line 5 requires pregnancy or breastfeeding, so a man fails correctly |
| 40 | NCT03281798 | 3 | right | `1ac360e73e5df6b3065151666471fe88` | agree: the line requires pregnancy |

Result: 10 of 10 agreed (1 judgement call, row 39).

Neighbouring lines were read with this query (rows 34, 39 and 38):

```sql
SELECT line_no, section, kind, clean_text
FROM 'data/flat/20261201T0531Z/criteria_lines.parquet'
WHERE nct_id = 'NCT06676826' AND line_no BETWEEN 7 AND 15  -- row 34
ORDER BY line_no;
-- same query for NCT06737549 lines 4 to 12 (row 39) and NCT04252066 lines 1 to 8 (row 38)
```

Finding from row 34: a heading joined to the end of a criterion line (NCT06676826, line 9) is not detected by the flattener, so the lines after it keep the earlier section. How many trials have this pattern is not measured.

## All 133 rules

| # | nct_id | line | section | op | registry sex | heading | line text | verdict | reason | judgement call | spot check | Pradyumna |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | NCT06570824 | 18 | exclusion | absent | ALL | Exclusion Criteria: | Female participants of childbearing age must not be pregnant and that they must use contraception during the trial. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  | **yes** |  |
| 2 | NCT05481658 | 22 | exclusion | absent | ALL | Exclusion Criteria: | Subjects must not be pregnant or nursing due to the potential for congenital abnormalities and the potential of this regimen to harm nursing infants. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  | **yes** |  |
| 3 | NCT06520579 | 13 | exclusion | absent | ALL | Exclusion Criteria: | Pregnancy. Female subjects must confirm they are not pregnant before enrolling in the study. | wrong | "Pregnancy." item that excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 4 | NCT02795052 | 17 | exclusion | absent | ALL | Exclusion Criteria: | Women of childbearing age must not be pregnant at the time of treatment and should refrain from becoming pregnant for 3 months post treatment. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 5 | NCT07061288 | 14 | exclusion | absent | ALL | Exclusion Criteria | Female participants must not be pregnant or breastfeeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 6 | NCT06584591 | 19 | exclusion | absent | ALL | Exclusion Criteria: | Not being pregnant or thinking of becoming pregnant during the study period. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 7 | NCT06912087 | 29 | exclusion | absent | ALL | Exclusion Criteria: | Pregnancy or breastfeeding: Women must not be pregnant or breastfeeding at screening. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 8 | NCT05770375 | 17 | exclusion | absent | ALL | Exclusion Criteria: | no women who are pregnant or think that they might be pregnant, based on self-report and urine test | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 9 | NCT07644221 | 11 | exclusion | absent | ALL | Exclusion Criteria: | If the subject is female of child-bearing potential, subject must not be pregnant. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 10 | NCT05763537 | 10 | exclusion | absent | FEMALE | Exclusion Criteria: | Not currently pregnant | right | Pregnancy-only trial (inclusion L4 requires current pregnancy); the line excludes non-pregnant people |  |  |  |
| 11 | NCT03260400 | 20 | exclusion | absent | ALL | Exclusion Criteria: | Participants cannot be pregnant. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 12 | NCT03858205 | 15 | exclusion | absent | ALL | Exclusion Criteria: | Patients must not be pregnant | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 13 | NCT06303869 | 15 | exclusion | absent | ALL | Exclusion Criteria: | Female participants of child-bearing age must not be pregnant, planning to become pregnant for the next 9 months, or breast feeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 14 | NCT04687631 | 19 | exclusion | absent | ALL | Exclusion Criteria: | Pregnancy (no pregnancy confirmed by serum / urine β - hCG) or breastfeeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 15 | NCT05561387 | 67 | exclusion | absent | ALL | Exclusion Criteria: | Participants must not be pregnant or nursing. Individuals who are of reproductive potential must have agreed to use an effective contraceptive method with details provided as a part of the consent process. A person who has had menses at any time in the preceding 24 consecutive months or who has semen likely to contain sperm is considered to be of "reproductive potential." In addition to routine contraceptive methods, "effective contraception" also includes refraining from sexual activity that might result in pregnancy and surgery intended to prevent pregnancy (or with a side-effect of pregnancy prevention) including hysterectomy, bilateral oophorectomy, bilateral tubal ligation/occlusion, and vasectomy with testing showing no sperm in the semen. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 16 | NCT07151248 | 15 | exclusion | absent | ALL | Exclusion Criteria: | Subjects must not be currently pregnant since effects of fMRI and electrical current on the developing fetus are not well-known. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 17 | NCT06526793 | 26 | exclusion | absent | ALL | 2. Key Exclusion Criteria: | If female, participant must not be pregnant or breastfeeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 18 | NCT05838404 | 9 | exclusion | absent | FEMALE | Exclusion Criteria: | Not pregnant | right | Pregnancy-only trial (inclusion L3 requires pregnancy); the line excludes non-pregnant people |  |  |  |
| 19 | NCT07223333 | 42 | exclusion | absent | ALL | Exclusion Criteria: | Female subjects must have a negative serum pregnancy test result at the Screening Visit and a negative urine pregnancy test at the pre-dose Check-In (Day -1) (priorto the first dose of study drug) and must not be pregnant, lactating, or planning a pregnancy from the Screening Visit to 90 days after the last dose of study drug; | wrong | Line excludes pregnant people (the neighbouring lines are inclusion items under the exclusion heading); either way a man must not fail |  |  |  |
| 20 | NCT07588568 | 76 | exclusion | absent | ALL | Exclusion Criteria: | 8.1. Participants must not have a positive serum pregnancy test (blood test) at the Screening Visit and must have a negative urine pregnancy test at the Enrollment visit prior to the first dose of study drug. | wrong | Nested under "Participants of child-bearing potential who do not meet the following:"; the double negative still excludes pregnant people, not non-pregnant ones | **yes** |  |  |
| 21 | NCT00001406 | 23 | exclusion | absent | ALL | EXCLUSION CRITERIA: | Females must not be pregnant | wrong | Under "Relatives only:"; excludes pregnant relatives, not non-pregnant people |  |  |  |
| 22 | NCT04770116 | 25 | exclusion | absent | ALL | Exclusion Criteria: | Girls: No pregnancy or breast feeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 23 | NCT07322042 | 14 | exclusion | absent | FEMALE | Exclusion Criteria: | Not currently pregnant or more than 1 year postpartum | right | Pregnant-or-postpartum trial (inclusion L5); the line excludes people neither pregnant nor within 1 year postpartum, which includes every man | **yes** |  |  |
| 24 | NCT04844606 | 14 | exclusion | absent | ALL | Exclusion Criteria: | Participants must not be pregnant or breastfeeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 25 | NCT06830239 | 13 | exclusion | absent | ALL | Exclusion Criteria: | not pregnant and using effective contraception if applicable | wrong | Inclusion-style requirement (not pregnant, using contraception) under the exclusion heading; excludes pregnant people |  |  |  |
| 26 | NCT07284290 | 69 | exclusion | absent | ALL | Exclusion Criteria: | Participants must not be pregnant, planning to become pregnant, or father a child for the duration of the study | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 27 | NCT07284290 | 29 | exclusion | absent | ALL | Exclusion Criteria: | Participants must not be pregnant, planning to become pregnant, or father a child for the duration of the study | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 28 | NCT04732065 | 43 | exclusion | absent | ALL | Exclusion Criteria: | Female participants of childbearing potential must not be pregnant or breast-feeding. Female participants of childbearing potential must have a negative serum or urine pregnancy test prior to the start of therapy. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 29 | NCT07485322 | 11 | exclusion | absent | ALL | Exclusion Criteria: | For women of childbearing potential, not pregnant. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 30 | NCT07795749 | 20 | exclusion | absent | ALL | Exclusion Criteria: | Patients must not be pregnant or nursing due to the potential for congenital abnormalities and the potential of this regimen to harm nursing infants. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 31 | NCT07084649 | 22 | exclusion | absent | ALL | Exclusion Criteria: | Female participants must not be pregnant or breastfeeding. | wrong | Line excludes pregnant people; the literal `absent` under an exclusion heading reads as "exclude non-pregnant people", which would fail every man |  |  |  |
| 32 | NCT07530406 | 16 | exclusion | absent | FEMALE | Exclusion Criteria: | Non pregnant women age ≥18 years | right | Pregnancy-only trial (inclusion L6 requires pregnancy); the line excludes non-pregnant people |  |  |  |
| 33 | NCT07422181 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant patient at a minimum age of 18 years | right | Line requires pregnancy |  | **yes** |  |
| 34 | NCT06676826 | 12 | inclusion | present | ALL | Inclusion Criteria | Pregnant or lactating | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  | **yes** |  |
| 35 | NCT06777771 | 6 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women whose gestational week is 11-22 weeks | right | Line requires pregnancy |  | **yes** |  |
| 36 | NCT07569783 | 3 | inclusion | present | ALL | Inclusion Criteria: | Age 18-40 years, gestational age 37-41 weeks, singleton full-term pregnancy; | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  | **yes** |  |
| 37 | NCT07203391 | 10 | inclusion | present | ALL | Inclusion Criteria: | Pregnant or lactating women are prohibited from enrolling on this program. | wrong | "prohibited from enrolling": an exclusion under the inclusion heading |  | **yes** |  |
| 38 | NCT04252066 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Patients with Fabry disease who are pregnant and/or breastfeeding, whether or not they are exposed to migalastat | right | Line requires pregnancy or breastfeeding; a man meets neither, so a fail is right for him | **yes** | **yes** |  |
| 39 | NCT06737549 | 9 | inclusion | present | ALL | Inclusion Criteria: | Women who are lactating, pregnant or intending to get pregnant; | wrong | Reads as an exclusion item (lactating, pregnant or intending to get pregnant) in a trial open to all sexes | **yes** | **yes** |  |
| 40 | NCT03281798 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women | right | Line requires pregnancy |  | **yes** |  |
| 41 | NCT07918872 | 8 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women with intact membranes upon hospital admission (no observed amniotic fluid leakage). | right | Line requires pregnancy |  |  |  |
| 42 | NCT07282171 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant participants aged 18 to 45 years of age | right | Line requires pregnancy |  |  |  |
| 43 | NCT06776991 | 19 | inclusion | present | ALL | Inclusion Criteria: | Pregnant or planning to become pregnant for next 6 months. | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 44 | NCT06883344 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant at ≥ 34 weeks | right | Line requires pregnancy |  |  |  |
| 45 | NCT06251258 | 21 | inclusion | present | ALL | Inclusion criteria: | Pregnancy or breast-feeding | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 46 | NCT06536049 | 29 | inclusion | present | ALL | Inclusion Criteria: | Women of childbearing potential must have a negative serum (beta-human chorionic gonadotropin [β-hCG]) or urine pregnancy test at Screening. Women who are pregnant or breastfeeding are ineligible for this study | wrong | "ineligible for this study": an exclusion under the inclusion heading |  |  |  |
| 47 | NCT07520201 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | pregnant women with placenta accreta spectrum | right | Line requires pregnancy |  |  |  |
| 48 | NCT07054177 | 11 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancy (no multiple gestation) | right | Line requires pregnancy |  |  |  |
| 49 | NCT07017699 | 19 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant during the enrollment period | right | Line requires pregnancy |  |  |  |
| 50 | NCT06815250 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women aged 18 years and older | right | Line requires pregnancy |  |  |  |
| 51 | NCT05838404 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant | right | Line requires pregnancy |  |  |  |
| 52 | NCT06456307 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant and ≥28 weeks gestation | right | Line requires pregnancy |  |  |  |
| 53 | NCT05011045 | 8 | inclusion | present | ALL | Inclusion Criteria: | Patients who are pregnant | wrong | Follows "eligible if ..." notes typical of an exclusion list; reads as an exclusion item in a trial open to all sexes | **yes** |  |  |
| 54 | NCT06791343 | 3 | inclusion | present | ALL | Inclusion Criteria: | Pregnant women aged 18 to 45 years. | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  |  |  |
| 55 | NCT02299921 | 15 | inclusion | present | ALL | Inclusion criteria: | Patients who are pregnant | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 56 | NCT07616739 | 10 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant at any gestational age up to 32 weeks at the time of the screening visit: Viable pregnancy with a gestational age ≤32 weeks, defined according to menstrual history and/or ultrasound. Note: If the menstrual history is unknown or if there is a discrepancy between the menstrual history and the ultrasound, the gestational age will be determined based on the best technology available at each center. | right | Line requires pregnancy |  |  |  |
| 57 | NCT04328532 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant participant between 30 and 38 weeks of gestation, | right | Line requires pregnancy |  |  |  |
| 58 | NCT06464159 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancies between 20 and 41 weeks of gestation | right | Line requires pregnancy |  |  |  |
| 59 | NCT07017699 | 12 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant during the enrollment period | right | Line requires pregnancy |  |  |  |
| 60 | NCT06572241 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Adult (≥18 years) term primiparous (≥37 weeks) patients with live singleton pregnancy | right | Line requires pregnancy |  |  |  |
| 61 | NCT07186309 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | subject must be pregnant (singleton pregnancy) | right | Line requires pregnancy |  |  |  |
| 62 | NCT07607795 | 7 | inclusion | present | FEMALE | Inclusion Criteria: | Normotensive pregnant women, defined as systolic blood pressure (SBP) < 140 mmHg and diastolic blood pressure (DBP) < 90 mmHg before pregnancy | right | Line requires pregnancy or membership of the other listed group; a man meets neither, so a fail is right for him | **yes** |  |  |
| 63 | NCT07397884 | 13 | inclusion | present | ALL | Inclusion Criteria: | Pregnancy or breastfeeding. | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 64 | NCT06022029 | 18 | inclusion | present | ALL | Inclusion Criteria: | Females who are breastfeeding or pregnant at screening or baseline | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 65 | NCT06930274 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant with singleton | right | Line requires pregnancy |  |  |  |
| 66 | NCT03371641 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant woman (monofetal or twin pregnancy, whatever the parity) | right | Line requires pregnancy |  |  |  |
| 67 | NCT06785909 | 6 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancy (confirmed through ultrasound) | right | Line requires pregnancy |  |  |  |
| 68 | NCT07530406 | 6 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women | right | Line requires pregnancy |  |  |  |
| 69 | NCT06014983 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant individual (singleton pregnancy) | right | Line requires pregnancy |  |  |  |
| 70 | NCT04451915 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant woman | right | Line requires pregnancy |  |  |  |
| 71 | NCT07851753 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women (2nd trimester) | right | Line requires pregnancy |  |  |  |
| 72 | NCT06512181 | 6 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant with an intrauterine gestation or postpartum | right | Line requires pregnancy or postpartum; a man meets neither, so a fail is right for him | **yes** |  |  |
| 73 | NCT07458802 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant | right | Line requires pregnancy |  |  |  |
| 74 | NCT06029309 | 36 | inclusion | present | ALL | Inclusion Criteria: | Breastfeeding or pregnant women | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 75 | NCT06430697 | 13 | inclusion | present | ALL | Inclusion: | Pregnant or nursing patient. | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 76 | NCT07015203 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | A woman over 18 years old in the first trimester of pregnancy (11th-13th gestational week) | right | Line requires pregnancy |  |  |  |
| 77 | NCT07935681 | 7 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancy in cephalic presentation. | right | Line requires pregnancy |  |  |  |
| 78 | NCT07666490 | 20 | inclusion | present | ALL | Inclusion Criteria: | Pregnant or breastfeeding women at the moment of enrolment. | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 79 | NCT05826067 | 11 | inclusion | present | ALL | Inclusion Criteria: | pregnant women | wrong | Listed among exclusion-like items ("refusing the planned treatment", "who do not consent") | **yes** |  |  |
| 80 | NCT02471378 | 5 | inclusion | present | FEMALE | * INCLUSION CRITERIA: | Pregnant women aged 15-25 years | right | Line requires pregnancy |  |  |  |
| 81 | NCT07636421 | 6 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancy at gestational age of 37 completed weeks or more | right | Line requires pregnancy |  |  |  |
| 82 | NCT06769191 | 10 | inclusion | present | ALL | Inclusion Criteria: | 8. Pregnant/lactating women, or male or female patients who have fertility and are willing to take effective contraceptive measures at least 6 months after the last cell infusion during the study period; | wrong | Garbled OR line (pregnant or lactating women, or patients willing to use contraception); it does not require pregnancy | **yes** |  |  |
| 83 | NCT05478720 | 44 | inclusion | present | ALL | Inclusion Criteria: | Pregnancy or lactation (participants of child-bearing potential ages 9-59 years will undergo pregnancy testing prior to administration of the intervention) | wrong | Follows "Exclusion Criteria (All Participants):" at line 42, which the flattener left in the inclusion section |  |  |  |
| 84 | NCT02299921 | 33 | inclusion | present | ALL | Inclusion criteria: | Patients who are pregnant | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 85 | NCT07422181 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnancy at term (≥37 weeks gestation) | right | Line requires pregnancy |  |  |  |
| 86 | NCT06785909 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant | right | Line requires pregnancy |  |  |  |
| 87 | NCT06340152 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women 18 years of age to 50 years of age | right | Line requires pregnancy |  |  |  |
| 88 | NCT05763537 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant and between 13 and 26 gestational weeks at the time of enrollment | right | Line requires pregnancy |  |  |  |
| 89 | NCT06147414 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | pregnant woman with 9 weeks of amenorrhea or more | right | Line requires pregnancy |  |  |  |
| 90 | NCT06260956 | 7 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women from the time pregnancy is confirmed until 27 weeks of gestation. | right | Line requires pregnancy |  |  |  |
| 91 | NCT06969261 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Biological females who are currently pregnant or within 6 weeks postpartum. | right | Line requires pregnancy or within 6 weeks postpartum; a man meets neither, so a fail is right for him | **yes** |  |  |
| 92 | NCT05897619 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant or up to 12 months postpartum | right | Line requires pregnancy or up to 12 months postpartum; a man meets neither, so a fail is right for him | **yes** |  |  |
| 93 | NCT03633708 | 47 | inclusion | present | ALL | Inclusion criteria | Female participant is pregnant or breastfeeding or planning to become pregnant or breastfeed during treatment and for an additional 3 months after the last dose of etelcalcetide. (Females of childbearing potential should only be included in the trial after a confirmed menstrual period and a negative highly sensitive serum pregnancy test within 7 days prior to the first dose of investigational product). | wrong | Exclusion item (pregnant, breastfeeding or planning to) under the inclusion heading; the next line is "unwilling to use" contraception |  |  |  |
| 94 | NCT07008183 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant or having given birth less than a year ago | right | Line requires pregnancy or having given birth less than a year ago; a man meets neither, so a fail is right for him | **yes** |  |  |
| 95 | NCT07676058 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women aged 20-40 years. | right | Line requires pregnancy |  |  |  |
| 96 | NCT07017699 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Currently pregnant during the enrollment period | right | Line requires pregnancy |  |  |  |
| 97 | NCT03980717 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Patient is a pregnant woman between 18 and 45 years of age | right | Line requires pregnancy |  |  |  |
| 98 | NCT07170748 | 15 | inclusion | present | ALL | Inclusion Criteria: | Being a pregnant woman | wrong | One of several eligible groups (hospitalized, vulnerable populations, pregnant women); it does not require pregnancy | **yes** |  |  |
| 99 | NCT03659708 | 3 | inclusion | present | ALL | Inclusion Criteria: | Adult pregnant women at high risk of VTE (with a personal history of VTE and/or thrombophilia) | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  |  |  |
| 100 | NCT07768163 | 3 | inclusion | present | FEMALE | Inclusion | Currently or recently pregnant (recently pregnant defined as enrollment within 1 year of pregnancy outcome) | right | Line requires pregnancy or recent pregnancy; a man meets neither, so a fail is right for him | **yes** |  |  |
| 101 | NCT02299921 | 26 | inclusion | present | ALL | Inclusion criteria: | Pregnant women | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 102 | NCT05757141 | 54 | inclusion | present | ALL | Inclusion Criteria: | Subjects who are pregnant, breastfeeding, or providing breast milk. Note: Infant subjects are permitted to receive breast milk from a non-participant mother or caregiver (who is not receiving the study intervention). | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 103 | NCT02526901 | 3 | inclusion | present | ALL | Inclusion Criteria: | Pregnant women with <20 weeks of gestation | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  |  |  |
| 104 | NCT07043088 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Singleton pregnant women at term with a fetus in cephalic presentation and an intended vaginal delivery. | right | Line requires pregnancy |  |  |  |
| 105 | NCT07282171 | 8 | inclusion | present | FEMALE | Inclusion Criteria: | The woman carries a singleton pregnancy | right | Line requires pregnancy |  |  |  |
| 106 | NCT07160855 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women up till 13th weeks of gestation according to last menstrual period (LMP) dates, confirmed on ultrasound | right | Line requires pregnancy |  |  |  |
| 107 | NCT05354505 | 5 | inclusion | present | ALL | Inclusion Criteria: | Pregnant women, age 18 years and older | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  |  |  |
| 108 | NCT06184373 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Women with a viable singleton intrauterine pregnancy | right | Line requires pregnancy |  |  |  |
| 109 | NCT07467837 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women at any gestational age. | right | Line requires pregnancy |  |  |  |
| 110 | NCT07322042 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant or up to 1 year postpartum | right | Line requires pregnancy or up to 1 year postpartum; a man meets neither, so a fail is right for him | **yes** |  |  |
| 111 | NCT03723564 | 3 | inclusion | present | ALL | Inclusion Criteria: | Pregnant women with singleton uterine pregnancy | right | Line requires pregnancy; registry sex is ALL, but this is a pregnancy study |  |  |  |
| 112 | NCT05106296 | 47 | inclusion | present | ALL | Inclusion Criteria: | Women who are pregnant or breastfeeding are ineligible for this study. | wrong | "ineligible for this study": an exclusion under the inclusion heading |  |  |  |
| 113 | NCT05786235 | 5 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant patients between the ages of 18 and 45 years. | right | Line requires pregnancy |  |  |  |
| 114 | NCT03674372 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women age 18 years and older, who are able to consent | right | Line requires pregnancy |  |  |  |
| 115 | NCT06696573 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women aged 18 years or older. | right | Line requires pregnancy |  |  |  |
| 116 | NCT06464744 | 17 | inclusion | present | ALL | Inclusion Criteria: | pregnancy or lactation. | wrong | Under "Contraindication to rTMS:"; excludes pregnant people |  |  |  |
| 117 | NCT00198068 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Patient pregnant with live intrauterine pregnancy, as defined by positive test for elevated β-HCG, but ≤ 12 weeks by gestation (for subjects without aPL antibodies) and ≤18 weeks (for subjects with aPL antibodies) | right | Line requires pregnancy |  |  |  |
| 118 | NCT05590351 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women in the third trimester at 36 +/- 1 week of gestation. | right | Line requires pregnancy |  |  |  |
| 119 | NCT06935422 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Monochorionic Diamniotic twin pregnancy. | right | Line requires pregnancy |  |  |  |
| 120 | NCT03358979 | 9 | inclusion | present | ALL | Inclusion criteria | Exclusion criteria - Known pregnancy or breastfeeding | wrong | Line starts "Exclusion criteria -": an exclusion under the inclusion heading |  |  |  |
| 121 | NCT07889791 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Currently in their second pregnancy | right | Line requires pregnancy |  |  |  |
| 122 | NCT07820046 | 12 | inclusion | present | ALL | Inclusion Criteria | Pregnancy or lactation | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 123 | NCT04393259 | 4 | inclusion | present | FEMALE | Inclusion Criteria: | Women who are currently pregnant | right | Line requires pregnancy |  |  |  |
| 124 | NCT05721937 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Women of any age who are currently or recently pregnant (recently pregnant defined as enrollment within 1 year of pregnancy outcome) | right | Line requires pregnancy or recent pregnancy; a man meets neither, so a fail is right for him | **yes** |  |  |
| 125 | NCT07677670 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women aged 18 years or older | right | Line requires pregnancy |  |  |  |
| 126 | NCT04005690 | 53 | inclusion | present | ALL | Inclusion Criteria: | AZENOSERTIB SPECIFIC CRITERIA: Individuals that are pregnant or breast-feeding are not eligible | wrong | "are not eligible": an exclusion under the inclusion heading |  |  |  |
| 127 | NCT04379115 | 15 | inclusion | present | ALL | Inclusion Criteria | Are pregnant | wrong | Under "Participants will be excluded if they:"; excludes pregnant people |  |  |  |
| 128 | NCT05832229 | 80 | inclusion | present | ALL | Inclusion Criteria | Pregnancy, planned pregnancy or breastfeeding | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 129 | NCT07602036 | 8 | inclusion | present | FEMALE | Inclusion Criteria: | A viable pregnancy at the recruitment | right | Line requires pregnancy |  |  |  |
| 130 | NCT05786235 | 9 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant patients between the ages of 18 and 45 years. | right | Line requires pregnancy |  |  |  |
| 131 | NCT06118580 | 41 | inclusion | present | ALL | Inclusion Criteria: | Positive urine pregnancy test 6) Clinically significant medical condition (current and active medical condition requiring daily prescribed medication). | wrong | Exclusion item next to a positive drug screen line, under the inclusion heading |  |  |  |
| 132 | NCT07847541 | 6 | inclusion | present | ALL | Inclusion Criteria: | Pregnancy or lactation. | wrong | Exclusion item listed under the inclusion heading (neighbouring lines are exclusions); the line excludes pregnant people |  |  |  |
| 133 | NCT04499066 | 3 | inclusion | present | FEMALE | Inclusion Criteria: | Pregnant women with <20 weeks of gestation | right | Line requires pregnancy |  |  |  |
