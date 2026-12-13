# Crosscheck: LLM age and sex rules vs registry fields (snapshot 20261201T0531Z)

Scope: 9918 trials (reports/sample_wide.json); prompt v1; line categories included: rule, low_confidence. Measured by src/eligo/crosscheck.py.

Agreement rate = agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced a rule. structured_only and both_unrestricted are not conflicts and are outside the rate.

| field | agree | boundary | disagree | llm_only | structured_only | both_unrestricted | agreement rate |
|---|---|---|---|---|---|---|---|
| age_min | 5463 | 562 | 294 | 78 | 2953 | 568 | 5463/6397 = 0.854 |
| age_max | 2450 | 211 | 322 | 0 | 1967 | 4968 | 2450/2983 = 0.821 |
| sex | 362 | 0 | 327 | 0 | 629 | 8600 | 362/689 = 0.525 |
| all | 8275 | 773 | 943 | 78 | 5549 | 14136 | 8275/10069 = 0.822 |

## disagree

| nct_id | field | registry | LLM | line_no | source_span | line_category |
|---|---|---|---|---|---|---|
| NCT00001205 | age_min | 3 years | >= 18 years | 5 | 12 | Aged 3 years and older / Aged 18 years and older | rule | rule |
| NCT00001355 | age_min | 0.0833 years | >= 18 years | 10 | between the age of 18 | rule |
| NCT00001355 | age_max | 100 years | <= 80 years | 10 | and 80 years | rule |
| NCT00001372 | age_min | 3 years | >= 18 years | 9 | 10 | 11 | 12 | age >= 3 years / age >=18 / age >=3 / age >=18 | rule | rule | rule | rule |
| NCT00001373 | age_min | 0.1667 years | >= 1 years | 8 | 15 | 23 | at least one month of age / at least one month of age / at least one year old | rule | rule | rule |
| NCT00001403 | age_max | 99 years | < 0.0833 years | 23 | newborns less than one month old | low_confidence |
| NCT00001406 | sex | ALL | MALE | 23 | Females | rule |
| NCT00006150 | age_min | 0.0833 years | >= 2 years | 8 | 9 | >=1 month for affected subjects / Aged >=2 years | low_confidence | low_confidence |
| NCT00061828 | age_max | 0.5 years | <= 0.4928 years | 3 | Infant's age less than or equal to 180 days | rule |
| NCT00063063 | age_max | 0.0383 years | <= 0.5366 years | 5 | 20 0/7 to 28 6/7 weeks | low_confidence |
| NCT00128973 | age_max | unbounded | <= 85 years | 28 | between age of 18 and 85 years old | rule |
| NCT00250159 | age_min | 0.0027 years | >= 0 years | 4 | ages 0 - 99 | rule |
| NCT00250159 | sex | ALL | MALE | 12 | Females | rule |
| NCT00414115 | age_max | unbounded | < 19 years | 3 | Children under 19 years | rule |
| NCT00539162 | sex | FEMALE | FEMALE | MALE | 3 | 13 | Female / Female | low_confidence | low_confidence |
| NCT01099982 | age_min | 13 years | >= 18 years | 3 | 4 | >18 years of age / 13 to 18 years of age | rule | rule |
| NCT01099982 | age_max | unbounded | <= 18 years | 4 | 13 to 18 years of age | rule |
| NCT01241305 | age_min | 7 years | > 50 years | 3 | Age at disease onset >50 years | low_confidence |
| NCT01241305 | age_max | unbounded | < 50 years | 15 | Age at disease onset <50 years | low_confidence |
| NCT01306084 | age_min | 0.5 years | >= 2 years | 5 | patients greater than or equal to 2 years of age | rule |
| NCT01386437 | age_min | 0.0027 years | >= 18 years | 51 | between the ages of 18 and 85 years old | rule |
| NCT01386437 | age_max | 99 years | <= 85 years | 51 | between the ages of 18 and 85 years old | rule |
| NCT01392885 | age_min | 19 years | >= 18 years | 3 | Age 18 to 45 years | rule |
| NCT01422694 | age_min | 2 years | >= 4 years | 16 | 34 | under the age of 2 years / Subjects (including healthy volunteers) less than 4 years of age | rule | rule |
| NCT01432847 | age_min | 0.0027 years | > 18 years | 13 | 14 | 30 | one year of age or older / is 18 years of age or older / Participant must be greater than 18 years of age | rule | rule | rule |
| NCT01432847 | sex | ALL | FEMALE | MALE | 51 | 52 | 55 | 56 | 57 | Other women / Men / African American women / Other women / Men | low_confidence | rule | low_confidence | low_confidence | rule |
| NCT01568697 | age_min | 7 years | >= 18 years | 10 | 17 | 24 | 30 | 7 years old / ->=7 years old / ->=7 years old / >=18 years old | rule | rule | rule | rule |
| NCT01568697 | age_max | 100 years | <= 7 years | 10 | 14 | 7 years old / prior to age <30 | rule | low_confidence |
| NCT01629108 | age_min | 5 years | >= 18 years | 5 | aged 18-80 years | rule |
| NCT01730131 | age_min | 2 years | >= 18 years | 8 | 23 | 39 | At least 2 years old / At least 2 years old / At least 18 years old | rule | rule | rule |
| NCT01789229 | age_max | unbounded | <= 90 years | 4 | Age 18 to 90 years | rule |
| NCT01790152 | age_max | unbounded | < 31 years | 19 | < 31 years of age at time of initial osteosarcoma diagnosis | rule |
| NCT02133196 | age_max | 72 years | <= 66 years | 7 | 55 | <= 72 years of age / Greater than 66 years of age | rule | rule |
| NCT02201589 | age_min | 18 years | >= 21 years | 9 | pediatric patients (younger than 21 years of age) | rule |
| NCT02254863 | age_max | 22 years | <= 21 years | 3 | to ≤21 years | rule |
| NCT02299921 | age_min | 18 years | > 90 years | 12 | 31 | greater than 90 years of age / greater than 90 years of age | rule | rule |
| NCT02299921 | age_max | 90 years | < 18 years | 12 | 31 | less than 18 / less than 18 | rule | rule |
| NCT02310399 | age_max | 21 years | <= 5 years | 3 | age at implantation of ABI 18 months-5 years | low_confidence |
| NCT02317328 | age_min | 12 years | >= 18 years | 5 | 20 | Are 12 years of age or older / under 18 years of age | rule | rule |
| NCT02323581 | age_min | 18 years | > 70 years | 46 | 125 | 145 | Age ≥ 65 year / Age > 70 years / Age < 18 years | rule | rule | rule |
| NCT02323581 | sex | ALL | FEMALE | MALE | 9 | 10 | 73 | 74 | Men / Women / Men / Women | low_confidence | low_confidence | low_confidence | low_confidence |
| NCT02417740 | age_min | 12 years | >= 18 years | 5 | 5 | aged >= 18 years of age / minors 12-17 years of age | low_confidence | low_confidence |
| NCT02417740 | age_max | 100 years | <= 17 years | 5 | minors 12-17 years of age | low_confidence |
| NCT02432625 | age_max | unbounded | <= 17 years | 28 | between the ages of 3 to 17 years | rule |
| NCT02432625 | sex | ALL | FEMALE | 43 | Males | rule |
| NCT02639312 | age_min | 2 years | >= 6 years | 5 | 11 | 18 | Age > 2 to < 100 / >= 2 years old / >= 6 years old | rule | rule | rule |
| NCT02639312 | sex | ALL | MALE | 34 | Female volunteers | rule |
| NCT02703220 | sex | ALL | FEMALE | 10 | Males | rule |
| NCT02744677 | sex | ALL | MALE | 23 | Female who is lactating or pregnant | low_confidence |
| NCT02915198 | age_min | 18 years | >= 0.0833 years | 14 | at least one month prior to randomization | low_confidence |
| NCT02964494 | age_max | unbounded | <= 99 years | 7 | All ages (ages 0-99) | rule |
| NCT02982902 | age_max | unbounded | < 18 years | 29 | Age ≥ 18 years | rule |
| NCT03011814 | sex | ALL | FEMALE | MALE | 38 | 68 | Female of childbearing potential / Female only | rule | rule |
| NCT03016806 | age_min | 0.1667 years | > 30 years | 24 | Age >30 at diagnosis | rule |
| NCT03028246 | sex | ALL | MALE | 29 | Female subjects | rule |
| NCT03048201 | sex | ALL | MALE | 31 | Female patients | rule |
| NCT03067181 | age_max | unbounded | < 0.5 years | 4 | 5 | 15 | 19 | 32 | 33 | 34 | 35 | 36 | 37 | 38 | 50 | Patients must be < 11 years of age at enrollment / Patients must be >= 11 and < 25 years of age / age (years) < 11 / age (years) >= 11 and < 25 / < 6 months / < 1 year / < 2 years / < 6 years / < 10 years / 10 to < 13 years / 13 to < 16 years / < 25 years old | rule | rule | rule | rule | rule | low_confidence | low_confidence | low_confidence | rule | rule | low_confidence | rule |
| NCT03067181 | sex | ALL | FEMALE | MALE | 39 | 39 | male: 1.7 / female: 1.4 | low_confidence | low_confidence |
| NCT03068910 | sex | FEMALE | MALE | 12 | Males will be excluded | rule |
| NCT03094429 | sex | ALL | MALE | 33 | Female subjects | rule |
| NCT03124303 | age_min | 60 years | >= 65 years | 3 | 4 | Age ≥65 years / Age ≥60 years | rule | rule |
| NCT03128996 | age_max | 21 years | <= 20.99 years | 13 | Age </= 20.99 years | rule |
| NCT03128996 | sex | ALL | MALE | 34 | Females who are pregnant | rule |
| NCT03174938 | age_min | 20 years | > 100 years | 16 | 18 | 33 | 48 | 62 | 66-100 years of age / Age 66-100 years / Age 40-100 years / Age 40-100 years / Age 40-100 years | rule | rule | rule | rule | rule |
| NCT03174938 | age_max | 100 years | < 40 years | 16 | 18 | 33 | 48 | 62 | 66-100 years of age / Age 66-100 years / Age 40-100 years / Age 40-100 years / Age 40-100 years | rule | rule | rule | rule | rule |
| NCT03249337 | age_min | 18 years | >= 30 years | 5 | Age between 30 and <91 years | rule |
| NCT03298243 | age_min | 21 years | > 0.5 years | 4 | > 6 months post-stroke | low_confidence |
| NCT03371641 | sex | FEMALE | MALE | 16 | Female under 18 | low_confidence |
| NCT03373968 | age_min | 7 years | >= 6 years | 8 | Aged ≥6 years old | rule |
| NCT03396562 | age_min | 0.115 years | >= 0.6516 years | 6 | 11 | Age 6 weeks to 12 months / Prematurity less than 34 weeks gestational age | rule | low_confidence |
| NCT03396562 | age_max | 1.0833 years | <= 1 years | 6 | Age 6 weeks to 12 months | rule |
| NCT03400371 | age_max | 40 years | <= 25 years | 5 | 8 | Age of myoclonus onset 10-25 years / Current age 10-40 years | low_confidence | rule |
| NCT03418961 | age_min | 18 years | >= 65 years | 25 | Age ≥ 65 | rule |
| NCT03429036 | age_min | 3 years | >= 18 years | 2 | 16 | Age 3 and older / under the age of 18 | rule | low_confidence |
| NCT03561818 | age_max | 75 years | <= 70 years | 3 | Between the ages of 18-70 | rule |
| NCT03573089 | age_min | 18 years | >= 45 years | 3 | 3 | Age ≥45 years / Age ≥18 years with diabetes | low_confidence | low_confidence |
| NCT03633708 | age_min | 0 years | >= 2 years | 3 | 7 | 46 | Age of 28 days / participants ≥ 2 years of age and older / aged 28 days to 6 months | low_confidence | low_confidence | rule |
| NCT03633708 | age_max | 18 years | <= 0.5 years | 3 | 46 | < 18 years / aged 28 days to 6 months | low_confidence | rule |
| NCT03659708 | sex | ALL | MALE | 10 | women | rule |
| NCT03676868 | age_min | 0 years | > 18 years | 3 | over 18 years old | rule |
| NCT03694626 | age_min | 18 years | > 80 years | 6 | 18 | 28 | Age 18-80 / Age 18-80 / Age 18-80 | rule | rule | rule |
| NCT03694626 | age_max | 80 years | < 18 years | 6 | 18 | 28 | Age 18-80 / Age 18-80 / Age 18-80 | rule | rule | rule |
| NCT03704207 | age_min | 1 years | > 2 years | 5 | Age greater than 2 years | rule |
| NCT03707691 | age_min | 5 years | >= 18 years | 5 | 15 | 26 | Aged between 18 and 90 / aged 5 years and over / Age below 18 | rule | rule | rule |
| NCT03713268 | age_min | 0.0767 years | >= 18 years | 4 | Adult (≥18 years old) | rule |
| NCT03745339 | age_max | 60 years | <= 65 years | 7 | Age between 21 and 65 years inclusive | rule |
| NCT03758521 | age_max | unbounded | < 2 years | 5 | 13 | 0-99 years / less than age two years | rule | low_confidence |
| NCT03772561 | age_min | 21 years | > 50 years | 4 | 29 | Age >= 21 / aged more than 50 years | rule | rule |
| NCT03783416 | sex | ALL | MALE | 38 | Female patients | rule |
| NCT03789721 | age_max | unbounded | <= 100 years | 3 | Age 0 - 100 | rule |
| NCT03794076 | age_max | 65 years | <= 60 years | 4 | ages 18-60 years | rule |
| NCT03797183 | age_max | 40 years | < 0.0383 years | 3 | 13 | 40 years old / 2 weeks of age | rule | low_confidence |
| NCT03825458 | age_min | 18 years | >= 6 years | 13 | Children less than 6 years old | rule |
| NCT03897270 | sex | FEMALE | MALE | 8 | Women | rule |
| NCT03917043 | sex | ALL | MALE | 30 | Female subjects | rule |
| NCT03934905 | age_max | 89 years | <= 50 years | 3 | 7 | Age 18 to 89 years / 18-50 years | rule | rule |
| NCT03937661 | age_min | 35 years | >= 40 years | 4 | Age ≥ 40 years | rule |
| NCT03947385 | sex | ALL | MALE | 32 | Females | rule |
| NCT03952637 | age_max | 12 years | <= 0.5 years | 5 | 12 | 21 | <= 12 months old / Age of symptom onset <= 6 months of age / < 12 years old | rule | rule | rule |
| NCT04005690 | sex | ALL | MALE | 82 | Female participant | rule |
| NCT04026360 | age_max | 18 years | <= 1 years | 3 | 4 | Infants / Age <=18 years | low_confidence | rule |
| NCT04047641 | age_max | unbounded | <= 65 years | 8 | aged 18 to 65 years | low_confidence |
| NCT04049331 | sex | MALE | FEMALE | 12 | 13 | Men with hormone-dependent cancers / Men | low_confidence | rule |
| NCT04057924 | age_max | unbounded | <= 39 years | 3 | age between 18 and 39 years | rule |
| NCT04066192 | sex | ALL | MALE | 29 | Females of childbearing potential | rule |
| NCT04068155 | sex | ALL | MALE | 38 | Women | rule |
| NCT04079179 | age_max | unbounded | < 21 years | 5 | 7 | less than 21 years of age / less than 21 years of age | rule | rule |
| NCT04166877 | age_max | unbounded | <= 99 years | 6 | Ages 18-99 | rule |
| NCT04192344 | age_max | unbounded | < 18 years | 17 | < 18 years at the time of informed consent | rule |
| NCT04210284 | age_max | unbounded | <= 95 years | 4 | but ≤ 95 | rule |
| NCT04232085 | age_max | 50 years | < 5 years | 77 | Age ≥5 years | rule |
| NCT04256317 | age_min | 18 years | >= 75 years | 24 | 24 | Aged 75 years or older / Aged 18 to 74 years | low_confidence | low_confidence |
| NCT04256317 | age_max | unbounded | <= 74 years | 24 | Aged 18 to 74 years | low_confidence |
| NCT04262830 | age_max | 39 years | < 22 years | 3 | 4 | ages 13-39 years old / age <22 years | rule | low_confidence |
| NCT04268121 | sex | ALL | FEMALE | 20 | For female patients of childbearing potential | low_confidence |
| NCT04281056 | age_max | 79 years | <= 80 years | 9 | over 80 Y | rule |
| NCT04289571 | age_min | 5 years | >= 13 years | 6 | Participant must be thirteen (13) years of age or older | rule |
| NCT04291651 | age_min | 18 years | >= 30 years | 4 | Adults ≥ 30 years of age | rule |
| NCT04293562 | age_min | 0.5 years | >= 5 years | 4 | 14 | 20 | 26 | at least 6 months of age / Patient must be >= 2 years of age / Patient must be >= 2 years of age / Patient must be 5 years or older at the time of enrollment | rule | rule | rule | rule |
| NCT04305548 | sex | ALL | FEMALE | 12 | Female patients of childbearing potential | low_confidence |
| NCT04307576 | age_min | 0 years | >= 0.9993 years | 4 | 15 | Age 0 - < 46 years / Age < 365 days | rule | rule |
| NCT04340024 | age_min | 21 years | >= 99 years | 8 | and 99 (exclusive) | rule |
| NCT04340024 | age_max | 99 years | < 21 years | 8 | Age of patient must be between 21 (inclusive) | rule |
| NCT04356209 | age_max | unbounded | <= 70 years | 22 | over 70 years | rule |
| NCT04356209 | sex | ALL | MALE | 22 | women | rule |
| NCT04374305 | age_max | unbounded | < 12 years | 82 | 139 | must be ≥ 12 years of age / Age between 12 and 25 years | rule | rule |
| NCT04375800 | sex | ALL | FEMALE | 6 | If female | rule |
| NCT04376866 | sex | ALL | MALE | 10 | Male | low_confidence |
| NCT04378790 | age_min | 3 years | >= 7 years | 3 | 32 | 33 | Age 3 to <13 years / 5-6 years / 7-12 years | rule | rule | rule |
| NCT04378790 | age_max | 13 years | <= 6 years | 3 | 32 | 33 | Age 3 to <13 years / 5-6 years / 7-12 years | rule | rule | rule |
| NCT04439370 | age_min | 35 years | >= 50 years | 4 | 5 | 35-49 years of age / who are between 50-70 years old | rule | rule |
| NCT04439370 | age_max | 70 years | <= 49 years | 4 | 5 | 35-49 years of age / who are between 50-70 years old | rule | rule |
| NCT04458545 | sex | ALL | FEMALE | MALE | 29 | 29 | Women / men | rule | rule |
| NCT04461444 | age_min | 0.3333 years | > 18 years | 8 | > 18-year old | rule |
| NCT04462978 | age_min | 0.0027 years | >= 0 years | 3 | aged between 0-14 years | rule |
| NCT04495660 | age_min | 0.8333 years | >= 3 years | 7 | 14 | 10-24 months old / 3-7 years old | rule | rule |
| NCT04495660 | age_max | 7 years | <= 2 years | 7 | 14 | 10-24 months old / 3-7 years old | rule | rule |
| NCT04511806 | age_max | unbounded | < 21 years | 5 | Be less than 21 years of age | rule |
| NCT04534127 | sex | ALL | MALE | 31 | Women | rule |
| NCT04546399 | age_min | 1 years | >= 16 years | 3 | 30 | 32 | 34 | 35 | >= 1 and < 31 years / 1 to < 2 years / 6 to < 10 years / 13 to < 16 years / >= 16 years | rule | low_confidence | rule | low_confidence | low_confidence |
| NCT04546399 | age_max | 30 years | < 2 years | 3 | 30 | 32 | 34 | >= 1 and < 31 years / 1 to < 2 years / 6 to < 10 years / 13 to < 16 years | rule | low_confidence | rule | low_confidence |
| NCT04546399 | sex | ALL | MALE | 34 | 1.5 (male) | low_confidence |
| NCT04553770 | age_min | 18 years | >= 60 years | 38 | Age >= 60 years | rule |
| NCT04585477 | sex | ALL | MALE | 67 | Female subjects | rule |
| NCT04606914 | sex | FEMALE | MALE | 41 | Women | rule |
| NCT04626674 | age_min | 2 years | >= 4 years | 6 | 9 | 12 | ≥4 to <8 years of age / ≥3 to <4 years of age / ≥2 to <3 years of age | low_confidence | rule | rule |
| NCT04626674 | age_max | unbounded | < 3 years | 6 | 9 | 12 | ≥4 to <8 years of age / ≥3 to <4 years of age / ≥2 to <3 years of age | low_confidence | rule | rule |
| NCT04647331 | age_max | unbounded | < 18 years | 9 | 18 years of age | rule |
| NCT04665206 | sex | ALL | MALE | 20 | Women | rule |
| NCT04666402 | sex | ALL | FEMALE | 5 | Females | low_confidence |
| NCT04762199 | sex | ALL | FEMALE | 16 | Female subjects | rule |
| NCT04770116 | age_max | 18 years | < 8 years | 4 | 22 | Age between 6 and 18 years / Age at least 8 years | rule | rule |
| NCT04771572 | age_min | 13 years | >= 18 years | 3 | 5 | ≥ 18 years of age at the time of Screening / age between 13 - 18 years | rule | rule |
| NCT04771572 | age_max | unbounded | <= 18 years | 5 | age between 13 - 18 years | rule |
| NCT04772079 | age_min | 4 years | >= 12 years | 3 | 3 | aged 12 to <18 years / aged 4 to <12 years | low_confidence | low_confidence |
| NCT04772079 | age_max | 18 years | < 12 years | 3 | 3 | aged 12 to <18 years / aged 4 to <12 years | low_confidence | low_confidence |
| NCT04787354 | sex | ALL | MALE | 14 | Female patients | rule |
| NCT04791748 | age_max | unbounded | <= 17 years | 3 | Minors aged 7 to 17 years | rule |
| NCT04802707 | age_min | 0.0833 years | >= 0 years | 3 | 0 -60 Y | rule |
| NCT04802707 | sex | ALL | FEMALE | 7 | Females of childbearing age | low_confidence |
| NCT04804007 | age_min | 18 years | >= 45 years | 4 | 21 | Age ≥ 18 years / ≥ 45 years of age | rule | rule |
| NCT04804007 | sex | ALL | FEMALE | 11 | 18 | Women / If a female of childbearing potential | low_confidence | low_confidence |
| NCT04811560 | age_min | 2 years | > 18 years | 5 | 11 | Age 2 years to less than (<) 18 years of age / greater than 18 years | rule | rule |
| NCT04811560 | age_max | unbounded | < 18 years | 5 | Age 2 years to less than (<) 18 years of age | rule |
| NCT04812093 | sex | ALL | FEMALE | 4 | woman | rule |
| NCT04847635 | age_min | 55 years | >= 50 years | 3 | 50 years or older | rule |
| NCT04901702 | sex | ALL | FEMALE | 43 | Female participant | low_confidence |
| NCT04901936 | sex | ALL | MALE | 17 | Females | rule |
| NCT04918524 | sex | FEMALE | MALE | 30 | Women | rule |
| NCT04924998 | age_max | 80 years | <= 90 years | 3 | aged 18-90 years | rule |
| NCT04947813 | age_max | unbounded | <= 99 years | 3 | up to 99 Years | rule |
| NCT04954599 | sex | ALL | FEMALE | 12 | If female | rule |
| NCT04981509 | age_min | 12 years | >= 16 years | 9 | 21 | 22 | 23 | Age >= 12 years / Age: 12 to < 13 years / Age: 13 to < 16 years / Age: 16 to < 18 years | rule | rule | low_confidence | low_confidence |
| NCT04981509 | age_max | unbounded | < 13 years | 21 | 22 | 23 | Age: 12 to < 13 years / Age: 13 to < 16 years / Age: 16 to < 18 years | rule | low_confidence | low_confidence |
| NCT04982965 | sex | ALL | FEMALE | 7 | If female | low_confidence |
| NCT05018793 | sex | ALL | MALE | 18 | Pre-menopausal women | low_confidence |
| NCT05028712 | age_max | 99 years | < 12 years | 7 | 12 years of age | rule |
| NCT05034991 | sex | FEMALE | FEMALE | MALE | 3 | 7 | female / female | rule | rule |
| NCT05077618 | age_min | 18 years | >= 70 years | 3 | ge greater than or equal to 70 years old | rule |
| NCT05110742 | age_min | 18 years | >= 12 years | 15 | 12-80 years of age | rule |
| NCT05110742 | age_max | unbounded | <= 80 years | 15 | 12-80 years of age | rule |
| NCT05113368 | sex | FEMALE | MALE | 63 | Women | rule |
| NCT05142150 | age_max | unbounded | < 18 years | 22 | Age ≥ 18 years | rule |
| NCT05145361 | age_max | unbounded | <= 70 years | 6 | Age 18 to 70 years | rule |
| NCT05147701 | sex | ALL | MALE | 15 | Pre-menopausal women | low_confidence |
| NCT05150704 | age_min | 18 years | > 50 years | 4 | 27 | Age 18 years or older / women of 18-50 years of age | rule | low_confidence |
| NCT05150704 | age_max | 69 years | < 18 years | 4 | 27 | below 70 years / women of 18-50 years of age | rule | low_confidence |
| NCT05152368 | sex | ALL | MALE | 15 | Pre-menopausal women | low_confidence |
| NCT05157477 | age_min | 20 years | >= 18 years | 3 | aged between 18 and 45 years | rule |
| NCT05169541 | age_max | 41 years | <= 45 years | 11 | >45 years | rule |
| NCT05171894 | sex | ALL | FEMALE | 6 | A female subject | rule |
| NCT05190471 | sex | ALL | MALE | 25 | Female participants | rule |
| NCT05234125 | age_min | 18 years | >= 0.3066 years | 4 | Women between 16 and 22 GWs. | low_confidence |
| NCT05234125 | age_max | 40 years | <= 0.4216 years | 4 | Women between 16 and 22 GWs. | low_confidence |
| NCT05237986 | age_min | 5 years | >= 18 years | 6 | 16 | Age >= 5 / Age >= 18 years old | rule | rule |
| NCT05237986 | age_max | unbounded | <= 35 years | 6 | <=35 years old | rule |
| NCT05241028 | sex | ALL | MALE | 24 | Women | rule |
| NCT05246813 | age_min | 55 years | >= 65 years | 3 | Age 65 years and older | rule |
| NCT05283226 | sex | ALL | MALE | 26 | Female patient | rule |
| NCT05291507 | age_min | 18 years | >= 50 years | 4 | 18 | 18 years of age or older / Women ≥ 50 years of age | rule | rule |
| NCT05291507 | age_max | unbounded | < 50 years | 13 | < 50 years of age | rule |
| NCT05291507 | sex | FEMALE | FEMALE | MALE | 4 | 13 | 18 | 30 | Female subjects / Women / Women / Women | rule | rule | rule | rule |
| NCT05293470 | sex | ALL | MALE | 16 | Female subjects | rule |
| NCT05296577 | sex | FEMALE | FEMALE | MALE | 4 | 27 | Women / Female subjects who are pregnant | rule | rule |
| NCT05304585 | age_max | 21 years | < 0.5 years | 4 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | Patients must be =< 21 years / < 6 months / < 1 year / Age: 1 to < 2 years / Age: 2 to < 6 years / Age: 6 to < 10 years / Age: 10 to < 13 years / Age: 13 to < 16 years | rule | rule | rule | rule | low_confidence | low_confidence | low_confidence | rule |
| NCT05305131 | age_min | 1.75 years | >= 21 years | 4 | at least 21 years of age | rule |
| NCT05305131 | sex | ALL | FEMALE | 14 | A female participant | rule |
| NCT05317858 | sex | ALL | FEMALE | 8 | Female subject | rule |
| NCT05337033 | sex | ALL | FEMALE | 8 | Females who have reached menarche | low_confidence |
| NCT05346757 | age_min | 18 years | >= 50 years | 3 | 4 | 5 | 6 | 7 | aged 50 to 75 / aged 30 to 80 / aged 18 or older / aged 18 or older / aged 18 or older | rule | rule | rule | rule | rule |
| NCT05346757 | age_max | 80 years | <= 75 years | 3 | 4 | aged 50 to 75 / aged 30 to 80 | rule | rule |
| NCT05357170 | age_max | 110 years | < 18 years | 30 | 61 | 104 | All adults (age ≥18 to 54) / Any adult age 18 or older / All adults (age ≥18) | rule | low_confidence | rule |
| NCT05364606 | sex | ALL | MALE | 14 | For female subjects | low_confidence |
| NCT05393492 | age_max | unbounded | <= 68 years | 12 | Age between 18 and 68 | rule |
| NCT05398094 | age_max | unbounded | <= 80 years | 3 | aged ≤ 80 years old | low_confidence |
| NCT05398094 | sex | ALL | MALE | 45 | Women who are pregnant | rule |
| NCT05398809 | age_min | 12 years | >= 18 years | 6 | 26 | Aged >=12 / Aged >=18 years | rule | rule |
| NCT05398861 | sex | FEMALE | FEMALE | MALE | 4 | 24 | Women / Female patients | rule | rule |
| NCT05401357 | sex | ALL | MALE | 24 | Female who are pregnant | rule |
| NCT05411718 | age_max | unbounded | < 18 years | 57 | who are at least 18 years old | rule |
| NCT05421858 | sex | ALL | MALE | 24 | Female patient | rule |
| NCT05423691 | sex | ALL | MALE | 28 | Women | rule |
| NCT05429138 | age_max | 45 years | <= 37 years | 5 | 5 | Female between 18 and 37 years old / male between 18 and 45 years old | low_confidence | low_confidence |
| NCT05429138 | sex | ALL | FEMALE | MALE | 5 | 5 | Female between 18 and 37 years old / male between 18 and 45 years old | low_confidence | low_confidence |
| NCT05437198 | age_min | 18 years | >= 45 years | 6 | 11 | 11 | Age: over 18 / between 18 and 30 years old / between 45 and 70 years old | rule | low_confidence | low_confidence |
| NCT05437198 | age_max | 70 years | <= 30 years | 11 | 11 | between 18 and 30 years old / between 45 and 70 years old | low_confidence | low_confidence |
| NCT05437575 | age_min | 18 years | >= 50 years | 10 | 11 | Age <18 years / <50 years of age | rule | rule |
| NCT05437575 | sex | ALL | MALE | 11 | Females | rule |
| NCT05441280 | sex | ALL | MALE | 33 | Females | rule |
| NCT05455034 | age_max | 80 years | < 75 years | 5 | less than 75 years old | rule |
| NCT05462106 | age_min | 35 years | >= 50 years | 5 | 13 | Age ≥50 and ≤85 years / Age ≥35 and ≤50 years | rule | rule |
| NCT05462106 | age_max | 85 years | <= 50 years | 5 | 13 | Age ≥50 and ≤85 years / ≤50 years | rule | rule |
| NCT05463133 | age_min | 4 years | > 65 years | 8 | 35 | Ages 4 years-65 years / Individuals older than 65 years are excluded | rule | rule |
| NCT05463289 | age_min | 8 years | >= 11 years | 5 | 11 | age 11 or in puberty / 8-21 years of age | low_confidence | rule |
| NCT05468905 | age_min | 40 years | >= 50 years | 5 | 12 | 40 years and older / 50 years and older | rule | rule |
| NCT05468931 | sex | MALE | FEMALE | MALE | 3 | 9 | 10 | Males / Females / Males | rule | rule | rule |
| NCT05478083 | age_min | 18 years | >= 30 years | 5 | 8 | 9 | Age between 18 to 45 / 18-30 yr / 30-35 yr | rule | low_confidence | low_confidence |
| NCT05478083 | age_max | 45 years | <= 30 years | 5 | 8 | 9 | Age between 18 to 45 / 18-30 yr / 30-35 yr | rule | low_confidence | low_confidence |
| NCT05478720 | age_min | 1 years | >= 18 years | 5 | 16 | 30 | 18 years and older / 18 years and older / Age 12 months-14 years old | rule | rule | rule |
| NCT05479617 | age_min | 18 years | >= 1 years | 4 | Diagnosis of UC for at least 1 year | low_confidence |
| NCT05484128 | age_min | 1 years | > 4 years | 3 | 5 | between 1 month and 14 years of age / children older than 4 years of age | rule | rule |
| NCT05487911 | sex | ALL | MALE | 18 | Female subjects | rule |
| NCT05506085 | age_max | 70 years | <= 80 years | 5 | 13 | Age range of 18-80 years / older than 80 years | rule | rule |
| NCT05522075 | sex | ALL | FEMALE | 4 | Female subjects | rule |
| NCT05531734 | age_min | 18 years | >= 24 years | 6 | Aged between 24 and 34 years | rule |
| NCT05531734 | age_max | unbounded | <= 34 years | 6 | Aged between 24 and 34 years | rule |
| NCT05540288 | age_min | 18 years | > 50 years | 20 | over 50 years of age | rule |
| NCT05546138 | age_max | 60 years | <= 80 years | 3 | aged 18-80 years | rule |
| NCT05575960 | age_max | 18 years | <= 17.5 years | 4 | Age 15 to 17,5 years | low_confidence |
| NCT05588934 | sex | ALL | MALE | 29 | Females only | rule |
| NCT05589064 | age_max | unbounded | < 16 years | 9 | 16 years old | rule |
| NCT05603897 | age_max | unbounded | <= 80 years | 10 | Adults > 80 years old | rule |
| NCT05608252 | age_min | 18 years | > 60 years | 31 | 54 | Age >18 years / Age >60 years | rule | rule |
| NCT05616793 | age_min | 4 years | >= 13 years | 5 | 5 | In part A participants must be 13 years of age or older at consent / for Part B, participants must be 4 years of age or older at consent | low_confidence | low_confidence |
| NCT05622461 | age_min | 18 years | >= 0.25 years | 5 | Ages 3 months to 18 years | rule |
| NCT05622461 | age_max | unbounded | <= 18 years | 5 | Ages 3 months to 18 years | rule |
| NCT05625659 | age_max | 74 years | <= 60 years | 24 | Age >60 years | rule |
| NCT05641935 | sex | ALL | FEMALE | 8 | If a female of child-bearing age | low_confidence |
| NCT05643872 | sex | ALL | MALE | 8 | Females | rule |
| NCT05659732 | sex | ALL | FEMALE | 17 | Female patients | low_confidence |
| NCT05663242 | age_min | 20 years | >= 18 years | 3 | eighteen to eighty-year-old | rule |
| NCT05664126 | sex | ALL | FEMALE | 8 | Female patients of childbearing age | low_confidence |
| NCT05672251 | sex | ALL | MALE | 96 | Females only | rule |
| NCT05697874 | age_max | 45 years | <= 46 years | 13 | older than 46 years of age | low_confidence |
| NCT05698277 | age_min | 18 years | >= 0.3641 years | 4 | gestational age between 19+6 and 27+6 weeks gestation | low_confidence |
| NCT05698277 | age_max | unbounded | <= 0.5175 years | 4 | gestational age between 19+6 and 27+6 weeks gestation | low_confidence |
| NCT05708898 | age_min | 18 years | >= 65 years | 5 | 9 | ≥65 years of age / younger than 18 years of age | rule | rule |
| NCT05714449 | age_min | 4 years | >= 8 years | 9 | 10 | 14 | Age: 4-12 years old / Age: 8-16 years old / born before 32 weeks gestational age | low_confidence | low_confidence | low_confidence |
| NCT05714449 | age_max | 16 years | <= 12 years | 9 | 10 | Age: 4-12 years old / Age: 8-16 years old | low_confidence | low_confidence |
| NCT05720065 | sex | ALL | FEMALE | 4 | females | rule |
| NCT05723081 | age_max | unbounded | < 18 years | 7 | 18 years of age | rule |
| NCT05725499 | age_min | 18 years | >= 0.5 years | 3 | greater than or equal to 6 months | low_confidence |
| NCT05730244 | sex | ALL | MALE | 13 | females | rule |
| NCT05732207 | sex | ALL | MALE | 20 | For women | low_confidence |
| NCT05743127 | age_min | 8 years | >= 12 years | 4 | 6 | Age of 8-13 years / Children ages 12-13 | rule | rule |
| NCT05753839 | age_min | 18 years | >= 19 years | 6 | Age ≥19 | rule |
| NCT05757141 | age_min | 0.5 years | >= 6 years | 26 | 41 | children ≥6 y / between 0 mos and <6 mos of age | rule | rule |
| NCT05757141 | age_max | unbounded | < 0.5 years | 26 | 41 | <16 y of age / between 0 mos and <6 mos of age | rule | rule |
| NCT05758077 | age_max | unbounded | <= 80 years | 7 | not older than 80 | rule |
| NCT05765071 | sex | ALL | MALE | 7 | Female patients | rule |
| NCT05765851 | sex | ALL | MALE | 42 | Female who is pregnant | rule |
| NCT05770622 | age_min | 0 years | >= 0.4791 years | 3 | 8 | Infants aged 0 - 90 days old / corrected gestational age of less than 25 weeks | rule | low_confidence |
| NCT05786924 | sex | ALL | MALE | 40 | Females who are pregnant | rule |
| NCT05800028 | age_min | 18 years | >= 50 years | 3 | 4 | Age between 50 and 85 years / Age between 50 and 85 years | rule | rule |
| NCT05802264 | age_min | 16 years | >= 18 years | 6 | 15 | aged ≥18 to ≤55 years / Age 16 years or older | rule | rule |
| NCT05802264 | age_max | unbounded | <= 55 years | 6 | aged ≥18 to ≤55 years | rule |
| NCT05802264 | sex | ALL | MALE | 39 | 58 | Female subject / Female subject | rule | rule |
| NCT05808543 | sex | ALL | MALE | 24 | Participant is a female | rule |
| NCT05814237 | age_max | unbounded | < 18 years | 9 | Age < 18 years | rule |
| NCT05827549 | age_min | 1 years | > 22 years | 3 | 17 | >22 years of age / ≥ 16 years | rule | rule |
| NCT05827549 | age_max | 22 years | <= 1 years | 3 | Patients <= 1 year | rule |
| NCT05835310 | age_max | 17 years | < 11 years | 19 | aged 11 years and above | low_confidence |
| NCT05837884 | sex | ALL | MALE | 18 | Female patient | rule |
| NCT05847569 | sex | ALL | MALE | 76 | Participant is a woman who is pregnant | rule |
| NCT05848765 | sex | ALL | MALE | 33 | Women | rule |
| NCT05849077 | age_min | 0 years | >= 0.4216 years | 3 | Neonates with OB gestational age 22-30 weeks | low_confidence |
| NCT05849077 | age_max | 0 years | <= 0.5749 years | 3 | Neonates with OB gestational age 22-30 weeks | low_confidence |
| NCT05854849 | age_max | 75 years | <= 70 years | 3 | 18-70 years of age | rule |
| NCT05867173 | age_min | 0.25 years | >= 18 years | 5 | Adult at least 18 years old | rule |
| NCT05870163 | sex | ALL | MALE | 14 | Female patients | rule |
| NCT05876598 | age_max | unbounded | < 18 years | 10 | 18 years old | rule |
| NCT05877430 | sex | ALL | MALE | 36 | Female subjects | rule |
| NCT05881447 | age_max | 99 years | < 18 years | 7 | 18 years of age | rule |
| NCT05891873 | age_max | unbounded | <= 18 years | 4 | children aged 6-18 years | rule |
| NCT05897164 | age_min | 13 years | >= 18 years | 6 | 16 | 13-17 years of age / 18 years or older | rule | rule |
| NCT05897164 | age_max | unbounded | <= 17 years | 6 | 13-17 years of age | rule |
| NCT05906030 | age_max | 100 years | < 18 years | 7 | <18 years | low_confidence |
| NCT05918861 | sex | ALL | MALE | 12 | Females who are pregnant | rule |
| NCT05932589 | age_min | 1 years | >= 3 years | 3 | 4 | Females ages 3-18 / from 1 year | rule | rule |
| NCT05932589 | age_max | 18 years | < 5 years | 3 | 4 | ages 3-18 (inclusive) / to < 5 years of age | rule | rule |
| NCT05934409 | sex | ALL | FEMALE | 7 | Women | rule |
| NCT05937191 | age_min | 0.4167 years | >= 0.5 years | 3 | Age range from 6 months | rule |
| NCT05939661 | age_min | 18 years | >= 20 years | 9 | Age of 20 years or older on the date of consent | rule |
| NCT05950581 | age_min | 10 years | >= 10.5 years | 3 | age 10.5-13 years | rule |
| NCT05952024 | age_min | 65 years | >= 80 years | 3 | ≥ 80 years of age at the time of screening | rule |
| NCT05953584 | sex | ALL | MALE | 23 | Female who is breast feeding or pregnant | rule |
| NCT05962437 | sex | ALL | FEMALE | 20 | Male sex | rule |
| NCT05973656 | age_min | 18 years | >= 21 years | 3 | 11 | 21-45 years of age / 18-45 years of age | rule | rule |
| NCT05979818 | sex | ALL | MALE | 76 | Female patients | rule |
| NCT05980702 | age_max | 75 years | <= 65 years | 3 | ≤65 years of age | rule |
| NCT05982691 | age_max | unbounded | <= 40 years | 7 | 0< ≤40 years | rule |
| NCT05985161 | age_min | 1 years | >= 6 years | 5 | 6 | 7 | Age ≥ 6 / Age ≥ 2 years / Age ≥ 12 months | rule | rule | rule |
| NCT05985161 | age_max | unbounded | < 2 years | 6 | 7 | < 6 years / < 2 years | rule | rule |
| NCT05987774 | age_min | 3 years | >= 11 years | 4 | between 11-35 years | rule |
| NCT05989386 | sex | ALL | MALE | 13 | females | rule |
| NCT06016712 | sex | FEMALE | FEMALE | MALE | 4 | 8 | primiparous women / multiparous women | low_confidence | low_confidence |
| NCT06022029 | sex | ALL | FEMALE | 18 | Females | rule |
| NCT06034080 | age_min | 0.5 years | >= 18 years | 7 | 14 | 21 | 26 | 31 | 40 | 45 | Aged 6 months-17-years-old (inclusive) / Child aged 6 months-17 years / Age 18 >= years or older / Aged >=18 years / 18 years of age or older / 18 years of age or older / Aged >=18 years | rule | rule | rule | rule | rule | rule | rule |
| NCT06039176 | age_max | 100 years | < 18 years | 8 | 18 years of age | rule |
| NCT06040242 | sex | ALL | MALE | 26 | For women | rule |
| NCT06041776 | sex | ALL | FEMALE | 11 | Female subjects | low_confidence |
| NCT06047574 | sex | FEMALE | FEMALE | MALE | 3 | 7 | Female / Female patients | rule | rule |
| NCT06052969 | sex | ALL | MALE | 18 | Female | rule |
| NCT06053099 | sex | ALL | FEMALE | 13 | Woman patients | rule |
| NCT06063122 | age_min | 0.6133 years | >= 0.6708 years | 3 | 3 | CGA 32 0/7-35 0/7 weeks at study start / GA 35 0/7 weeks at birth | low_confidence | low_confidence |
| NCT06064877 | sex | ALL | MALE | 33 | Female participants | rule |
| NCT06065462 | age_max | unbounded | <= 75 years | 6 | Age 18-75 years | rule |
| NCT06069492 | age_min | 1 years | >= 3 years | 5 | 13 | 1-17 years old / 3-17 years old | rule | rule |
| NCT06081387 | age_min | 40 years | > 18 years | 3 | older than 18 years old | rule |
| NCT06081387 | sex | ALL | MALE | 13 | Female subjects | rule |
| NCT06100172 | sex | ALL | MALE | 19 | Females | rule |
| NCT06129474 | age_max | unbounded | < 75 years | 41 | Age of 75 years and older | rule |
| NCT06137378 | sex | ALL | FEMALE | MALE | 9 | 12 | 14 | Male participants: / Female participants / A female participant | rule | rule | rule |
| NCT06146257 | sex | ALL | FEMALE | 17 | Female Participants | low_confidence |
| NCT06151743 | sex | ALL | MALE | 14 | Male | low_confidence |
| NCT06152302 | age_max | 1 years | < 12 years | 7 | Age less than 12 years | rule |
| NCT06155708 | sex | ALL | FEMALE | 3 | All female participants | low_confidence |
| NCT06159634 | sex | ALL | MALE | 13 | woman | rule |
| NCT06161025 | sex | ALL | MALE | 92 | Female who is pregnant | rule |
| NCT06164613 | age_max | 45 years | < 18 years | 7 | under 18 years of age | rule |
| NCT06171607 | sex | FEMALE | FEMALE | MALE | 5 | 15 | 21 | Female / Women / Women | rule | rule | rule |
| NCT06177964 | sex | ALL | MALE | 24 | Females | rule |
| NCT06178198 | sex | ALL | MALE | 37 | Women | rule |
| NCT06182657 | sex | ALL | MALE | 16 | Female patients | rule |
| NCT06183437 | age_min | 18 years | >= 70 years | 15 | 19 | 50-59 years / 70-79 years | low_confidence | low_confidence |
| NCT06183437 | age_max | unbounded | <= 59 years | 15 | 19 | 50-59 years / 70-79 years | low_confidence | low_confidence |
| NCT06183437 | sex | ALL | FEMALE | MALE | 19 | 19 | Female: NT-proBNP ≤743 pg/ml, BNP ≤208 pg/ml / Male: NT-proBNP ≤763 pg/ml, BNP ≤214 pg/ml | low_confidence | low_confidence |
| NCT06184295 | age_max | 65 years | <= 5 years | 5 | 6 | 29 | 18 and 65 / not more than 5 years post injury / 18 and 65 | rule | low_confidence | rule |
| NCT06185205 | age_min | 45 years | >= 70 years | 5 | 14 | Age 45-79 / ≥70 years of age | rule | rule |
| NCT06193369 | age_max | 40 years | <= 39 years | 3 | 4 | Are 18-40 years old / between the ages of 15-39 years old | rule | low_confidence |
| NCT06195345 | age_min | 0 years | >= 0.4791 years | 5 | 11 | Between birth / Preterm infants less than 25 weeks | rule | low_confidence |
| NCT06198699 | age_min | 20 years | >= 50 years | 6 | 21 | 50 years or older / 20 years or older | rule | rule |
| NCT06207812 | age_max | unbounded | <= 20 years | 7 | Participants older than 20 years of age | rule |
| NCT06208709 | sex | ALL | MALE | 20 | Women | rule |
| NCT06209346 | sex | FEMALE | FEMALE | MALE | 3 | 18 | Women / Women | rule | low_confidence |
| NCT06212336 | age_max | unbounded | < 12 years | 20 | 49 | Age ≥ 18 years old / Age ≥ 12 years old | rule | rule |
| NCT06239272 | age_max | 30 years | < 16 years | 5 | 61 | Patients must be 1-30 years / patients < 16 years of age | rule | rule |
| NCT06244472 | age_max | 70 years | <= 40 years | 5 | 27 | Age 18 to 70 / aged from 18 to 40 | rule | rule |
| NCT06244472 | sex | ALL | MALE | 27 | Male | rule |
| NCT06247397 | age_min | 18 years | >= 40 years | 3 | Age 40 years or older | rule |
| NCT06252220 | age_min | 18 years | >= 55 years | 4 | 16 | ≥18 / Age of ≥55 years | rule | rule |
| NCT06253715 | age_min | 0 years | >= 0.25 years | 34 | less than 3 months of age at Entry | low_confidence |
| NCT06260956 | age_max | unbounded | <= 0.9993 years | 17 | through 365 days (12 months) | rule |
| NCT06267183 | sex | ALL | MALE | 22 | Female subjects | rule |
| NCT06270706 | sex | ALL | FEMALE | 10 | A female participant | rule |
| NCT06271291 | age_min | 18 years | >= 50 years | 5 | Age: 50 or older | rule |
| NCT06274164 | age_min | 0.0833 years | >= 5 years | 7 | 14 | Age between 1 month to 60 years old / Age between 5 years to 80 years | rule | rule |
| NCT06274164 | age_max | 80 years | <= 60 years | 7 | 14 | Age between 1 month to 60 years old / Age between 5 years to 80 years | rule | rule |
| NCT06280807 | age_min | 8 years | >= 40 years | 6 | 35 | 44 | Age >8 years / less than 18 years of age / Age 40 - 62 years | rule | rule | rule |
| NCT06280807 | age_max | 99 years | <= 62 years | 44 | Age 40 - 62 years | rule |
| NCT06280807 | sex | ALL | FEMALE | 43 | Female | rule |
| NCT06305676 | age_min | 18 years | >= 35 years | 5 | 9 | Aged at least 18 years / Aged at least 35 years | rule | rule |
| NCT06307925 | sex | ALL | MALE | 32 | Females who are pregnant | rule |
| NCT06313333 | age_max | unbounded | <= 18 years | 3 | Age 18 years | rule |
| NCT06315738 | age_min | 0.0383 years | >= 0.4216 years | 3 | 16 | Infants born from ≥22 weeks gestational age / Infants | low_confidence | low_confidence |
| NCT06315738 | age_max | 0.1533 years | <= 0.7666 years | 3 | 3 | up to and including 40 weeks gestational age / up to 40 weeks postmenstrual age | low_confidence | low_confidence |
| NCT06332521 | age_max | 0.011 years | < 0.7091 years | 4 | < 37 weeks | low_confidence |
| NCT06335407 | sex | ALL | MALE | 18 | Females who are pregnant | rule |
| NCT06335667 | sex | ALL | MALE | 16 | Female patient | rule |
| NCT06336902 | age_min | 18 years | >= 45 years | 5 | 23 | ≥ 18 years of age / ≥ 45 years of age | rule | rule |
| NCT06337474 | sex | ALL | MALE | 28 | Females | rule |
| NCT06337864 | sex | ALL | MALE | 14 | A female | rule |
| NCT06338995 | age_max | unbounded | < 18 years | 11 | <18 years of age | rule |
| NCT06338995 | sex | ALL | MALE | 37 | Female participant | rule |
| NCT06349642 | sex | ALL | FEMALE | 42 | Female subjects | rule |
| NCT06351475 | age_max | 80 years | <= 75 years | 10 | Adults >75 years old | low_confidence |
| NCT06361485 | sex | ALL | MALE | 30 | Female participants | low_confidence |
| NCT06361537 | age_min | 2 years | >= 18 years | 3 | at least 18 years of age | low_confidence |
| NCT06362837 | age_max | unbounded | < 5 years | 5 | 17 | 24 | 15-49 y of age / 10-19 years / 0-5.9, 6-23.9, or 24-59.9 months | rule | rule | low_confidence |
| NCT06367725 | age_max | 17 years | <= 17.9 years | 4 | Age 1-17.9 years | rule |
| NCT06371729 | sex | ALL | MALE | 17 | Female participant | rule |
| NCT06380504 | age_max | 5 years | <= 4.9167 years | 3 | Child 6-59 months of age | rule |
| NCT06381674 | sex | ALL | MALE | 21 | female | low_confidence |
| NCT06385834 | age_min | 17 years | >= 18 years | 3 | Between 18 and 75-years-old | rule |
| NCT06389539 | sex | FEMALE | MALE | 26 | Women | rule |
| NCT06392906 | age_min | 18 years | >= 35 years | 7 | aged 35 years or older | rule |
| NCT06395285 | sex | ALL | MALE | 13 | Females | low_confidence |
| NCT06406725 | age_min | 0.0027 years | >= 0 years | 3 | Age 0 to 18 years | rule |
| NCT06409585 | sex | ALL | MALE | 71 | Women | rule |
| NCT06410352 | age_max | 65 years | <= 55 years | 5 | 13 | 35-55 years old / age >56 years old | rule | rule |
| NCT06413004 | sex | ALL | MALE | 17 | Female patients | rule |
| NCT06420063 | age_min | 6 years | > 0.5 years | 4 | Age older than 6 months | rule |
| NCT06424665 | sex | ALL | MALE | 21 | Female patients | rule |
| NCT06426147 | age_min | 0 years | >= 0.0833 years | 5 | 1m-<60 months of age | rule |
| NCT06427408 | age_max | 50 years | <= 0.2875 years | 3 | 4 | Age 18 to 50 / between 11 and 15 weeks of amenorrhea | rule | low_confidence |
| NCT06429982 | age_min | 0.5 years | >= 0.7666 years | 15 | Below gestational age of 40 weeks | low_confidence |
| NCT06446713 | sex | ALL | MALE | 33 | Women | rule |
| NCT06448026 | sex | ALL | MALE | 47 | Female participants | rule |
| NCT06453447 | sex | ALL | FEMALE | 11 | identifies as female | rule |
| NCT06455319 | age_max | 35 years | < 0.2738 years | 3 | 4 | <= 35 / diagnosis of T1D for less than 100 days | rule | low_confidence |
| NCT06458374 | age_min | 50 years | > 60 years | 3 | 4 | > 50 years / > 60 years | rule | rule |
| NCT06458374 | sex | ALL | FEMALE | MALE | 3 | 4 | Male / Female | rule | rule |
| NCT06459310 | age_min | 18 years | >= 55 years | 4 | 4 | Age 55-65 / 18-28 | low_confidence | low_confidence |
| NCT06459310 | age_max | 65 years | <= 28 years | 4 | 4 | Age 55-65 / 18-28 | low_confidence | low_confidence |
| NCT06462417 | sex | ALL | FEMALE | 5 | Female subjects | rule |
| NCT06472115 | age_max | 11 years | <= 10 years | 3 | 6:0 to 10:11 years at the time of consent | rule |
| NCT06474598 | age_min | 18 years | >= 1 years | 6 | ≥1year at time of screening | low_confidence |
| NCT06474598 | age_max | 65 years | < 35 years | 3 | onset before the age of 35 | low_confidence |
| NCT06481163 | age_max | unbounded | < 60 years | 20 | Aged ≥ 60 years | rule |
| NCT06491615 | age_min | 0.0027 years | >= 18 years | 31 | Children under the age of 18 | rule |
| NCT06494878 | age_max | unbounded | < 18 years | 38 | 18 years of age | rule |
| NCT06502145 | sex | ALL | FEMALE | MALE | 16 | 25 | Female subjects / Male subjects | low_confidence | rule |
| NCT06505369 | sex | ALL | FEMALE | 14 | A female participant | low_confidence |
| NCT06505525 | age_min | 14 years | > 40 years | 5 | 7 | 15 | Female 14 years - 25 years / (>12 months) / Individuals over 40 years of age | low_confidence | low_confidence | rule |
| NCT06505525 | age_max | 40 years | <= 25 years | 5 | Female 14 years - 25 years | low_confidence |
| NCT06511297 | age_min | 18 years | >= 90 years | 5 | 10 | 15 | 20 | 25 | 27 | Age 18 - 35 years / Age 18 - 35 years / Age ≥ 60 years / Age ≥ 60 years / Age ≥ 90 / Age ≥ 90 years | rule | rule | rule | rule | rule | rule |
| NCT06511297 | age_max | unbounded | <= 35 years | 5 | 10 | 78 | Age 18 - 35 years / Age 18 - 35 years / Age ≥ 90 | rule | rule | rule |
| NCT06512571 | age_max | unbounded | < 50 years | 23 | <50 years of age | low_confidence |
| NCT06515821 | age_min | 18 years | >= 40 years | 6 | 15 | 23 | 31 | Subjects aged ≥18 years / Subjects aged ≥18 years / Subjects aged ≥18 years / Subjects aged ≥40 years | rule | rule | rule | rule |
| NCT06516575 | age_min | 18 years | >= 55 years | 5 | 9 | Be an adult between the age of 18 to 75 years / older (55+ years) | rule | rule |
| NCT06520904 | age_max | 65 years | <= 55 years | 3 | 3 | Men aged 18-55 years / women aged 18-65 years | low_confidence | low_confidence |
| NCT06545721 | sex | ALL | FEMALE | 3 | Women aged 18-45 years | rule |
| NCT06545760 | age_min | 0.0027 years | >= 16 years | 13 | 21 | 26 | 16+ years of age / 16+ years of age / 16+ years of age | low_confidence | rule | rule |
| NCT06561451 | sex | ALL | FEMALE | 3 | Age of women | rule |
| NCT06572384 | sex | ALL | FEMALE | 9 | A female participant | rule |
| NCT06572475 | sex | ALL | MALE | 12 | Females who are pregnant | rule |
| NCT06576830 | sex | ALL | FEMALE | 7 | post pubescent females | low_confidence |
| NCT06578507 | sex | ALL | MALE | 22 | Female patients | rule |
| NCT06580158 | age_min | 60 years | >= 59 years | 7 | < 59 years of age | rule |
| NCT06585631 | age_max | 29 years | <= 24 years | 5 | 14 | 32 | 15-24 years old / 15-29 years old / >29 years old | rule | rule | low_confidence |
| NCT06590727 | age_max | unbounded | < 0 years | 9 | 0 to 17 years old | rule |
| NCT06600958 | age_max | unbounded | < 18 years | 12 | Age ≥ 18 years | rule |
| NCT06601933 | sex | ALL | FEMALE | 5 | Females need to be post-menopausal | low_confidence |
| NCT06602934 | age_min | 18 years | >= 80 years | 41 | Age <80 years old | rule |
| NCT06606119 | age_min | 18 years | >= 55 years | 5 | 25 | All adults (age ≥18) / All adults (age ≥55) | rule | rule |
| NCT06609889 | sex | ALL | FEMALE | 7 | females | rule |
| NCT06610201 | age_max | unbounded | < 70 years | 5 | < 70 years | rule |
| NCT06612229 | age_max | unbounded | < 18 years | 3 | Age under 18 years | rule |
| NCT06615102 | age_min | 18 years | > 70 years | 8 | 11 | age > 70 years / Adult ≥ 18 years | low_confidence | rule |
| NCT06617949 | age_max | 40 years | <= 35 years | 3 | age 18-35 | rule |
| NCT06619327 | age_min | 18 years | > 65 years | 4 | ADRD symptom onset after age 65 | low_confidence |
| NCT06624709 | age_min | 0.0383 years | >= 0.5366 years | 3 | 5 | Premature babies between 28 0/7WA / Age of 2 weeks | low_confidence | rule |
| NCT06627712 | age_min | 18 years | >= 15 years | 12 | aged 15-49 years | rule |
| NCT06627712 | age_max | 65 years | <= 49 years | 12 | aged 15-49 years | rule |
| NCT06630130 | age_min | 19 years | > 50 years | 4 | 28 | ≥ 19 years of age / aged more than 50 years | rule | rule |
| NCT06630130 | sex | ALL | FEMALE | 28 | Post-menopausal women | rule |
| NCT06633016 | sex | ALL | MALE | 23 | Females who are pregnant | low_confidence |
| NCT06634394 | age_min | 18 years | >= 75 years | 8 | ≥75 years of age | rule |
| NCT06640764 | age_max | 85 years | <= 75 years | 8 | aged 18 to 75 years | rule |
| NCT06644755 | sex | ALL | FEMALE | 25 | A female participant of childbearing potential | rule |
| NCT06647953 | age_max | 21 years | < 0.5 years | 3 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 21 years of age or younger / Age: 1 month to < 6 months / < 1 year / Age: 1 to < 2 years / Age: 2 to < 6 years / Age: 6 to < 10 years / Age: 10 to < 13 years / Age: 13 to < 16 years | rule | rule | low_confidence | rule | low_confidence | low_confidence | low_confidence | rule |
| NCT06651177 | age_min | 18 years | >= 55 years | 3 | 13 | 14 | Must be ≥18 years of age / ≥ 55 years old / ≥ 55 years old | rule | low_confidence | rule |
| NCT06652438 | sex | ALL | FEMALE | 30 | Female patient | low_confidence |
| NCT06654349 | age_max | unbounded | <= 75 years | 5 | Age 18-75 years | rule |
| NCT06655441 | sex | ALL | MALE | 14 | Females | rule |
| NCT06660693 | age_max | 64 years | <= 65 years | 13 | Patients > 65 years of age | rule |
| NCT06662045 | age_max | 6 years | <= 2 years | 3 | Children aged 6 to 24 months | rule |
| NCT06662357 | age_max | 18 years | < 17.5 years | 3 | 3 | 10 | 3 through 18 years / 17½ years maximum at time of enrollment / Subjects over 17.5 years | rule | rule | rule |
| NCT06662994 | age_min | 21 years | >= 18 years | 5 | ≥18 years of age | low_confidence |
| NCT06664710 | age_min | 12 years | >= 18 years | 6 | 18 years of age or older | rule |
| NCT06669702 | age_max | unbounded | <= 65 years | 25 | Aged between 18 years old and 65 years old | rule |
| NCT06669702 | sex | ALL | MALE | 16 | 36 | Female participants / Female participants | rule | rule |
| NCT06675422 | sex | ALL | MALE | 25 | Women | rule |
| NCT06677554 | sex | FEMALE | MALE | 17 | 23 | Woman / Women | low_confidence | low_confidence |
| NCT06678269 | sex | ALL | MALE | 36 | Females | rule |
| NCT06678672 | age_min | 18 years | > 55 years | 17 | ages 18-55 | rule |
| NCT06678672 | age_max | unbounded | < 18 years | 17 | ages 18-55 | rule |
| NCT06679101 | sex | ALL | FEMALE | MALE | 17 | 29 | Male participants: / Female participants | rule | rule |
| NCT06679140 | age_min | 12 years | >= 75 years | 7 | 8 | 9 | 50 to 64 years of age / 65 to 74 years of age / participants 75 years of age or older | rule | rule | rule |
| NCT06679140 | age_max | unbounded | <= 64 years | 7 | 8 | 50 to 64 years of age / 65 to 74 years of age | rule | rule |
| NCT06679270 | sex | ALL | MALE | 20 | For females only | rule |
| NCT06697951 | age_min | 0 years | > 0.5749 years | 3 | > 30weeks | low_confidence |
| NCT06699849 | age_min | 12 years | >= 18 years | 5 | 6 | 18 years of age / 12 to less than (<) 18 years of age | rule | rule |
| NCT06699849 | age_max | unbounded | < 18 years | 6 | 12 to less than (<) 18 years of age | rule |
| NCT06704555 | age_max | 70 years | <= 75 years | 6 | Age 18-75 years | rule |
| NCT06715046 | age_max | unbounded | <= 17 years | 7 | can not be 17 years old or yunger | rule |
| NCT06719089 | age_max | unbounded | <= 70 years | 6 | aged between 18 and 70 years old | rule |
| NCT06719739 | age_min | 20 years | > 40 years | 4 | Age > 40 years | rule |
| NCT06729710 | age_min | 18 years | > 65 years | 12 | Age between 18 and 65 years | rule |
| NCT06729710 | age_max | 65 years | < 18 years | 12 | Age between 18 and 65 years | rule |
| NCT06730308 | age_max | 75 years | <= 70 years | 6 | Between the ages of 18 and 70 years | rule |
| NCT06731881 | sex | ALL | MALE | 26 | Female patients | rule |
| NCT06750419 | sex | ALL | MALE | 24 | Women | rule |
| NCT06752928 | sex | ALL | MALE | 16 | Female subjects | rule |
| NCT06753669 | age_min | 1 years | >= 18 years | 5 | 11 | Age >=18 / Aged >=12 | rule | rule |
| NCT06753669 | age_max | 45 years | <= 4 years | 11 | <=48 months | rule |
| NCT06757244 | sex | ALL | FEMALE | 12 | A female participant | rule |
| NCT06762210 | age_min | 21 years | >= 18 years | 3 | Adults aged 18-65 years | rule |
| NCT06762626 | sex | FEMALE | FEMALE | MALE | 4 | 5 | 11 | 14 | 16 | Women / Body mass index of women / Women / Women / Women | rule | rule | rule | rule | rule |
| NCT06763848 | sex | ALL | MALE | 12 | Women | rule |
| NCT06767631 | age_min | 40 years | >= 18 years | 4 | At least 18 years of age | rule |
| NCT06769490 | sex | ALL | MALE | 24 | Female subjects | rule |
| NCT06770153 | sex | ALL | MALE | 17 | female | rule |
| NCT06770439 | sex | ALL | MALE | 41 | Female subjects | rule |
| NCT06780176 | age_max | unbounded | < 18 years | 9 | less than 18 years of age | low_confidence |
| NCT06786949 | sex | FEMALE | FEMALE | MALE | 5 | 10 | 11 | Female gender / Women / Women | rule | low_confidence | rule |
| NCT06787456 | sex | ALL | MALE | 12 | Females | rule |
| NCT06787482 | age_max | unbounded | <= 65 years | 3 | Adults aged 18-65 years | rule |
| NCT06788769 | age_min | 0.0027 years | >= 0 years | 3 | Infants aged 0 to 2 years | rule |
| NCT06791343 | sex | ALL | MALE | 10 | Women under 18 or over 45 years old. | low_confidence |
| NCT06793397 | age_max | 85 years | < 60 years | 5 | 6 | Age18 to 85 years / The first MDD episode must have occurred prior to age 60 | rule | rule |
| NCT06795451 | age_max | 60 years | <= 2 years | 3 | 7 | 18 to 60 yrs. / ≤ 2 yrs. | rule | low_confidence |
| NCT06797206 | age_max | unbounded | < 1 years | 16 | 23 | Less than 12 months of age / Age three to six years | rule | rule |
| NCT06800430 | sex | ALL | MALE | 19 | Females of child-bearing age | rule |
| NCT06800703 | age_min | 21 years | > 60 years | 30 | 51 | 72 | Between ages 21-60 years old / Between ages 21-60 years old / Between ages 21-60 years old | rule | rule | rule |
| NCT06800703 | age_max | 60 years | < 21 years | 30 | 51 | 72 | Between ages 21-60 years old / Between ages 21-60 years old / Between ages 21-60 years old | rule | rule | rule |
| NCT06801327 | sex | ALL | MALE | 19 | Women | rule |
| NCT06803251 | age_max | unbounded | <= 18 years | 6 | Age 18 years | rule |
| NCT06813521 | age_min | 18 years | > 60 years | 4 | 32 | from 18 to 60 years old / from 18 to 60 years old | rule | rule |
| NCT06813521 | age_max | 60 years | < 18 years | 4 | 32 | from 18 to 60 years old / from 18 to 60 years old | rule | rule |
| NCT06813521 | sex | ALL | MALE | 56 | Female subject | rule |
| NCT06815029 | sex | ALL | MALE | 45 | Females only | rule |
| NCT06817889 | age_min | 18 years | >= 40 years | 3 | 16 | Aged ≥ 18 years / Age ≥ 40 years | rule | rule |
| NCT06818552 | age_max | unbounded | <= 18 years | 6 | Age 18 years | rule |
| NCT06822400 | age_max | 0.5 years | <= 0.0767 years | 3 | Full-term neonates aged ≤28 days | low_confidence |
| NCT06826859 | age_max | 55 years | < 0.3066 years | 3 | 6 | gestational age <16 0/7 weeks / Age 16-55 years old | low_confidence | rule |
| NCT06828107 | sex | ALL | MALE | 12 | Female patients | rule |
| NCT06828887 | sex | ALL | MALE | 35 | Female subjects | rule |
| NCT06834100 | age_min | 3 years | >= 14 years | 3 | 7 | aged 3-55 years / 14-55 years old inclusive | rule | rule |
| NCT06839482 | age_max | 85 years | <= 90 years | 4 | Age 18-90 years | rule |
| NCT06840704 | sex | ALL | MALE | 26 | Female subjects | rule |
| NCT06841406 | sex | ALL | MALE | 25 | Females | rule |
| NCT06841575 | age_min | 0.0833 years | > 18 years | 5 | 10 | more than 18 years of age / more than 18 years of age | rule | rule |
| NCT06844071 | age_max | 18 years | <= 17 years | 6 | aged 12 to 17 years | rule |
| NCT06845046 | age_max | 80 years | <= 20 years | 7 | age = 20 yrs | rule |
| NCT06845839 | sex | ALL | MALE | 48 | Females who are pregnant | low_confidence |
| NCT06845904 | sex | ALL | MALE | 32 | Women who are pregnant | rule |
| NCT06853015 | sex | ALL | MALE | 19 | females | rule |
| NCT06853951 | age_min | 1 years | >= 2 years | 5 | Age 2-18 years | rule |
| NCT06855745 | sex | ALL | FEMALE | 13 | A female participant | rule |
| NCT06868433 | sex | ALL | FEMALE | 24 | Female subjects of childbearing age | low_confidence |
| NCT06868979 | age_max | 60 years | <= 35 years | 7 | 15 | 24 | 32 | 40 | ≥ 5 to ≤ 35 years old / aged > 5 to < 60 years / ≥ 5 to ≤ 35 years old / ≥ 5 to ≤ 35 years old / aged > 5 to < 60 years | rule | rule | rule | rule | rule |
| NCT06868979 | sex | ALL | FEMALE | MALE | 5 | 14 | 22 | 31 | 39 | male / female CTD patients / male / male / female | rule | low_confidence | rule | rule | low_confidence |
| NCT06870578 | age_max | unbounded | <= 11 years | 4 | Age 9-11y | rule |
| NCT06871384 | age_max | 74 years | <= 75 years | 7 | Men or women >75 years old | rule |
| NCT06873945 | age_min | 12 years | >= 18 years | 5 | 37 | 18 years of age or older at screening / 12 to <18 years of age | rule | rule |
| NCT06873945 | age_max | unbounded | < 12 years | 37 | 12 to <18 years of age | rule |
| NCT06878729 | age_max | unbounded | < 18 years | 10 | 18 years of age | rule |
| NCT06880224 | sex | ALL | MALE | 6 | Male birth sex | rule |
| NCT06883344 | age_min | 18 years | >= 1 years | 4 | Known diagnosis of type 1 diabetes ≥ 1 year | low_confidence |
| NCT06885853 | sex | ALL | MALE | 3 | Men | rule |
| NCT06889753 | age_max | 65 years | <= 60 years | 3 | between 45-60 years of age | rule |
| NCT06891443 | age_min | 6 years | >= 18 years | 4 | 4 | Adults: >=18 years / Minors: 6 to <18 years | low_confidence | low_confidence |
| NCT06891443 | age_max | unbounded | < 18 years | 4 | Minors: 6 to <18 years | low_confidence |
| NCT06891898 | sex | ALL | FEMALE | 10 | For females | rule |
| NCT06899594 | sex | ALL | FEMALE | MALE | 40 | 41 | For men / For women | low_confidence | low_confidence |
| NCT06905197 | sex | ALL | MALE | 29 | Women | rule |
| NCT06905262 | age_min | 18 years | >= 80 years | 4 | 8 | Age ≥18 years / Age ≥80 years | rule | rule |
| NCT06906445 | sex | ALL | MALE | 24 | females | rule |
| NCT06911749 | age_min | 1 years | > 18 years | 14 | 20 | Age > 18 years / Age < 1 year | rule | rule |
| NCT06911749 | age_max | unbounded | <= 18 years | 8 | Age ≤ 18 years | rule |
| NCT06914479 | age_min | 3 years | >= 26 years | 3 | 6 | Age 3 to 25 years / Age 26 to 39 years | rule | rule |
| NCT06914479 | age_max | 39 years | <= 25 years | 3 | 6 | Age 3 to 25 years / Age 26 to 39 years | rule | rule |
| NCT06915233 | sex | ALL | MALE | 26 | Females | rule |
| NCT06919003 | sex | ALL | MALE | 36 | Female participants | rule |
| NCT06921213 | age_min | 0 years | >= 0.6516 years | 16 | post-menstrual age (PMA) of 34-42 weeks | low_confidence |
| NCT06928545 | age_min | 22 years | >= 21 years | 3 | >21 years of age | low_confidence |
| NCT06929091 | age_max | unbounded | < 0.7091 years | 4 | Less than 37 weeks | low_confidence |
| NCT06930352 | age_min | 18 years | >= 75 years | 10 | 14 | ≥ 75 years of age / ≥ 18 to 74 years of age | rule | rule |
| NCT06930352 | age_max | unbounded | <= 74 years | 14 | ≥ 18 to 74 years of age | rule |
| NCT06930950 | age_min | 1 years | >= 0.5 years | 3 | Age 6 months - 17 years | rule |
| NCT06938763 | sex | ALL | MALE | 28 | Female | rule |
| NCT06940180 | sex | ALL | MALE | 37 | Women | rule |
| NCT06942429 | age_max | 17 years | <= 17.5 years | 3 | Aged 8.0 to 17.5 years | rule |
| NCT06946316 | sex | ALL | FEMALE | MALE | 3 | 4 | Women / Men | low_confidence | rule |
| NCT06949436 | sex | ALL | MALE | 17 | Females | rule |
| NCT06950983 | age_min | 15 years | >= 18 years | 5 | age 18-39 | rule |
| NCT06950983 | age_max | unbounded | <= 39 years | 5 | age 18-39 | rule |
| NCT06955611 | age_max | unbounded | < 18 years | 7 | <18 years | low_confidence |
| NCT06958874 | age_min | 35 years | >= 18 years | 3 | Adults aged 18 years or older | rule |
| NCT06959615 | sex | ALL | MALE | 17 | Females who are pregnant | rule |
| NCT06965426 | age_max | unbounded | <= 50 years | 3 | Adult patients 18-50 years old | rule |
| NCT06970925 | age_max | unbounded | <= 90 years | 11 | Age >90 years | rule |
| NCT06976671 | sex | ALL | FEMALE | 20 | Female participants | rule |
| NCT06980428 | age_max | 70 years | <= 65 years | 13 | aged 18 to 65 years | rule |
| NCT06982105 | age_min | 0.1667 years | >= 0.1643 years | 3 | 60 days to 18 years of age | rule |
| NCT06985485 | age_min | 15 years | >= 60 years | 3 | aged ≥60 years | rule |
| NCT06986070 | sex | ALL | FEMALE | MALE | 4 | 6 | 15 | Female participants / A female participant / Male participants: | rule | rule | rule |
| NCT06992076 | age_max | unbounded | < 18 years | 7 | 12 to less than 18 years | low_confidence |
| NCT06995040 | age_max | unbounded | < 75 years | 7 | before 75-year old | low_confidence |
| NCT06996756 | sex | ALL | MALE | 25 | Females | rule |
| NCT07001618 | sex | ALL | FEMALE | 12 | A female participant | rule |
| NCT07003737 | age_min | 18 years | > 35 years | 9 | Age > 35 years | rule |
| NCT07007078 | sex | ALL | FEMALE | 4 | For female patients | low_confidence |
| NCT07008950 | age_max | 15 years | <= 24 years | 7 | between the ages of 15 - 24 years | rule |
| NCT07012161 | sex | FEMALE | FEMALE | MALE | 3 | 5 | 15 | 17 | Women / Women / Women younger than 18 or older than 50 years. / Women | rule | rule | low_confidence | low_confidence |
| NCT07013591 | age_min | 18 years | >= 65 years | 3 | 7 | Age ≥18 years / Age ≥65 years | rule | rule |
| NCT07017673 | sex | ALL | FEMALE | 19 | Female participants | rule |
| NCT07021664 | age_min | 35 years | >= 45 years | 8 | Women aged 45 to 65 | rule |
| NCT07024316 | sex | ALL | FEMALE | 5 | Female participants | rule |
| NCT07028593 | age_min | 40 years | >= 45 years | 4 | Aged 45 to 80 years | rule |
| NCT07030920 | age_min | 18 years | >= 40 years | 3 | 40 years or older | low_confidence |
| NCT07034794 | sex | ALL | FEMALE | 4 | Females not of child-bearing potential | rule |
| NCT07036770 | sex | ALL | MALE | 20 | Female | rule |
| NCT07038746 | sex | ALL | FEMALE | 5 | For females of child-bearing potential | rule |
| NCT07039175 | age_max | unbounded | <= 18 years | 6 | Age 18 years | rule |
| NCT07043322 | age_min | 20 years | >= 18 years | 3 | Age between 18-38 years | rule |
| NCT07043322 | age_max | 35 years | <= 38 years | 3 | Age between 18-38 years | rule |
| NCT07045571 | age_max | unbounded | <= 80 years | 5 | Age range between 18 and 80 years old | rule |
| NCT07047690 | age_max | unbounded | <= 1.5 years | 25 | disease duration >18months | low_confidence |
| NCT07047690 | sex | ALL | FEMALE | 19 | Female participants | low_confidence |
| NCT07056556 | age_max | unbounded | <= 75 years | 5 | ≤75 years (Phase Ia) | low_confidence |
| NCT07059650 | sex | ALL | MALE | 44 | Women | rule |
| NCT07063212 | age_max | unbounded | <= 50 years | 46 | Age ≤ 50 years | rule |
| NCT07063212 | sex | ALL | FEMALE | MALE | 28 | 79 | Female patients / Female patients | rule | rule |
| NCT07070102 | age_min | 0.0027 years | >= 0 years | 3 | aged 0 to 15 years | low_confidence |
| NCT07070843 | age_min | 0.0493 years | >= 18 years | 3 | Age 18 years or older | rule |
| NCT07072624 | sex | ALL | MALE | 9 | Females of childbearing age | low_confidence |
| NCT07083336 | age_max | unbounded | <= 75 years | 4 | Age between 18 and 75 years | rule |
| NCT07083401 | sex | ALL | MALE | 11 | Female subjects | rule |
| NCT07085507 | age_max | 65 years | <= 60 years | 5 | 12 | Age 18-65 / Age 18-60 | rule | rule |
| NCT07094724 | age_min | 18 years | >= 60 years | 8 | Age ≥60 years | rule |
| NCT07096778 | sex | ALL | MALE | 19 | Female patients | rule |
| NCT07096934 | age_max | 80 years | <= 0.9966 years | 3 | 7 | aged 18 to 80 years inclusive / 12 to 52 weeks | rule | low_confidence |
| NCT07100067 | sex | ALL | MALE | 21 | Female subjects | rule |
| NCT07101926 | sex | ALL | MALE | 3 | Male Patient | rule |
| NCT07103993 | age_min | 18 years | >= 1 years | 11 | ≥ 1-year post-injury | low_confidence |
| NCT07104331 | sex | ALL | FEMALE | 17 | Female patient | low_confidence |
| NCT07107516 | sex | ALL | FEMALE | 7 | Female participants | rule |
| NCT07109219 | age_min | 12 years | >= 16 years | 5 | 6 | 16 years old in Module 1 / 12 years old | low_confidence | low_confidence |
| NCT07109219 | age_max | unbounded | <= 12 years | 6 | 12 years old | low_confidence |
| NCT07109375 | sex | ALL | MALE | 12 | Female subjects | rule |
| NCT07118241 | age_max | 80 years | <= 75 years | 4 | Are 18-75 years | rule |
| NCT07118254 | age_max | 75 years | <= 80 years | 4 | 18-80 years of age | rule |
| NCT07123727 | sex | ALL | MALE | 14 | For male participants | low_confidence |
| NCT07126236 | sex | ALL | MALE | 61 | Females who are pregnant | rule |
| NCT07126964 | age_max | unbounded | <= 18 years | 3 | Age of 18 years | rule |
| NCT07134842 | sex | ALL | MALE | 46 | Women | rule |
| NCT07135401 | sex | ALL | MALE | 17 | Subjects who are female | rule |
| NCT07137767 | age_min | 40 years | >= 25 years | 3 | Adults aged 25 to 75 years | rule |
| NCT07137767 | age_max | 65 years | <= 75 years | 3 | Adults aged 25 to 75 years | rule |
| NCT07142252 | age_min | 8 years | >= 18 years | 4 | 8 | Age ≥ 8 and ≤ 45 years / Participants ≥ 18 years old | rule | rule |
| NCT07145697 | age_min | 3 years | >= 1 years | 3 | Age range: 1 - 65 years old | rule |
| NCT07145736 | age_min | 5 years | >= 12 years | 9 | children under the age of 12 years | low_confidence |
| NCT07146607 | age_max | unbounded | < 18 years | 16 | 27 | Aged ≥18 years / Aged ≥18 years | rule | rule |
| NCT07148843 | sex | ALL | FEMALE | 7 | if female of childbearing potential | low_confidence |
| NCT07151534 | age_min | 10 years | >= 18 years | 4 | Aged 18 years or older | rule |
| NCT07154719 | sex | ALL | FEMALE | 9 | Female subjects | rule |
| NCT07164378 | sex | ALL | FEMALE | 14 | A woman | rule |
| NCT07168122 | age_max | 80 years | <= 60 years | 5 | 23 | ≤ 60 years old / Aged 18 to 80 years | rule | rule |
| NCT07168421 | age_min | 45 years | >= 75 years | 6 | 9 | age ≥ 45 years / age ≥ 75 years | rule | low_confidence |
| NCT07168642 | age_min | 18 years | >= 21 years | 7 | 34 | Age 18 years or older / Age 21 years or older | rule | rule |
| NCT07168642 | age_max | unbounded | <= 5 years | 23 | Age 5 years or younger | rule |
| NCT07169318 | sex | ALL | MALE | 42 | Female participant | rule |
| NCT07173257 | age_max | unbounded | < 18 years | 7 | 18 years old | rule |
| NCT07178288 | age_max | 60 years | < 18 years | 26 | adults (18-65 years) | rule |
| NCT07182981 | age_min | 7 years | > 18 years | 6 | 20 | aged 7-18 years / over the age of 18 | low_confidence | rule |
| NCT07182981 | age_max | unbounded | <= 18 years | 6 | aged 7-18 years | low_confidence |
| NCT07184996 | age_min | 16 years | >= 18 years | 3 | Participants aged ≥18 and ≤80 years of age at Screening | rule |
| NCT07185035 | sex | ALL | MALE | 20 | Females | rule |
| NCT07187531 | age_min | 5 years | >= 15 years | 4 | Males and females 15-40 years old | low_confidence |
| NCT07187531 | sex | ALL | FEMALE | 15 | Female participants | rule |
| NCT07192952 | age_max | 18 years | < 0.5 years | 4 | 5 | 7 | 15 | infants <6 months of age / infants <6 months of age / infants <6 months of age / children ≥2 years of age | rule | rule | low_confidence | low_confidence |
| NCT07193134 | age_min | 7 years | >= 18 years | 7 | 8 | 9 | Eighteen (18) years old or older / Twelve (12) years old or older / Seven (7) years old or older | rule | rule | rule |
| NCT07193134 | sex | ALL | MALE | 27 | Female candidate | rule |
| NCT07195253 | age_min | 0.4167 years | >= 0.25 years | 5 | Aged 6 months (±3 weeks) | low_confidence |
| NCT07196943 | age_max | 70 years | <= 75 years | 5 | Age between 40 and 75 years | rule |
| NCT07201805 | age_max | 0.4167 years | <= 0.3333 years | 5 | corrected age of 2 to 4 months | rule |
| NCT07209917 | sex | FEMALE | MALE | 11 | Women older than age 50 | rule |
| NCT07212868 | age_min | 18 years | > 65 years | 4 | 17 | ≥18 years old / within the age range of 18- 65 years | rule | low_confidence |
| NCT07212868 | age_max | 65 years | < 18 years | 4 | 17 | ≤65 / within the age range of 18- 65 years | rule | low_confidence |
| NCT07213986 | age_min | 21 years | > 1 years | 3 | more than one year | low_confidence |
| NCT07215663 | sex | ALL | MALE | 30 | Women | rule |
| NCT07215884 | age_max | 65 years | < 6 years | 4 | 6 | with onset before age 6 years / Ages of 18 to 65 years | low_confidence | rule |
| NCT07216430 | age_min | 0.4167 years | >= 0.5 years | 3 | 6 months (- 30 to +75 days) of age | low_confidence |
| NCT07216430 | age_max | 0.5833 years | <= 0.5 years | 3 | 6 months (- 30 to +75 days) of age | low_confidence |
| NCT07218510 | sex | ALL | MALE | 77 | Females only | rule |
| NCT07218549 | sex | ALL | FEMALE | 4 | Female subjects | low_confidence |
| NCT07219589 | sex | ALL | FEMALE | 9 | Female participants | rule |
| NCT07220785 | age_max | unbounded | < 12 years | 18 | <12 years of age | rule |
| NCT07222215 | age_min | 18 years | > 60 years | 8 | 36 | age ≥ 18 years / Age > 60 years | rule | low_confidence |
| NCT07223333 | age_min | 18 years | > 65 years | 5 | 31 | 18 to 55 years of age / 18 to 65 years of age | rule | rule |
| NCT07223333 | age_max | 65 years | < 18 years | 5 | 31 | 18 to 55 years of age / 18 to 65 years of age | rule | rule |
| NCT07224490 | age_max | 60 years | <= 45 years | 3 | 3 | ages 18-45 years / ages 18-60 years | low_confidence | low_confidence |
| NCT07224490 | sex | ALL | FEMALE | 5 | For women | low_confidence |
| NCT07227181 | age_min | 4 years | >= 18 years | 3 | 6 | Adults (18 years of age and older) / 4 - 17 years old | rule | rule |
| NCT07227181 | age_max | 99 years | <= 17 years | 6 | 4 - 17 years old | rule |
| NCT07230041 | age_max | unbounded | < 18 years | 5 | < 18 yo | low_confidence |
| NCT07231159 | age_min | 18 years | >= 55 years | 3 | 8 | 9 | Adult aged 18 or older / aged 40 to 74 years / aged 55 to 69 years | rule | low_confidence | rule |
| NCT07231159 | age_max | unbounded | <= 69 years | 8 | 9 | aged 40 to 74 years / aged 55 to 69 years | low_confidence | rule |
| NCT07231159 | sex | ALL | FEMALE | MALE | 8 | 9 | Women / Men | low_confidence | rule |
| NCT07234695 | age_max | unbounded | <= 18 years | 14 | over 18 years old | rule |
| NCT07237672 | age_max | 70 years | <= 65 years | 4 | Age 20-65 years | rule |
| NCT07238465 | sex | ALL | MALE | 21 | Post-menopausal women | low_confidence |
| NCT07239219 | sex | ALL | MALE | 14 | Women | rule |
| NCT07245264 | age_min | 18 years | >= 40 years | 4 | 13 | Adult patient ≥18 years / <40 years | rule | low_confidence |
| NCT07245264 | sex | ALL | MALE | 13 | woman | low_confidence |
| NCT07250906 | age_min | 11 years | > 14 years | 4 | 16 | Aged between 11 and 14 / older than 14 years | rule | low_confidence |
| NCT07250906 | age_max | 14 years | < 11 years | 4 | 16 | Aged between 11 and 14 / younger than 11 | rule | low_confidence |
| NCT07255300 | age_max | unbounded | <= 65 years | 3 | 30-65 years of age | rule |
| NCT07259590 | age_max | unbounded | <= 75 years | 4 | must be 18 - 75 years old | low_confidence |
| NCT07259707 | age_max | 59 years | <= 60 years | 4 | ≤ 60 years (at screening) | rule |
| NCT07260747 | age_max | 45 years | <= 25 years | 4 | between the ages of 18-25 | rule |
| NCT07261787 | age_max | 0.0082 years | < 0.5366 years | 3 | <28+0 weeks | low_confidence |
| NCT07263984 | sex | FEMALE | FEMALE | MALE | 3 | 9 | Women / Women | rule | low_confidence |
| NCT07264595 | sex | ALL | MALE | 28 | Women | rule |
| NCT07269509 | age_max | 65 years | <= 60 years | 8 | 26 | Age must be between 5 and 60 years old / age is not between 5 years old and 65 years old | rule | low_confidence |
| NCT07271355 | sex | ALL | MALE | 87 | Females only | rule |
| NCT07275918 | age_max | 65 years | <= 55 years | 6 | 7 | aged 18-55 years old / aged 18-65 years old | low_confidence | rule |
| NCT07278843 | age_min | 3 years | >= 18 years | 3 | 11 | Be at least 3 years old / Age between 18 and 75 years | rule | rule |
| NCT07282171 | age_max | 45 years | <= 0.6708 years | 5 | 6 | aged 18 to 45 years / and 35 weeks 6/7 days | rule | low_confidence |
| NCT07284563 | sex | ALL | FEMALE | 5 | For female participants | low_confidence |
| NCT07286370 | age_min | 0.115 years | >= 0.5 years | 6 | aged 6 months (±2 weeks) | low_confidence |
| NCT07286565 | age_max | unbounded | < 4 years | 13 | Age < 4 years | rule |
| NCT07287033 | age_min | 12 years | >= 18 years | 5 | 13 | between 18 to 55 years of age / between 12 to 55 years of age | rule | rule |
| NCT07287137 | age_min | 18 years | > 65 years | 3 | 7 | 18-79 years old / Age > 65 years old | rule | rule |
| NCT07287293 | age_max | unbounded | <= 90 years | 3 | Adults aged 18-90 years | rule |
| NCT07292610 | age_max | 24 years | <= 25 years | 5 | between 18 and 25 years old | rule |
| NCT07292961 | age_min | 7 years | > 18 years | 6 | 21 | aged 7-18 years / over the age of 18 | low_confidence | rule |
| NCT07292961 | age_max | unbounded | <= 18 years | 6 | aged 7-18 years | low_confidence |
| NCT07299903 | age_min | 45 years | >= 40 years | 4 | between 40 and 60 years of age | rule |
| NCT07300150 | age_max | unbounded | <= 18 years | 3 | less than or equal to (>=) 18 years of age | low_confidence |
| NCT07309471 | age_min | 18 years | >= 25 years | 3 | Age between 25 and 65 years old | rule |
| NCT07309614 | sex | ALL | FEMALE | 27 | 29 | Female participants / A female participant | rule | rule |
| NCT07309692 | sex | FEMALE | MALE | 7 | Women | rule |
| NCT07315997 | age_min | 35 years | >= 40 years | 4 | Age 40- 79 | rule |
| NCT07318610 | age_min | 18 years | >= 75 years | 13 | Age ≥75 years | rule |
| NCT07322042 | sex | FEMALE | MALE | 13 | Not female | low_confidence |
| NCT07325162 | age_min | 18 years | >= 21 years | 4 | Minimally 21 years of age | rule |
| NCT07326033 | sex | ALL | MALE | 21 | Females | rule |
| NCT07330349 | age_min | 15 years | >= 14 years | 4 | Age 14 years or older | rule |
| NCT07330609 | age_min | 1.5 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07331272 | sex | ALL | MALE | 25 | Female subjects | rule |
| NCT07333378 | age_min | 0 years | >= 0.6516 years | 10 | younger than 34 weeks of gestation | low_confidence |
| NCT07333482 | age_min | 0 years | >= 0.6899 years | 3 | 5 | 0 to 3 months of age / at least 36 weeks gestation | rule | low_confidence |
| NCT07334210 | age_min | 20 years | >= 65 years | 5 | 22 | 26 | aged 65 to 90 years / aged 65 to 90 years / aged 20 to 50 years | low_confidence | low_confidence | low_confidence |
| NCT07334210 | age_max | 90 years | <= 50 years | 5 | 26 | aged 65 to 90 years / aged 20 to 50 years | low_confidence | low_confidence |
| NCT07334366 | age_min | 50 years | >= 55 years | 3 | Adults aged 55-85 years | rule |
| NCT07341464 | age_max | unbounded | <= 15 years | 3 | 1 -15 years | low_confidence |
| NCT07346976 | age_min | 0 years | >= 0.7091 years | 3 | gestational age of ≥ 37 weeks | low_confidence |
| NCT07351487 | age_max | 75 years | <= 70 years | 3 | aged 18-70 years | rule |
| NCT07356128 | age_min | 5 years | >= 18 years | 3 | 3 | aged 5-17 / aged 18+ years | low_confidence | low_confidence |
| NCT07356128 | age_max | unbounded | <= 17 years | 3 | aged 5-17 | low_confidence |
| NCT07358000 | age_max | unbounded | <= 70 years | 3 | aged 6 months to 70 years | rule |
| NCT07358260 | age_min | 0.75 years | >= 16 years | 9 | 24 | 57 | 58 | 59 | 60 | 61 | Age >=9 months / Age >=12 months / 2 year < 6 years / 6 years < 10 years / 10 years < 13 years / 13 years < 16 years / ≥16 years | rule | rule | low_confidence | rule | low_confidence | low_confidence | low_confidence |
| NCT07358260 | age_max | 30 years | < 6 years | 9 | 24 | 57 | 58 | 59 | 60 | <30 years / <30 years / 2 year < 6 years / 6 years < 10 years / 10 years < 13 years / 13 years < 16 years | rule | rule | low_confidence | rule | low_confidence | low_confidence |
| NCT07361172 | age_max | 16 years | <= 15 years | 3 | age (12-15) years | rule |
| NCT07364929 | age_min | 45 years | >= 50 years | 13 | aged 50 to 70 years | low_confidence |
| NCT07366970 | age_min | 35 years | >= 40 years | 3 | forty | low_confidence |
| NCT07369505 | sex | ALL | FEMALE | 5 | postmenopausal women | low_confidence |
| NCT07372898 | age_min | 0.0192 years | >= 0.6516 years | 8 | Infants born at <34 weeks gestation | low_confidence |
| NCT07372911 | age_max | unbounded | <= 25 years | 3 | 8 | Age 18-40 years / 18-25 y | rule | rule |
| NCT07384975 | sex | ALL | FEMALE | 9 | Female participants | rule |
| NCT07389057 | age_min | 0.25 years | >= 1 years | 3 | 13 | aged 3 months and above / less than 1 year old | rule | rule |
| NCT07392411 | age_min | 15 years | >= 18 years | 3 | 4 | Age Range: 18-75 years old / Age Range: 18-75 years old | rule | rule |
| NCT07393542 | sex | ALL | MALE | 39 | Female Subjects | rule |
| NCT07398859 | sex | ALL | MALE | 37 | Women | rule |
| NCT07400146 | age_min | 18 years | >= 8 years | 5 | 8 years of age or older | rule |
| NCT07406360 | age_min | 1.25 years | >= 4 years | 10 | 16 | 31 | between and including 4 and 6 years of age / between and including 15 months to 6 years of age / under 4 years of age | rule | rule | rule |
| NCT07412691 | sex | ALL | MALE | 27 | Female participants | rule |
| NCT07420959 | sex | ALL | FEMALE | 17 | Female participant is eligible | rule |
| NCT07423117 | age_min | 18 years | >= 19 years | 3 | aged ≥ 19 years (Korea) | low_confidence |
| NCT07431320 | age_min | 16 years | >= 18 years | 6 | 13 | Aged 18 years and older / Aged 16 years and older | rule | rule |
| NCT07435051 | age_max | unbounded | <= 65 years | 5 | aged 18 to 65 years | rule |
| NCT07435051 | sex | ALL | MALE | 21 | Females | rule |
| NCT07437742 | sex | FEMALE | MALE | 10 | women | rule |
| NCT07437963 | age_min | 1 years | >= 13 years | 3 | 71 | 72 | 73 | 74 | 75 | ≥ 1 year of age / Age: 1 to < 2 years / Age: 2 to < 6 years / Age: 6 to < 10 years / Age: 10 to < 13 years / Age: 13 to < 16 years | rule | rule | rule | rule | rule | low_confidence |
| NCT07437963 | age_max | 30 years | < 2 years | 3 | 71 | 72 | 73 | 74 | 75 | ≤ 30 years of age / 1 to < 2 years / Age: 2 to < 6 years / Age: 6 to < 10 years / Age: 10 to < 13 years / Age: 13 to < 16 years | rule | rule | rule | rule | rule | low_confidence |
| NCT07440862 | age_min | 25 years | >= 8 years | 12 | below 8 years | low_confidence |
| NCT07440862 | age_max | 40 years | <= 12 years | 12 | above 12 years | low_confidence |
| NCT07440862 | sex | FEMALE | FEMALE | MALE | 3 | 4 | 15 | Multigravida females / Women / Females | low_confidence | rule | low_confidence |
| NCT07441720 | age_max | 65 years | <= 75 years | 3 | Aged 12 to 75 years | rule |
| NCT07441876 | age_max | 17 years | < 11 years | 3 | aged ≥ 2 to < 11 years | low_confidence |
| NCT07444008 | age_max | 0.4167 years | <= 0.3333 years | 7 | to 4 months and 28 days | low_confidence |
| NCT07445334 | sex | ALL | MALE | 11 | Women | rule |
| NCT07449715 | age_min | 4 years | >= 16 years | 6 | 7 | 8 | Aged 16 years and older / Aged 4-15 years / aged 4 to 17 years | rule | rule | rule |
| NCT07449715 | age_max | unbounded | <= 15 years | 7 | 8 | Aged 4-15 years / aged 4 to 17 years | rule | rule |
| NCT07449793 | sex | ALL | MALE | 11 | Female subjects who is pregnant | rule |
| NCT07450547 | age_min | 12 years | >= 18 years | 10 | ≥18 years of age | rule |
| NCT07455994 | age_min | 1 years | >= 5 years | 9 | of less than 5 years' duration | low_confidence |
| NCT07457060 | age_min | 0.1533 years | >= 0.1667 years | 3 | 3 | Infants of 2 months old / aged 56-84 days | rule | rule |
| NCT07457060 | age_max | 0.23 years | <= 0.1667 years | 3 | 3 | Infants of 2 months old / aged 56-84 days | rule | rule |
| NCT07461259 | sex | ALL | MALE | 6 | Male and non-pregnant, non-lactating female | low_confidence |
| NCT07462715 | age_max | 67 years | <= 44 years | 6 | 18-44 years old | rule |
| NCT07463196 | age_max | 75 years | <= 65 years | 4 | aged between 18 and 65 years (inclusive) | low_confidence |
| NCT07464730 | age_min | 18 years | > 65 years | 9 | Age > 65 years | rule |
| NCT07467772 | age_min | 18 years | > 60 years | 11 | 80 | 86 | Age ≥18 years / Age > 60 years / Age ≥ 60 years | rule | rule | rule |
| NCT07467772 | sex | FEMALE | MALE | 107 | Female participants | rule |
| NCT07482085 | sex | ALL | MALE | 13 | Female participants | rule |
| NCT07482865 | age_max | unbounded | <= 19 years | 3 | aged 19 years old | rule |
| NCT07483515 | age_max | 75 years | <= 50 years | 5 | 18 | 21-50 years of age / 21-75 years of age | rule | rule |
| NCT07485452 | age_min | 18 years | >= 50 years | 7 | 35 | 18 years of age or older / aged 50 years or more | rule | low_confidence |
| NCT07485530 | age_min | 18 years | >= 20 years | 5 | 11 | 16 | aged between 18 and 35 years / Age between 20 and 65 years / between 18 and 45 years old | rule | rule | rule |
| NCT07485530 | age_max | 65 years | <= 35 years | 5 | 11 | 16 | aged between 18 and 35 years / Age between 20 and 65 years / between 18 and 45 years old | rule | rule | rule |
| NCT07485530 | sex | ALL | MALE | 5 | male pitchers | rule |
| NCT07488520 | age_min | 0 years | >= 18 years | 3 | 10 | Children aged 0 - 6 months old / Children | rule | low_confidence |
| NCT07491172 | sex | ALL | FEMALE | 7 | Female participants must be postmenopausal or surgically sterile. | low_confidence |
| NCT07491575 | sex | ALL | MALE | 24 | Female | rule |
| NCT07493668 | sex | ALL | FEMALE | MALE | 32 | 39 | Female subjects / Male subjects | rule | rule |
| NCT07500337 | age_min | 20 years | >= 18 years | 4 | Age 18-42 years | rule |
| NCT07501195 | age_min | 65 years | >= 90 years | 3 | 4 | 65 years or older / 90 years or older | rule | rule |
| NCT07503327 | age_min | 16 years | >= 18 years | 3 | between the ages of 18-65 | rule |
| NCT07507175 | age_min | 45 years | > 50 years | 3 | 16 | ages ranged between 45 and 55 years / Age > 50 years | rule | rule |
| NCT07512115 | sex | ALL | MALE | 13 | Females | rule |
| NCT07513051 | age_max | 0.1916 years | <= 0.6133 years | 5 | Neonates born at ≤ 32 weeks GA | low_confidence |
| NCT07524049 | age_max | unbounded | <= 16 years | 3 | 9 | aged 6-16 years / >16 years | rule | low_confidence |
| NCT07525271 | age_max | unbounded | < 18 years | 15 | Age >=18 years | rule |
| NCT07526350 | sex | ALL | FEMALE | 17 | Female subjects of childbearing potential | low_confidence |
| NCT07527221 | sex | ALL | FEMALE | 15 | Female volunteers | rule |
| NCT07530406 | age_max | unbounded | < 18 years | 16 | age ≥18 years | rule |
| NCT07534657 | sex | ALL | FEMALE | 10 | Females | rule |
| NCT07539454 | sex | ALL | MALE | 45 | Female patients | rule |
| NCT07544992 | sex | ALL | MALE | 39 | Females only | rule |
| NCT07546708 | age_min | 18 years | >= 50 years | 7 | 14 | 24 | 31 | Age 50 or older / Under age 50 / Age 18 or older / Under age 18 | rule | rule | rule | rule |
| NCT07547813 | sex | ALL | MALE | 18 | Females | rule |
| NCT07550777 | age_min | 50 years | >= 55 years | 3 | Age ≥ 55 years | rule |
| NCT07557056 | sex | ALL | FEMALE | 35 | Participants assigned female sex at birth | rule |
| NCT07562282 | age_max | 71 years | < 18 years | 7 | younger than 18 years of age | rule |
| NCT07568067 | age_max | 85 years | <= 80 years | 16 | Aged over 80 years | rule |
| NCT07569952 | age_min | 1.75 years | >= 21 years | 3 | Age between 21 and 60 years | rule |
| NCT07572357 | age_max | unbounded | <= 18 years | 3 | Age 18 years | rule |
| NCT07577661 | age_min | 18 years | >= 24 years | 35 | age<24 | rule |
| NCT07578584 | sex | ALL | MALE | 34 | Male | rule |
| NCT07588568 | age_max | 65 years | < 50 years | 3 | 67 | Age 18-65 years / 50 years of age and older | rule | rule |
| NCT07589387 | age_max | unbounded | < 18 years | 18 | not yet adults (minors) | low_confidence |
| NCT07590999 | age_min | 45 years | >= 1 years | 7 | at least 12 months post-natal | low_confidence |
| NCT07609108 | age_min | 23 years | >= 21 years | 3 | onset of signs and symptoms and a clinical diagnosis at ≥21 years of age | low_confidence |
| NCT07609108 | sex | ALL | MALE | 21 | Female participants | rule |
| NCT07613918 | age_max | 17 years | <= 17.5 years | 7 | 1 day to 17.5 years of age | rule |
| NCT07628712 | age_min | 18 years | >= 0.0833 years | 3 | for 1 month or more | low_confidence |
| NCT07629336 | age_max | 65 years | <= 55 years | 5 | 10 | between 18 and 55 years of age / ≤65 years of age | rule | rule |
| NCT07633288 | sex | ALL | FEMALE | 8 | Females of childbearing potential | rule |
| NCT07640425 | sex | ALL | MALE | 19 | Female participants | low_confidence |
| NCT07642752 | sex | ALL | MALE | 4 | Male participants only | rule |
| NCT07645248 | sex | ALL | FEMALE | 30 | A female participant | rule |
| NCT07653620 | age_min | 18 years | >= 45 years | 6 | 9 | 14 | 19 | Age 18-60 years / 18-35 years / 35-55 years / 45-60 years | rule | rule | low_confidence | low_confidence |
| NCT07653620 | age_max | 60 years | <= 35 years | 6 | 9 | 14 | 19 | Age 18-60 years / 18-35 years / 35-55 years / 45-60 years | rule | rule | low_confidence | low_confidence |
| NCT07653802 | age_min | 20 years | >= 18 years | 4 | 18-75 years | rule |
| NCT07653802 | age_max | 70 years | <= 75 years | 4 | 18-75 years | rule |
| NCT07654777 | sex | ALL | MALE | 33 | Females only | rule |
| NCT07656909 | age_min | 0.0027 years | >= 16 years | 6 | 15 | 16 | 17 | 18 | Patients must be 0 - 18 years of age / 0-5 years of age / 6-10 years of age / 11-15 years of age / 16-18 years of age | rule | rule | rule | rule | low_confidence |
| NCT07656909 | age_max | 18 years | <= 5 years | 6 | 15 | 16 | 17 | 18 | Patients must be 0 - 18 years of age / 0-5 years of age / 6-10 years of age / 11-15 years of age / 16-18 years of age | rule | rule | rule | rule | low_confidence |
| NCT07658274 | age_max | 35 years | <= 30 years | 3 | aged generally between 18 and 30 years | low_confidence |
| NCT07658833 | age_max | 75 years | <= 80 years | 3 | aged 18-80 years | rule |
| NCT07660354 | sex | ALL | MALE | 26 | Females | rule |
| NCT07661095 | sex | ALL | MALE | 54 | Female participant | rule |
| NCT07661329 | sex | ALL | MALE | 23 | Female subjects | rule |
| NCT07668323 | sex | ALL | MALE | 21 | Female patients | rule |
| NCT07670169 | age_max | unbounded | <= 85 years | 4 | Age 18 to 85 years | rule |
| NCT07672275 | age_min | 0 years | >= 0.4216 years | 16 | 22(+5)-27(+6) weeks | low_confidence |
| NCT07672275 | age_max | 0.4167 years | <= 0.5175 years | 16 | 22(+5)-27(+6) weeks | low_confidence |
| NCT07673887 | age_min | 18 years | >= 19 years | 26 | Participant is >= 19 years of age | rule |
| NCT07673887 | sex | ALL | FEMALE | 6 | 27 | 39 | Female participant / Female participant / Female participant | rule | rule | rule |
| NCT07676058 | age_max | 40 years | <= 0.6516 years | 3 | 4 | aged 20-40 years / gestational weeks 12-34 | rule | low_confidence |
| NCT07681973 | age_max | unbounded | < 18 years | 3 | Age less than 18 years-old | rule |
| NCT07682948 | sex | ALL | MALE | 46 | Female subjects | rule |
| NCT07683806 | sex | ALL | MALE | 38 | Females who are pregnant | rule |
| NCT07688746 | age_min | 0.0575 years | >= 0.6708 years | 4 | Current age of between 35-41 weeks PMA | low_confidence |
| NCT07688746 | age_max | 0.3833 years | <= 0.7858 years | 4 | Current age of between 35-41 weeks PMA | low_confidence |
| NCT07690813 | age_max | 47 years | <= 60 years | 3 | Age 18 to 60 years | rule |
| NCT07691450 | sex | ALL | MALE | 98 | Females only | rule |
| NCT07692191 | age_min | 18 years | >= 1 years | 4 | Spinal cord injury of at least one year duration | low_confidence |
| NCT07702890 | age_max | 75 years | <= 55 years | 6 | 13 | 19 | 25 | aged between 18-55 years / aged between 18-55 years / aged between 18-75 years / aged between 18-75 years | rule | rule | rule | rule |
| NCT07702890 | sex | ALL | MALE | 13 | Male participants | rule |
| NCT07721597 | age_max | 60 years | <= 55 years | 6 | 12 | Age between 18 and 55 years / Age between 18 and 60 years | rule | rule |
| NCT07721766 | sex | ALL | MALE | 14 | Women | rule |
| NCT07726771 | age_max | unbounded | < 18 years | 21 | Age ≥ 18 years | rule |
| NCT07727538 | age_min | 2 years | >= 12 years | 5 | 5 | Age 12 to less than 18 years / age 2 to less than 12 years | low_confidence | low_confidence |
| NCT07727538 | age_max | 17 years | < 12 years | 5 | 5 | Age 12 to less than 18 years / age 2 to less than 12 years | low_confidence | low_confidence |
| NCT07730515 | sex | ALL | MALE | 56 | Females who are pregnant | rule |
| NCT07730957 | age_max | unbounded | < 18 years | 20 | Adult (18 years of age or older) | rule |
| NCT07735533 | sex | ALL | MALE | 14 | Women | rule |
| NCT07736586 | sex | ALL | FEMALE | 7 | Female participants must be non-pregnant | rule |
| NCT07747220 | age_min | 0 years | >= 0.7091 years | 3 | Full-term newborns with a gestational age of 37 weeks or greater | low_confidence |
| NCT07756892 | age_min | 0.0082 years | >= 0.6899 years | 3 | born at ≥36+0 weeks of gestation | low_confidence |
| NCT07759895 | age_max | 40 years | <= 55 years | 3 | Aged 18-55 years | rule |
| NCT07759895 | sex | ALL | FEMALE | 23 | For premenopausal women | low_confidence |
| NCT07766395 | sex | ALL | FEMALE | 3 | Be female | rule |
| NCT07766980 | age_min | 6 years | >= 8 years | 4 | Age 8 years or older | rule |
| NCT07777861 | sex | ALL | MALE | 40 | Female subjects | rule |
| NCT07779616 | age_min | 18 years | >= 17 years | 15 | onset at <17 years of age | low_confidence |
| NCT07779772 | age_max | 18 years | <= 17 years | 3 | Age 2-17 years | rule |
| NCT07781566 | age_max | unbounded | <= 12 years | 4 | Aged between 4 and 12 years | rule |
| NCT07782957 | sex | ALL | MALE | 22 | Female | rule |
| NCT07782970 | sex | ALL | MALE | 22 | Female | rule |
| NCT07783087 | sex | ALL | MALE | 31 | Female patients | rule |
| NCT07783191 | sex | ALL | MALE | 17 | Women | rule |
| NCT07789743 | age_max | unbounded | < 11 years | 19 | Children ≥11 years | rule |
| NCT07797933 | age_min | 13 years | > 26 years | 10 | 25 | Ages 13 - 26 / ages 18-26 | rule | rule |
| NCT07797933 | age_max | unbounded | < 18 years | 10 | 25 | Ages 13 - 26 / ages 18-26 | rule | rule |
| NCT07800104 | age_min | 1.5 years | >= 18 years | 11 | 22 | 23 | aged 18 to 55 years / aged 18 to 65 years / with a confirmed diagnosis for at least one year prior to the screening visit | rule | rule | low_confidence |
| NCT07800104 | age_max | 65 years | <= 55 years | 11 | 22 | aged 18 to 55 years / aged 18 to 65 years | rule | rule |
| NCT07804121 | age_max | unbounded | <= 18 years | 8 | adult participants over the age of 18 | rule |
| NCT07810205 | sex | ALL | FEMALE | 3 | Female sex | rule |
| NCT07810270 | sex | ALL | FEMALE | 3 | Female sex | rule |
| NCT07812753 | sex | ALL | FEMALE | 7 | If female | low_confidence |
| NCT07815691 | sex | ALL | FEMALE | MALE | 9 | 19 | females only / Females | rule | rule |
| NCT07820085 | age_min | 12 years | >= 18 years | 3 | 9 | 10 | Aged 12 years or older / aged 12 to <18 years / aged ≥18 years | rule | rule | rule |
| NCT07820085 | age_max | unbounded | < 18 years | 9 | 12 to <18 years | rule |
| NCT07820085 | sex | ALL | MALE | 31 | Female | rule |
| NCT07833488 | age_min | 18 years | >= 45 years | 5 | 11 | aged ≥18 years of age / Age 45 or over | rule | rule |
| NCT07834203 | age_min | 15 years | >= 36 years | 5 | 13 | Aged between 15 and 45 years / age 36 to 45 years | rule | low_confidence |
| NCT07834203 | age_max | 45 years | <= 35 years | 5 | 13 | 13 | Aged between 15 and 45 years / Age 35 years or younger / age 36 to 45 years | rule | low_confidence | low_confidence |
| NCT07835724 | age_max | 70 years | <= 45 years | 13 | Age ≤ 45 years | low_confidence |
| NCT07838298 | age_min | 19 years | >= 65 years | 3 | 4 | aged 65 years or older / aged 19 to 49 years | rule | rule |
| NCT07838298 | age_max | unbounded | <= 49 years | 4 | aged 19 to 49 years | rule |
| NCT07840209 | sex | ALL | MALE | 20 | Females who are pregnant | rule |
| NCT07845526 | age_max | 2 years | <= 1.9167 years | 4 | 23 months 29 days | rule |
| NCT07852806 | age_min | 16 years | >= 18 years | 4 | Aged 18 to 60 years | rule |
| NCT07859787 | age_max | 18 years | <= 14 years | 3 | 6 | Age between 0 and 16 years / by 14 years of age | rule | low_confidence |
| NCT07859787 | sex | ALL | MALE | 6 | Males | low_confidence |
| NCT07864168 | age_min | 2 years | > 80 years | 3 | 42 | Age 2-80 years / Age 7-80 years | rule | low_confidence |
| NCT07864168 | age_max | 80 years | < 7 years | 3 | 42 | Age 2-80 years / Age 7-80 years | rule | low_confidence |
| NCT07867639 | sex | ALL | MALE | 20 | females | rule |
| NCT07875894 | sex | FEMALE | MALE | 14 | Women | low_confidence |
| NCT07879326 | age_min | 0.4167 years | >= 18 years | 3 | 10 | at least 18 years old / Age 5 to 7 months | rule | rule |
| NCT07881120 | age_min | 16 years | >= 18 years | 3 | Adults aged ≥18 years | rule |
| NCT07882667 | age_max | 17 years | < 6 years | 7 | 14 | Age < 6 years at onset / Age ≤ 17 years | low_confidence | rule |
| NCT07893106 | sex | ALL | FEMALE | 6 | Female participant | rule |
| NCT07900412 | age_max | 120 years | < 50 years | 6 | for women under the age of 50 | low_confidence |
| NCT07902284 | age_max | 65 years | <= 60 years | 3 | aged 45-60 years | rule |
| NCT07904182 | age_min | 17 years | >= 18 years | 3 | aged 18 to 75 years | rule |
| NCT07908927 | sex | ALL | MALE | 8 | Women | rule |
| NCT07908979 | sex | ALL | MALE | 4 | in men | low_confidence |
| NCT07920770 | age_max | unbounded | <= 75 years | 3 | Age 18 to 75 years | rule |
| NCT07925021 | sex | ALL | FEMALE | 3 | Female participants | rule |
| NCT07927933 | age_min | 0 years | > 1 years | 9 | Infants | low_confidence |
| NCT07940972 | age_min | 0.345 years | >= 18 years | 3 | Age between 18 and 40 years | rule |
| NCT07940972 | age_max | 0.7666 years | <= 40 years | 3 | Age between 18 and 40 years | rule |
| NCT07942727 | sex | ALL | FEMALE | 5 | Women | rule |
| NCT07944547 | age_max | unbounded | <= 45 years | 4 | ≤45 years | rule |
| NCT07948070 | sex | ALL | MALE | 48 | Female subjects | rule |
| NCT07965516 | age_max | 99 years | <= 4 years | 4 | 5 | aged 0 to 48 months at enrollment / aged 0 to 99 years | rule | rule |

## boundary

| nct_id | field | registry | LLM | line_no | source_span | line_category |
|---|---|---|---|---|---|---|
| NCT00131014 | age_min | 18 years | > 18 years | 6 | Age > 18 years | rule |
| NCT00221897 | age_min | 18 years | > 18 years | 4 | above 18 years old | rule |
| NCT00539162 | age_max | 74 years | < 75 years | 3 | 13 | less than 75 years old / older than 75 years | low_confidence | low_confidence |
| NCT00662090 | age_max | 17 years | < 18 years | 6 | Age less than 18 years | rule |
| NCT01132885 | age_min | 5 years | > 5 years | 5 | Greater than 5 years old | rule |
| NCT01780168 | age_min | 0.0767 years | > 0.0767 years | 6 | >4 weeks of age | rule |
| NCT01873131 | age_max | 0.25 years | < 0.25 years | 3 | Subjects aged less than 3 months | rule |
| NCT02007356 | age_min | 18 years | > 18 years | 3 | Adults > 18 years of age | rule |
| NCT02300766 | age_max | 18 years | < 18 years | 3 | Age < 18 years | rule |
| NCT02329652 | age_min | 17 years | > 16 years | 6 | Age > 16 years | rule |
| NCT02504879 | age_min | 18 years | > 18 years | 3 | 10 | adults aged > 18 years / Children (age less than 18 years) | rule | rule |
| NCT02532452 | age_min | 0.0055 years | > 0.0027 years | 4 | Age >1 day | rule |
| NCT02630589 | age_min | 18 years | > 18 years | 5 | age >18yr | rule |
| NCT02638142 | age_min | 18 years | > 18 years | 3 | Patients over 18 years | rule |
| NCT02639312 | age_max | 100 years | < 100 years | 5 | 11 | 18 | < 100 / <= 100 years old / < 100 years old | rule | rule | rule |
| NCT02753777 | age_min | 18 years | > 18 years | 3 | 9 | above 18 years old / under age 18 years | rule | rule |
| NCT02772367 | age_min | 18 years | > 18 years | 4 | Age greater than 18 years | rule |
| NCT02795052 | age_min | 18 years | > 18 years | 7 | Be over the age of 18 | rule |
| NCT02797717 | age_max | 18 years | < 18 years | 4 | patients under 18 years of age | low_confidence |
| NCT02836808 | age_min | 18 years | > 18 years | 3 | over 18 | rule |
| NCT02836808 | age_max | 70 years | < 70 years | 3 | under 70 years old | rule |
| NCT02843945 | age_min | 18 years | > 18 years | 5 | Age > 18 years | rule |
| NCT02871336 | age_min | 18 years | > 18 years | 3 | >18 ans | rule |
| NCT02988921 | age_min | 18 years | > 18 years | 5 | Age>18 years | rule |
| NCT02996552 | age_min | 18 years | > 18 years | 3 | age > 18 years | rule |
| NCT03011541 | age_min | 18 years | > 18 years | 8 | Be over the age of 18 | rule |
| NCT03044223 | age_min | 18 years | > 18 years | 3 | age > 18 years | rule |
| NCT03048201 | age_min | 22 years | > 22 years | 4 | Age> 22 | rule |
| NCT03115203 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT03132311 | age_max | 59 years | < 60 years | 3 | 5 | <60 years old / < 60 | rule | rule |
| NCT03249337 | age_max | 91 years | < 91 years | 5 | Age between 30 and <91 years | rule |
| NCT03321201 | age_min | 18 years | > 18 years | 3 | older than 18 years of age | rule |
| NCT03428009 | age_min | 11 years | > 11 years | 27 | 31 | Age > 11 years / Age > 11 years | low_confidence | rule |
| NCT03428048 | age_min | 18 years | > 18 years | 5 | Age >18 years | rule |
| NCT03437057 | age_min | 18 years | > 18 years | 3 | Over 18 yo | rule |
| NCT03538665 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT03546387 | age_max | 17 years | < 17 years | 3 | < 17 years old | rule |
| NCT03561376 | age_min | 18 years | > 18 years | 3 | 11 | ≥ 18 years of age / ≤ 18 years | rule | rule |
| NCT03619850 | age_max | 17 years | < 18 years | 3 | 2 years to <18 years of age | rule |
| NCT03643926 | age_min | 18 years | > 18 years | 3 | older than 18 | rule |
| NCT03643926 | age_max | 65 years | < 65 years | 3 | younger than 65 years of age | rule |
| NCT03711110 | age_min | 65 years | > 65 years | 3 | > 65 years old | rule |
| NCT03718403 | age_min | 5 years | > 5 years | 4 | Age >5 years | rule |
| NCT03747588 | age_min | 18 years | > 18 years | 3 | >18yr | rule |
| NCT03747588 | age_max | 75 years | < 75 years | 3 | <75yr | rule |
| NCT03748069 | age_min | 18 years | > 18 years | 3 | 8 | older than 18 years / Age < 18 years old | low_confidence | rule |
| NCT03753412 | age_min | 18 years | > 18 years | 3 | Above the age of 18 | rule |
| NCT03760835 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT03771105 | age_min | 13 years | > 13 years | 3 | 11 | above the age of 13 years / children younger than age 13 years | rule | rule |
| NCT03797183 | age_min | 0.0383 years | > 0.0383 years | 3 | 4 | 2 weeks old / current age >2 weeks | rule | rule |
| NCT03911388 | age_max | 22 years | < 22 years | 3 | < 22 years | rule |
| NCT03919552 | age_max | 64 years | < 65 years | 15 | Age ≥65 years | low_confidence |
| NCT03951311 | age_max | 90 years | < 90 years | 9 | ≥90 years | rule |
| NCT03952637 | age_min | 0.5 years | > 0.5 years | 5 | 21 | subjects >= 6 months old / > 6 months old | rule | rule |
| NCT04061148 | age_min | 18 years | > 18 years | 4 | Volunteers over 18 years of age | rule |
| NCT04068155 | age_min | 18 years | > 18 years | 17 | Subjects over 18 years old | rule |
| NCT04095598 | age_min | 18 years | > 18 years | 3 | Adults older than 18 years | rule |
| NCT04117841 | age_max | 18 years | < 18 years | 5 | 12 | Less than 18 years old / Greater than 18 years old | rule | rule |
| NCT04119024 | age_max | 75 years | < 75 years | 9 | less than 75 years old | rule |
| NCT04129021 | age_min | 18 years | > 18 years | 3 | People over 18 | rule |
| NCT04149977 | age_max | 65 years | < 65 years | 3 | 11 | younger than 65 years of age / older than 65 | rule | rule |
| NCT04170634 | age_min | 18 years | > 18 years | 3 | > 18 years of age | rule |
| NCT04201704 | age_min | 0.5 years | > 0.5 years | 3 | older than 6 months | rule |
| NCT04201704 | age_max | 15 years | < 15 years | 3 | younger than 15 years | rule |
| NCT04209218 | age_min | 50 years | > 50 years | 3 | Aged >50 years | rule |
| NCT04209218 | age_max | 90 years | < 90 years | 3 | but <90 years | rule |
| NCT04217603 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT04265430 | age_min | 18 years | > 18 years | 5 | older than 18 years of age | rule |
| NCT04278404 | age_max | 20 years | < 21 years | 3 | < 21 years of age | rule |
| NCT04293562 | age_max | 21 years | < 22 years | 4 | less than 22 years of age | rule |
| NCT04297605 | age_min | 18 years | > 18 years | 3 | >18 years old | rule |
| NCT04320680 | age_min | 18 years | > 18 years | 3 | 8 | more than 18 years old / less than 18 years old | rule | rule |
| NCT04349358 | age_max | 75 years | < 75 years | 6 | < 75 ans years | rule |
| NCT04356209 | age_min | 18 years | > 18 years | 4 | Over 18 years old | rule |
| NCT04362826 | age_min | 18 years | > 18 years | 3 | > 18 years of age | rule |
| NCT04420702 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT04440267 | age_min | 14 years | > 14 years | 3 | aged above 14 years | rule |
| NCT04469517 | age_min | 18 years | > 17 years | 4 | older than 17 years | rule |
| NCT04471493 | age_max | 16 years | < 16 years | 3 | Children under 16 years of age | rule |
| NCT04477460 | age_max | 1 years | < 1 years | 3 | Less than 1 year of age | rule |
| NCT04527861 | age_min | 18 years | > 18 years | 3 | 18 years < age | rule |
| NCT04528082 | age_max | 17 years | < 18 years | 3 | 2 to < 18 years of age | rule |
| NCT04534127 | age_min | 18 years | > 18 years | 9 | Subjects over 18 years old | rule |
| NCT04534296 | age_min | 0.5 years | > 0.5 years | 3 | subjects > 6 months | rule |
| NCT04534296 | age_max | 12 years | < 12 years | 3 | < 12 years of age | rule |
| NCT04536103 | age_min | 18 years | > 18 years | 5 | 9 | 13 | 19 | Age > 18 / Age 18-50 / Age 18-50 / Age 18-50 | rule | rule | rule | rule |
| NCT04544774 | age_min | 18 years | > 18 years | 3 | Age >18 | rule |
| NCT04547673 | age_min | 18 years | > 18 years | 3 | Older than 18 years of age | rule |
| NCT04565795 | age_min | 21 years | > 21 years | 3 | >21 | rule |
| NCT04565795 | age_max | 80 years | < 80 years | 3 | <80 years of age | rule |
| NCT04613349 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT04628078 | age_min | 18 years | > 18 years | 3 | Age> 18 | rule |
| NCT04645511 | age_max | 69 years | < 70 years | 3 | younger than 70 years old | rule |
| NCT04649242 | age_max | 17 years | < 18 years | 13 | < 18 years of age | rule |
| NCT04656184 | age_max | 17 years | < 18 years | 3 | from 3 months to <18 years old | rule |
| NCT04666402 | age_min | 18 years | > 18 years | 4 | 9 | > 18 years of age / Age < 18 years | rule | rule |
| NCT04671940 | age_min | 19 years | > 18 years | 3 | Aged over 18 | rule |
| NCT04673981 | age_min | 18 years | > 18 years | 4 | upper 18 years old | low_confidence |
| NCT04687956 | age_min | 19 years | > 19 years | 3 | Age over 19 years old | rule |
| NCT04701047 | age_min | 18 years | > 18 years | 4 | 8 | older than 18 years / under 18 years old | rule | rule |
| NCT04707105 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT04715581 | age_max | 89 years | < 90 years | 3 | but <90 years | rule |
| NCT04726241 | age_max | 22 years | < 22 years | 3 | less than 22 years of age | rule |
| NCT04735198 | age_min | 18 years | > 18 years | 4 | older than 18 years | rule |
| NCT04746729 | age_max | 22 years | < 22 years | 6 | 21 | Age under 22 years / Age under 22 years | rule | rule |
| NCT04800458 | age_min | 18 years | > 18 years | 3 | Patient over 18 years old | rule |
| NCT04805528 | age_min | 18 years | > 18 years | 3 | 13 | Age > 18 years / Age under 18 years | rule | rule |
| NCT04819542 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT04822077 | age_min | 18 years | > 18 years | 7 | Age >18 years | rule |
| NCT04831164 | age_max | 85 years | < 85 years | 3 | < 85 years | rule |
| NCT04848025 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT04848870 | age_min | 18 years | > 18 years | 4 | Patient > 18 years old | rule |
| NCT04863612 | age_min | 18 years | > 18 years | 5 | > 18 years | rule |
| NCT04872660 | age_max | 42 years | < 43 years | 10 | Age ≥ 43 years old | rule |
| NCT04875611 | age_min | 18 years | > 18 years | 3 | Age > 18 years old | rule |
| NCT04893954 | age_min | 18 years | > 18 years | 3 | Age > 18 years old | rule |
| NCT04901702 | age_min | 1 years | > 1 years | 3 | > 12 months | rule |
| NCT04901702 | age_max | 30 years | < 30 years | 3 | < 30 years | rule |
| NCT04906928 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT04944940 | age_min | 18 years | > 18 years | 8 | 24 | above the age of 18 years / above the age of 18 years | rule | rule |
| NCT04970472 | age_min | 18 years | > 18 years | 3 | 10 | Adult >18 years old / under 18 years old | rule | rule |
| NCT04972760 | age_max | 64 years | < 65 years | 3 | < 65 years old | rule |
| NCT04989608 | age_min | 60 years | > 60 years | 5 | 10 | over 60 years of age / over 60 years old | rule | rule |
| NCT04995224 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT05001750 | age_min | 18 years | > 18 years | 3 | 12 | over the age of 18 years / aged < 18 years | rule | rule |
| NCT05015231 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT05080673 | age_max | 70 years | < 70 years | 4 | less than 70 years of age | rule |
| NCT05085171 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT05086432 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT05097274 | age_min | 18 years | > 18 years | 4 | Over the age of 18 | rule |
| NCT05100992 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT05106270 | age_min | 18 years | > 18 years | 10 | Aged over 18 years | rule |
| NCT05107466 | age_min | 18 years | > 18 years | 4 | Age > 18 y/o | rule |
| NCT05115214 | age_max | 75 years | < 75 years | 9 | < 75 years | rule |
| NCT05123443 | age_min | 16 years | > 16 years | 3 | aged above 16 years | rule |
| NCT05136222 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT05163899 | age_max | 80 years | < 80 years | 3 | 11 | < 80 years / Subjects < 2 or > 80 years of age | rule | rule |
| NCT05180864 | age_min | 18 years | > 18 years | 6 | Age above 18 | rule |
| NCT05186493 | age_min | 18 years | > 18 years | 3 | Adult patients (>18 years) | rule |
| NCT05187091 | age_max | 70 years | < 70 years | 3 | less than 70 years | rule |
| NCT05190718 | age_min | 18 years | > 18 years | 13 | over the age of 18 | rule |
| NCT05204212 | age_min | 18 years | > 18 years | 3 | 15 | Age ≥ 18 years / Age ≤18 years | rule | rule |
| NCT05205317 | age_min | 18 years | > 18 years | 3 | 15 | over the age of 18 / younger than 18 | rule | low_confidence |
| NCT05205317 | age_max | 40 years | < 40 years | 3 | 15 | younger than 40 / Over the age of 40 | rule | low_confidence |
| NCT05207657 | age_min | 1.9167 years | > 1.9167 years | 3 | > 23 months of age | rule |
| NCT05219110 | age_max | 21 years | < 21 years | 5 | Aged 9.0 months to <21 years | rule |
| NCT05233605 | age_max | 74 years | < 75 years | 3 | under 75 years old | rule |
| NCT05237570 | age_min | 18 years | > 18 years | 3 | Patient older than 18 years. | rule |
| NCT05238610 | age_min | 60 years | > 60 years | 3 | older than 60 years | rule |
| NCT05244629 | age_min | 18 years | > 18 years | 8 | Patients > 18 years | rule |
| NCT05263830 | age_max | 90 years | < 90 years | 3 | age < 90 years | rule |
| NCT05308888 | age_min | 18 years | > 18 years | 3 | >18 years of age | rule |
| NCT05312983 | age_min | 18 years | > 18 years | 5 | Be over the age of 18 | rule |
| NCT05326061 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT05326061 | age_max | 100 years | < 100 years | 4 | <100 years | rule |
| NCT05327283 | age_max | 38 years | < 38 years | 3 | age at diagnosis <38 years | low_confidence |
| NCT05327478 | age_min | 50 years | > 50 years | 4 | Age above 50 years old | rule |
| NCT05327478 | age_max | 75 years | < 75 years | 4 | below 75 years old | rule |
| NCT05344274 | age_min | 18 years | > 18 years | 3 | age over 18 years | rule |
| NCT05345015 | age_min | 18 years | > 18 years | 5 | 22 | Age over 18 years / Age over 18 years | rule | rule |
| NCT05346627 | age_min | 18 years | > 18 years | 3 | over 18 years-old | rule |
| NCT05356117 | age_min | 18 years | > 18 years | 5 | Over the age of 18 years | rule |
| NCT05356806 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT05373498 | age_max | 18 years | < 18 years | 5 | age <18 years | rule |
| NCT05411029 | age_min | 18 years | > 18 years | 5 | 9 | older than 18 years of age / under 18 years | rule | rule |
| NCT05416385 | age_min | 18 years | > 18 years | 3 | >18 years | rule |
| NCT05425524 | age_min | 18 years | > 18 years | 3 | age > 18 years | rule |
| NCT05427370 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT05429099 | age_min | 18 years | > 18 years | 4 | over the age of 18 | rule |
| NCT05440825 | age_min | 18 years | > 18 years | 5 | Age > 18 | rule |
| NCT05458947 | age_min | 18 years | > 18 years | 7 | Over 18 years of age | rule |
| NCT05461326 | age_max | 65 years | < 65 years | 3 | younger 65 | low_confidence |
| NCT05468931 | age_min | 18 years | > 18 years | 3 | 10 | >18 years of age / <18 years of age | rule | rule |
| NCT05474963 | age_min | 20 years | > 20 years | 3 | over 20 years of age | rule |
| NCT05490589 | age_min | 18 years | > 18 years | 3 | 11 | age > 18 years / age < 18 years | rule | rule |
| NCT05491525 | age_max | 17 years | < 18 years | 3 | age 2 years to < 18 years | rule |
| NCT05493657 | age_min | 19 years | > 19 years | 3 | >19 years old | rule |
| NCT05496829 | age_min | 18 years | > 18 years | 3 | age >18 years | rule |
| NCT05501262 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT05505188 | age_min | 18 years | > 18 years | 4 | 22 | over 18 years of age / under 18 years of age | rule | rule |
| NCT05512169 | age_min | 1 years | > 1 years | 3 | Age > 1 year old | rule |
| NCT05518643 | age_min | 18 years | > 18 years | 4 | 10 | above the age of 18 / younger than 18 years-old | rule | rule |
| NCT05519046 | age_min | 18 years | > 18 years | 4 | age >18 years | rule |
| NCT05519046 | age_max | 75 years | < 75 years | 4 | <75 years | rule |
| NCT05540106 | age_min | 18 years | > 18 years | 4 | Age >18 | rule |
| NCT05555459 | age_min | 18 years | > 18 years | 4 | over 18-year-old | rule |
| NCT05557448 | age_min | 20 years | > 20 years | 5 | age more than 20 years | rule |
| NCT05562869 | age_min | 18 years | > 18 years | 3 | adult older than 18 years old | rule |
| NCT05564936 | age_min | 18 years | > 18 years | 3 | Aged over 18 Years | rule |
| NCT05566769 | age_min | 18 years | > 18 years | 3 | Aged over 18 years | rule |
| NCT05581680 | age_min | 18 years | > 18 years | 6 | over 18 years of age | rule |
| NCT05584631 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT05585983 | age_max | 17 years | < 18 years | 15 | ≥18 years | low_confidence |
| NCT05586984 | age_min | 21 years | > 21 years | 3 | older than 21 years | rule |
| NCT05631249 | age_min | 18 years | > 18 years | 3 | Age higher than 18 years | rule |
| NCT05634733 | age_min | 18 years | > 17 years | 7 | Age equal to or less than 17 | rule |
| NCT05635227 | age_min | 18 years | > 18 years | 3 | above 18 years of age | rule |
| NCT05635929 | age_min | 18 years | > 18 years | 7 | 13 | Patients over 18 years of age / Patients over 18 years of age | rule | rule |
| NCT05641142 | age_min | 18 years | > 18 years | 4 | Age > 18 years old | rule |
| NCT05647564 | age_min | 18 years | > 18 years | 7 | age >18 years | rule |
| NCT05652101 | age_min | 2 years | > 2 years | 8 | Children >2 years | rule |
| NCT05664854 | age_min | 18 years | > 18 years | 3 | 9 | Age over 18 / Aged 17 and below | rule | rule |
| NCT05679206 | age_min | 16 years | > 16 years | 3 | 23 | Age: > 16 years / Age: < 16 years | rule | rule |
| NCT05679739 | age_max | 79 years | < 80 years | 8 | ≥ 80 years old | rule |
| NCT05689476 | age_min | 18 years | > 18 years | 3 | Age > 18 y.o. | rule |
| NCT05697159 | age_max | 74 years | < 75 years | 5 | < 75 years | rule |
| NCT05708300 | age_min | 18 years | > 18 years | 3 | Adult patients > 18 years | rule |
| NCT05709288 | age_max | 18 years | < 18 years | 4 | 12≤ age <18 years | rule |
| NCT05722782 | age_min | 18 years | > 18 years | 3 | Over 18 years old | rule |
| NCT05730283 | age_min | 18 years | > 18 years | 6 | Aged > 18 | rule |
| NCT05730283 | age_max | 80 years | < 80 years | 6 | < 80 | rule |
| NCT05746039 | age_min | 18 years | > 18 years | 4 | Age > 18 | rule |
| NCT05746182 | age_min | 18 years | > 18 years | 6 | any age > 18 years | rule |
| NCT05748158 | age_max | 59 years | < 60 years | 3 | Age: 25 - <60 years | rule |
| NCT05749094 | age_min | 50 years | > 50 years | 7 | Age > 50 years | rule |
| NCT05756179 | age_min | 19 years | > 18 years | 4 | Patient age must be more than 18 years | rule |
| NCT05763537 | age_min | 18 years | > 18 years | 3 | 9 | over the age of 18 / under the age of 18 | rule | rule |
| NCT05772390 | age_min | 18 years | > 18 years | 12 | aged &gt;18 years | rule |
| NCT05772923 | age_min | 18 years | > 18 years | 8 | age >18 years | rule |
| NCT05774483 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT05812950 | age_min | 16 years | > 16 years | 3 | age > 16 years | rule |
| NCT05817591 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT05818319 | age_min | 18 years | > 17 years | 3 | Adult (age >17 years) | rule |
| NCT05821478 | age_max | 59 years | < 60 years | 3 | 19 | Adults < 60 years old / ≥ 60 years old | rule | low_confidence |
| NCT05829343 | age_min | 18 years | > 18 years | 3 | 9 | Age > 18 years / Age < 18 years | rule | rule |
| NCT05839756 | age_min | 18 years | > 18 years | 3 | Adult patients (>18 years) | rule |
| NCT05846321 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT05847387 | age_min | 18 years | > 18 years | 3 | Age older than 18 years old | rule |
| NCT05851508 | age_min | 18 years | > 18 years | 7 | age > 18 years | rule |
| NCT05866562 | age_max | 17 years | < 18 years | 3 | under 18 years old | rule |
| NCT05871970 | age_max | 18 years | < 18 years | 3 | less than 18 years of age | rule |
| NCT05885295 | age_min | 18 years | > 18 years | 3 | Aged > 18 | rule |
| NCT05903196 | age_min | 18 years | > 18 years | 5 | over 18 years of age | rule |
| NCT05903950 | age_max | 65 years | < 65 years | 3 | less than 65 years old | rule |
| NCT05933122 | age_min | 18 years | > 18 years | 6 | Age : over 18 | rule |
| NCT05936814 | age_min | 65 years | > 65 years | 3 | over 65 years of age | rule |
| NCT05955196 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT05955261 | age_min | 0.0794 years | > 0.0767 years | 6 | Age > 28 days | rule |
| NCT05955261 | age_max | 21 years | < 22 years | 6 | < 22 years | rule |
| NCT05959733 | age_min | 18 years | > 18 years | 4 | over 18 years of age | rule |
| NCT05962463 | age_min | 45 years | > 45 years | 7 | Age >45 years | rule |
| NCT05962827 | age_min | 18 years | > 18 years | 3 | Patients over 18 years of age | rule |
| NCT06009744 | age_max | 70 years | < 70 years | 4 | <70 years old | low_confidence |
| NCT06013189 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06014411 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06023602 | age_max | 42 years | < 43 years | 6 | <43 years old | rule |
| NCT06024759 | age_min | 18 years | > 18 years | 6 | Be over 18 years of age | rule |
| NCT06029218 | age_min | 18 years | > 18 years | 9 | Age over 18 years | rule |
| NCT06030245 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06036706 | age_min | 20 years | > 20 years | 8 | 38 | Age >20 years / Age >20 years | rule | rule |
| NCT06036706 | age_max | 65 years | < 65 years | 8 | 38 | <65 years / <65 years | rule | rule |
| NCT06040242 | age_min | 14 years | > 14 years | 11 | Age: > 14 years | rule |
| NCT06043193 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT06045702 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06048380 | age_min | 50 years | > 50 years | 4 | Only patients older than 50 years will be included | rule |
| NCT06052969 | age_max | 85 years | < 85 years | 4 | less than 85 years old | rule |
| NCT06055959 | age_max | 17 years | < 18 years | 5 | 9 | must be 12 to <18 years of age / Participant must be 2 to <18 years of age | rule | rule |
| NCT06065046 | age_max | 80 years | < 80 years | 3 | younger than 80 years old | rule |
| NCT06066086 | age_min | 18 years | > 18 years | 4 | Ages above 18 years | rule |
| NCT06067906 | age_min | 18 years | > 18 years | 5 | over 18 years of age | rule |
| NCT06067906 | age_max | 45 years | < 45 years | 5 | < 45 years of age | rule |
| NCT06068270 | age_min | 18 years | > 18 years | 5 | adult patients older than 18-year-old | rule |
| NCT06071637 | age_min | 18 years | > 18 years | 4 | Patients over 18 years old | rule |
| NCT06072924 | age_min | 18 years | > 18 years | 8 | ≤18 years of age | rule |
| NCT06074744 | age_min | 18 years | > 18 years | 3 | 11 | age > 18yrs / age < 18 years | rule | rule |
| NCT06076005 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT06076200 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT06077643 | age_min | 18 years | > 18 years | 6 | Be over 18 years of age | rule |
| NCT06079333 | age_min | 18 years | > 18 years | 4 | Age over 18 years old | rule |
| NCT06096675 | age_min | 18 years | > 18 years | 3 | Age > 18 | rule |
| NCT06098157 | age_min | 18 years | > 18 years | 3 | 10 | age >18 years / age <18 years | rule | rule |
| NCT06103630 | age_min | 20 years | > 20 years | 4 | Aged over 20 years | rule |
| NCT06112860 | age_min | 60 years | > 60 years | 3 | Over 60 years of age | rule |
| NCT06123715 | age_min | 18 years | > 18 years | 3 | Patients >18 years old | rule |
| NCT06124586 | age_min | 18 years | > 18 years | 11 | Age >18 years | rule |
| NCT06129552 | age_min | 18 years | > 18 years | 3 | over the age of 18 | rule |
| NCT06138080 | age_max | 6 years | < 6 years | 3 | under 6 years old | low_confidence |
| NCT06142019 | age_max | 50 years | < 50 years | 3 | <50 | rule |
| NCT06143631 | age_max | 53 years | < 54 years | 3 | less than 54 years of age | rule |
| NCT06167967 | age_max | 75 years | < 75 years | 3 | age < 75 years old | rule |
| NCT06169592 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT06178510 | age_min | 18 years | > 18 years | 3 | aged > 18 years of age | rule |
| NCT06178887 | age_min | 18 years | > 18 years | 5 | age > 18 years | rule |
| NCT06182657 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06183645 | age_min | 18 years | > 18 years | 7 | Age over 18 years | rule |
| NCT06198842 | age_max | 21 years | < 21 years | 3 | < 21 years | low_confidence |
| NCT06200961 | age_max | 90 years | < 90 years | 3 | less than 90 years of age | rule |
| NCT06202131 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT06211907 | age_min | 18 years | > 18 years | 8 | Age ˃18 years | rule |
| NCT06215326 | age_min | 18 years | > 18 years | 3 | Age>18 years | rule |
| NCT06219200 | age_min | 18 years | > 18 years | 4 | Age higher than 18 years old | rule |
| NCT06226441 | age_min | 18 years | > 18 years | 3 | age >18 years | rule |
| NCT06245109 | age_min | 41 years | > 40 years | 3 | age greater than 40 years | rule |
| NCT06245681 | age_min | 18 years | > 18 years | 4 | age over 18 years | rule |
| NCT06248164 | age_min | 6 years | > 6 years | 3 | over 6 years old | rule |
| NCT06249412 | age_min | 18 years | > 18 years | 3 | aged over 18 years | rule |
| NCT06251752 | age_max | 65 years | < 65 years | 7 | Age <65 years | rule |
| NCT06253715 | age_max | 9 years | < 10 years | 4 | age of less than 10 years | rule |
| NCT06256393 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06262139 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT06264427 | age_min | 18 years | > 18 years | 4 | Over 18 years old | rule |
| NCT06268405 | age_min | 18 years | > 18 years | 3 | older than 18 years of age | rule |
| NCT06272240 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06272240 | age_max | 80 years | < 80 years | 4 | Age < 80 years | rule |
| NCT06287034 | age_min | 18 years | > 18 years | 9 | Age > 18 years | rule |
| NCT06287268 | age_max | 17 years | < 18 years | 4 | < 18 years | rule |
| NCT06292728 | age_min | 18 years | > 18 years | 4 | Age above 18 | rule |
| NCT06292728 | age_max | 60 years | < 60 years | 4 | below 60 years | rule |
| NCT06305949 | age_min | 19 years | > 19 years | 3 | >19 years old | rule |
| NCT06306963 | age_min | 19 years | > 18 years | 3 | Patients >18 years of age | rule |
| NCT06311682 | age_max | 11 years | < 12 years | 3 | Age 6 months to <12 years | rule |
| NCT06311981 | age_min | 75 years | > 75 years | 3 | Older than 75 years | rule |
| NCT06318559 | age_min | 40 years | > 40 years | 4 | Age > 40 years | rule |
| NCT06323226 | age_max | 16 years | < 16 years | 3 | age < 16 years | rule |
| NCT06324916 | age_min | 18 years | > 18 years | 5 | age > 18 yrs old | rule |
| NCT06328608 | age_max | 17 years | < 18 years | 4 | 13 to <18 years | low_confidence |
| NCT06333587 | age_min | 18 years | > 18 years | 3 | Patients > 18years | rule |
| NCT06337214 | age_max | 85 years | < 85 years | 3 | below 85 years | rule |
| NCT06339957 | age_min | 18 years | > 18 years | 3 | 10 | Adults (over 18 years old) / Under the age of 18 | rule | rule |
| NCT06344507 | age_min | 18 years | > 18 years | 4 | Age over 18 years | rule |
| NCT06344572 | age_max | 8 years | < 9 years | 3 | Children aged 5 to less than 9 | rule |
| NCT06345976 | age_min | 18 years | > 18 years | 4 | Patients > 18 years of age | rule |
| NCT06347874 | age_min | 18 years | > 18 years | 3 | over 18 | rule |
| NCT06356246 | age_min | 18 years | > 18 years | 3 | > 18 years old | rule |
| NCT06357416 | age_min | 18 years | > 18 years | 40 | 51 | 60 | 68 | Aged > 18 / Aged > 18 / Aged > 18 / Aged > 18 | rule | rule | rule | rule |
| NCT06357780 | age_min | 18 years | > 18 years | 3 | Adult patients older than 18 years of age | rule |
| NCT06360380 | age_max | 79 years | < 80 years | 3 | < 80 years | rule |
| NCT06361485 | age_min | 20 years | > 20 years | 5 | Be over age 20 | rule |
| NCT06364878 | age_min | 18 years | > 18 years | 3 | over 18 years of age | low_confidence |
| NCT06365151 | age_min | 18 years | > 18 years | 5 | be over 18 years old | rule |
| NCT06369766 | age_min | 18 years | > 18 years | 5 | Age >18 years old | rule |
| NCT06370520 | age_max | 17 years | < 18 years | 3 | Children 11 to less than 18 years old | rule |
| NCT06372444 | age_min | 30 years | > 30 years | 5 | 10 | > 30 years / > 30 years | low_confidence | low_confidence |
| NCT06381362 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06381791 | age_min | 18 years | > 18 years | 3 | 10 | Above the age of 18 years / Under the age of 18 years old | rule | rule |
| NCT06385340 | age_min | 18 years | > 18 years | 3 | > 18yo | rule |
| NCT06388720 | age_min | 20 years | > 20 years | 3 | over the age of 20 | rule |
| NCT06389097 | age_min | 18 years | > 18 years | 7 | Age > 18 years | rule |
| NCT06392945 | age_min | 20 years | > 20 years | 8 | older than 20 years | rule |
| NCT06393478 | age_min | 18 years | > 18 years | 3 | 10 | Adults of both sexes older than 18 years / under the age of 18 | rule | rule |
| NCT06396546 | age_max | 18 years | < 18 years | 3 | Children <18 years of age | low_confidence |
| NCT06401304 | age_min | 18 years | > 18 years | 3 | aged above 18 years | rule |
| NCT06401330 | age_max | 30 years | < 30 years | 4 | < 30 years old | rule |
| NCT06408584 | age_min | 18 years | > 18 years | 4 | 18 | Age over 18 years old / Under 18 years of age | rule | rule |
| NCT06414720 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06420427 | age_min | 18 years | > 18 years | 4 | older than 18 years of age | rule |
| NCT06424301 | age_min | 0.5 years | > 0.5 years | 6 | Age greater than 6 months | rule |
| NCT06426147 | age_max | 5 years | < 5 years | 5 | 1m-<60 months of age | rule |
| NCT06431711 | age_min | 35 years | > 35 years | 3 | Older than 35 years old | rule |
| NCT06431776 | age_max | 18 years | < 18 years | 3 | Be ≥6 and <18 years of age | rule |
| NCT06433271 | age_min | 18 years | > 18 years | 3 | over the age of 18 | rule |
| NCT06440148 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06443268 | age_min | 18 years | > 18 years | 5 | 20 | over 18 years old / over 18 years old | rule | rule |
| NCT06448026 | age_min | 18 years | > 18 years | 3 | .18 years | low_confidence |
| NCT06449547 | age_min | 18 years | > 18 years | 3 | Age more than 18 years old | rule |
| NCT06449781 | age_min | 18 years | > 18 years | 8 | Age over 18 years | rule |
| NCT06457386 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06458439 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06461793 | age_min | 20 years | > 20 years | 6 | Adults over 20 years of age | rule |
| NCT06464744 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT06464744 | age_max | 80 years | < 80 years | 3 | less than 80 years | rule |
| NCT06466811 | age_min | 18 years | > 18 years | 3 | Patient older than 18 years old | rule |
| NCT06472206 | age_min | 18 years | > 18 years | 4 | Be above 18 years of age | rule |
| NCT06477094 | age_min | 18 years | > 18 years | 3 | Greater than 18 years of age | rule |
| NCT06477900 | age_min | 18 years | > 18 years | 5 | age > 18 years | rule |
| NCT06478823 | age_max | 49 years | < 50 years | 3 | < 50 years | rule |
| NCT06480825 | age_min | 18 years | > 18 years | 3 | age > 18 years | rule |
| NCT06483347 | age_min | 18 years | > 18 years | 5 | Age above 18 years | rule |
| NCT06493773 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06493994 | age_min | 18 years | > 18 years | 10 | Age ≤18 years | rule |
| NCT06500364 | age_max | 60 years | < 60 years | 4 | Patients younger than 60 years old | rule |
| NCT06500975 | age_min | 22 years | > 22 years | 3 | Adults older than 22 years old | low_confidence |
| NCT06510348 | age_min | 18 years | > 18 years | 3 | All adults (> 18 years old) | rule |
| NCT06511245 | age_min | 18 years | > 18 years | 3 | above 18 years of age | rule |
| NCT06513975 | age_max | 80 years | < 80 years | 3 | younger than 80 years | low_confidence |
| NCT06520410 | age_max | 18 years | < 18 years | 3 | less than 18 years old | rule |
| NCT06523894 | age_min | 70 years | > 70 years | 3 | Age over 70 years | rule |
| NCT06524882 | age_max | 12 years | < 13 years | 3 | Age 8 to <13 years | rule |
| NCT06527183 | age_min | 18 years | > 18 years | 3 | patients over 18 years of age | rule |
| NCT06529913 | age_min | 18 years | > 18 years | 3 | 11 | over 18 years of age / under the age of 18years | rule | rule |
| NCT06533397 | age_min | 18 years | > 18 years | 3 | over the age of 18 years | rule |
| NCT06536452 | age_min | 40 years | > 40 years | 10 | 14 | aged > 40 years / under 40 | low_confidence | rule |
| NCT06536543 | age_min | 18 years | > 18 years | 4 | Over the age of 18 | rule |
| NCT06537193 | age_min | 20 years | > 20 years | 5 | Older than 20 years of age | rule |
| NCT06541340 | age_min | 18 years | > 18 years | 6 | Age >18 | rule |
| NCT06542549 | age_max | 75 years | < 75 years | 4 | age <75 years | rule |
| NCT06549023 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06550102 | age_max | 40 years | < 40 years | 3 | below the age of 40 years | rule |
| NCT06550310 | age_min | 16 years | > 16 years | 5 | 10 | Age >16 / below the age of 16 | rule | rule |
| NCT06554392 | age_min | 18 years | > 18 years | 5 | Age (>18) | rule |
| NCT06557343 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT06559618 | age_min | 18 years | > 18 years | 5 | Adult (> age 18) | rule |
| NCT06560047 | age_max | 80 years | < 80 years | 19 | Age <80 years | rule |
| NCT06562062 | age_min | 16 years | > 16 years | 3 | age above 16 years old | rule |
| NCT06562062 | age_max | 65 years | < 65 years | 3 | below 65 years old | rule |
| NCT06568627 | age_min | 18 years | > 18 years | 3 | older than 18 years of age | rule |
| NCT06568640 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06569589 | age_min | 21 years | > 21 years | 3 | 4 | Age 21-70 years / older than 21 years | rule | rule |
| NCT06575270 | age_max | 18 years | < 18 years | 3 | 7 | age less than 18 years old / Age greater than 18 years old | rule | rule |
| NCT06576830 | age_max | 17 years | < 18 years | 3 | < 18 years | rule |
| NCT06591702 | age_min | 18 years | > 18 years | 6 | 19 | 32 | over 18 years old / over 18 years old / over 18 years old | rule | rule | rule |
| NCT06594679 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06599411 | age_min | 18 years | > 18 years | 5 | 12 | Age>18 years / Age>18 years | rule | rule |
| NCT06599892 | age_min | 6 years | > 6 years | 3 | 4 | Patients aged 6 and over / aged over 6 years | low_confidence | rule |
| NCT06600737 | age_min | 18 years | > 18 years | 6 | 15 | 43 | aged over 18 years / Age less than 18 years / Subject ≥ 18 years of age | rule | rule | rule |
| NCT06605443 | age_min | 18 years | > 18 years | 3 | Be over 18 years old | rule |
| NCT06616142 | age_min | 18 years | > 18 years | 3 | above 18 years | rule |
| NCT06618703 | age_max | 18 years | < 18 years | 3 | less than 18 years (<18) | rule |
| NCT06630793 | age_min | 18 years | > 18 years | 3 | Age > 18 | rule |
| NCT06630793 | age_max | 80 years | < 80 years | 3 | < 80 years of age | rule |
| NCT06634654 | age_min | 18 years | > 18 years | 5 | older than18 years old | rule |
| NCT06635915 | age_min | 18 years | > 18 years | 4 | 10 | Patients over 18 years old / under 18 years old | rule | rule |
| NCT06646432 | age_min | 21 years | > 21 years | 3 | More than 21 years old | rule |
| NCT06651255 | age_min | 18 years | > 18 years | 3 | aged > 18 years | rule |
| NCT06654154 | age_min | 18 years | > 18 years | 3 | Age > 18 years old | rule |
| NCT06654882 | age_max | 21 years | < 21 years | 5 | <21 years | low_confidence |
| NCT06661512 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT06664528 | age_min | 18 years | > 18 years | 3 | 9 | over the age of 18 / under the age of 18 | rule | rule |
| NCT06668623 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT06669702 | age_min | 18 years | > 18 years | 4 | 25 | >18 years old / Aged between 18 years old and 65 years old | rule | rule |
| NCT06670261 | age_max | 69 years | < 70 years | 3 | 18 years ≤ age < 70 years | rule |
| NCT06673329 | age_min | 18 years | > 18 years | 4 | >18 years of age | rule |
| NCT06678646 | age_max | 70 years | < 70 years | 3 | < 70 years | rule |
| NCT06682832 | age_min | 40 years | > 40 years | 5 | 13 | 20 | Being >40 years old / Being >40 years old / Being >40 years old | rule | rule | rule |
| NCT06692049 | age_max | 30 years | < 30 years | 3 | < 30 years of age | rule |
| NCT06697093 | age_min | 18 years | > 18 years | 4 | age > 18 years old | rule |
| NCT06706232 | age_max | 70 years | < 70 years | 4 | below age of 70 | rule |
| NCT06710080 | age_min | 18 years | > 18 years | 6 | age > 18 years | rule |
| NCT06719089 | age_min | 18 years | > 18 years | 6 | 46 | aged between 18 and 70 years old / aged > 18 years old | rule | rule |
| NCT06720844 | age_max | 18 years | < 18 years | 5 | Age at enrollment < 18 years | rule |
| NCT06726590 | age_min | 18 years | > 18 years | 10 | Any age over 18 years | rule |
| NCT06726876 | age_min | 18 years | > 18 years | 3 | aged above 18 years | rule |
| NCT06727864 | age_min | 20 years | > 20 years | 9 | Aged over 20 years old | rule |
| NCT06728891 | age_min | 18 years | > 18 years | 3 | Aged older than 18 years | rule |
| NCT06728891 | age_max | 85 years | < 85 years | 3 | younger than 85 years | rule |
| NCT06734598 | age_min | 18 years | > 18 years | 3 | Aged over 18 years old | rule |
| NCT06736899 | age_min | 18 years | > 18 years | 3 | Patients over 18 years of age | rule |
| NCT06742333 | age_max | 45 years | < 45 years | 4 | ≥ 18 and <45 years | rule |
| NCT06751238 | age_max | 17 years | < 18 years | 4 | to <18 years old | rule |
| NCT06753305 | age_min | 18 years | > 18 years | 3 | be over 18 years old | rule |
| NCT06756152 | age_max | 21 years | < 21 years | 3 | 14 | under the age of 21 years / Age over 21 years | rule | rule |
| NCT06756321 | age_max | 70 years | < 70 years | 6 | < 70 years | rule |
| NCT06758648 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06762002 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT06762626 | age_max | 40 years | < 40 years | 4 | aged < 40 years | rule |
| NCT06765005 | age_max | 18 years | < 18 years | 3 | <18 years old | rule |
| NCT06767137 | age_min | 18 years | > 18 years | 4 | Adults aged over 18 years | rule |
| NCT06768008 | age_max | 0.0767 years | < 0.0767 years | 3 | age less than 28 days | rule |
| NCT06771011 | age_min | 18 years | > 18 years | 3 | Older than 18 years old | rule |
| NCT06774014 | age_min | 18 years | > 18 years | 3 | Age >18 years | rule |
| NCT06779747 | age_min | 18 years | > 18 years | 3 | Age older than 18 years | rule |
| NCT06782464 | age_min | 18 years | > 18 years | 3 | Be over 18 years old | rule |
| NCT06782997 | age_min | 18 years | > 18 years | 3 | Patients > 18 years old | rule |
| NCT06794632 | age_min | 18 years | > 18 years | 4 | Aged > 18 years | rule |
| NCT06796595 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT06799780 | age_min | 18 years | > 18 years | 3 | over eighteen years of age | rule |
| NCT06800430 | age_min | 18 years | > 18 years | 5 | 10 | over 18 years of age / over 18 years of age | rule | rule |
| NCT06801067 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06813534 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT06816056 | age_min | 18 years | > 18 years | 5 | Over 18 years of age | rule |
| NCT06817746 | age_max | 1.4167 years | < 1.5 years | 5 | age below 18 months | rule |
| NCT06818760 | age_min | 18 years | > 18 years | 22 | Age > 18 years | rule |
| NCT06818916 | age_max | 18 years | < 18 years | 3 | Age<18 years old | rule |
| NCT06819228 | age_min | 18 years | > 18 years | 4 | age > 18 years | rule |
| NCT06819566 | age_max | 80 years | < 80 years | 3 | under 80 years | rule |
| NCT06819956 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06821243 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06821386 | age_max | 1.5 years | < 1.5 years | 3 | less than 18 months | rule |
| NCT06822465 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06822465 | age_max | 85 years | < 85 years | 4 | < 85 years | rule |
| NCT06824649 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT06829095 | age_min | 18 years | > 18 years | 7 | over 18 years | rule |
| NCT06833853 | age_min | 18 years | > 18 years | 9 | Age > 18 years | rule |
| NCT06836141 | age_max | 80 years | < 80 years | 4 | < 80 years | rule |
| NCT06850194 | age_min | 18 years | > 18 years | 3 | age above 18 years | rule |
| NCT06855810 | age_min | 0.0833 years | > 0.0833 years | 3 | Age older than 1 month | rule |
| NCT06855810 | age_max | 18 years | < 18 years | 3 | younger than 18 years | rule |
| NCT06858735 | age_min | 18 years | > 18 years | 3 | older than the age of 18 years | rule |
| NCT06859749 | age_min | 18 years | > 18 years | 3 | 11 | over 18 years of age / under 18 years of age | rule | rule |
| NCT06865768 | age_min | 18 years | > 18 years | 3 | aged > 18 years | rule |
| NCT06866925 | age_min | 18 years | > 18 years | 4 | Age > 18 | rule |
| NCT06868979 | age_min | 5 years | > 5 years | 7 | 15 | 24 | 32 | 40 | ≥ 5 to ≤ 35 years old / aged > 5 to < 60 years / ≥ 5 to ≤ 35 years old / ≥ 5 to ≤ 35 years old / aged > 5 to < 60 years | rule | rule | rule | rule | rule |
| NCT06872255 | age_min | 18 years | > 18 years | 7 | Age above 18 years | rule |
| NCT06875102 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06875414 | age_min | 18 years | > 18 years | 4 | age> 18 years | rule |
| NCT06878378 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT06880367 | age_max | 84 years | < 85 years | 4 | < 85 years | rule |
| NCT06881043 | age_min | 18 years | > 18 years | 3 | Age from over 18 to under 75 years | rule |
| NCT06881043 | age_max | 75 years | < 75 years | 3 | Age from over 18 to under 75 years | rule |
| NCT06881368 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT06885853 | age_min | 18 years | > 18 years | 3 | aged over 18 years | rule |
| NCT06887413 | age_min | 18 years | > 18 years | 3 | Age >18 | rule |
| NCT06887413 | age_max | 75 years | < 75 years | 3 | <75 years old | rule |
| NCT06899087 | age_min | 18 years | > 18 years | 3 | Adults aged >18 years | rule |
| NCT06899529 | age_min | 18 years | > 18 years | 3 | Subject age is > 18 | rule |
| NCT06903208 | age_min | 18 years | > 18 years | 3 | Patients >18 years old | rule |
| NCT06907498 | age_min | 18 years | > 18 years | 3 | 12 | Patients over the age of 18 / age below 18 years | low_confidence | rule |
| NCT06910813 | age_max | 5 years | < 6 years | 6 | 5 years and 364 days old | rule |
| NCT06913296 | age_min | 18 years | > 18 years | 3 | Age >18 years old | rule |
| NCT06914778 | age_max | 80 years | < 81 years | 11 | 81 yo or older | low_confidence |
| NCT06916455 | age_min | 60 years | > 60 years | 3 | Older than 60 years | rule |
| NCT06917950 | age_min | 18 years | > 18 years | 3 | The age of the patient is more than 18 | rule |
| NCT06925542 | age_max | 70 years | < 70 years | 3 | < 70 years of age | rule |
| NCT06926881 | age_min | 5 years | > 5 years | 5 | aged > 5 years | rule |
| NCT06928233 | age_min | 12 years | > 12 years | 6 | Above 12 years of age | rule |
| NCT06928714 | age_max | 18 years | < 18 years | 3 | Children <18 years old | rule |
| NCT06929871 | age_min | 18 years | > 18 years | 6 | 19 | over 18 years old / less than 18 years | rule | rule |
| NCT06931470 | age_min | 45 years | > 45 years | 3 | >45 years | low_confidence |
| NCT06932614 | age_min | 20 years | > 20 years | 3 | aged over 20 | rule |
| NCT06932614 | age_max | 80 years | < 80 years | 3 | under 80 | rule |
| NCT06932757 | age_min | 19 years | > 18 years | 7 | aged >18 years | rule |
| NCT06934499 | age_min | 18 years | > 18 years | 3 | Age more than 18 years | rule |
| NCT06936501 | age_min | 18 years | > 18 years | 3 | Men and women over 18 years old. | rule |
| NCT06937450 | age_min | 15 years | > 15 years | 4 | 12 | More than 15 years of age / Less than 15 years of Age | rule | rule |
| NCT06941532 | age_min | 3 years | > 3 years | 4 | Over 3 years of age | rule |
| NCT06953921 | age_min | 18 years | > 18 years | 3 | 11 | patients aged >18 years / age less than 18 years | rule | rule |
| NCT06959797 | age_min | 18 years | > 18 years | 3 | Age > 18 | rule |
| NCT06960096 | age_min | 18 years | > 18 years | 3 | Subjects above 18 years of age | rule |
| NCT06961175 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT06965504 | age_max | 80 years | < 80 years | 3 | < 80 years | rule |
| NCT06966271 | age_min | 18 years | > 18 years | 11 | Age over 18 years | rule |
| NCT06968611 | age_min | 30 years | > 30 years | 4 | Over 30 years of age | rule |
| NCT06970925 | age_min | 18 years | > 18 years | 6 | Age >18 years | rule |
| NCT06976125 | age_min | 18 years | > 18 years | 4 | Age >18 years old | rule |
| NCT06976658 | age_max | 74 years | < 75 years | 3 | <75 years | rule |
| NCT06980675 | age_min | 18 years | > 18 years | 4 | older than 18 years of age | rule |
| NCT06980701 | age_min | 18 years | > 18 years | 3 | >18 years of age | rule |
| NCT06983613 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT06985927 | age_min | 24 years | > 24 years | 3 | Patients over 24 years old | rule |
| NCT06988111 | age_min | 18 years | > 18 years | 3 | 10 | Age above 18 years / Age below 18 years | rule | rule |
| NCT06995040 | age_min | 18 years | > 18 years | 7 | above 18 | low_confidence |
| NCT07000838 | age_max | 65 years | < 65 years | 4 | 16 | Maximum age inferior to 65 y.o. / Age superiore to 65 y.o. | rule | rule |
| NCT07001566 | age_max | 65 years | < 65 years | 4 | under the age of 65 | rule |
| NCT07001826 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT07003308 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07004517 | age_min | 18 years | > 18 years | 3 | Age greater than 18 years | rule |
| NCT07004686 | age_max | 64 years | < 65 years | 3 | < 65 years old | rule |
| NCT07008183 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT07014085 | age_min | 18 years | > 18 years | 5 | over 18 years | rule |
| NCT07015203 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT07016321 | age_max | 65 years | < 65 years | 3 | 11 | Age 18 to 65 years / Age ≥65 years | rule | rule |
| NCT07017400 | age_min | 18 years | > 18 years | 3 | Adults >18 years | rule |
| NCT07019155 | age_min | 0.0833 years | > 0.0833 years | 2 | Age > 1 month old | rule |
| NCT07032974 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT07047053 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT07047144 | age_max | 2 years | < 2 years | 3 | <2 years old | rule |
| NCT07050641 | age_min | 18 years | > 18 years | 4 | over 18 years old | rule |
| NCT07056595 | age_min | 18 years | > 18 years | 3 | Adults (> 18 years) | rule |
| NCT07059325 | age_min | 18 years | > 18 years | 3 | >18 years old | rule |
| NCT07059325 | age_max | 65 years | < 65 years | 3 | <65 years old | rule |
| NCT07062614 | age_min | 18 years | > 18 years | 9 | over 18 | rule |
| NCT07062614 | age_max | 70 years | < 70 years | 9 | under 70 years of age | rule |
| NCT07064174 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07064174 | age_max | 65 years | < 66 years | 10 | Age 66 years or older | rule |
| NCT07076524 | age_min | 18 years | > 18 years | 3 | 9 | Adults >18 years / Adults >18 years | rule | rule |
| NCT07081399 | age_min | 18 years | > 18 years | 3 | Adult (>18 years) | rule |
| NCT07083401 | age_min | 19 years | > 19 years | 3 | Adults aged over 19 | rule |
| NCT07084103 | age_min | 18 years | > 18 years | 5 | over 18 years of age | rule |
| NCT07084129 | age_min | 0.0833 years | > 0.0833 years | 3 | Age >1 month | rule |
| NCT07084129 | age_max | 17 years | < 18 years | 3 | <18 years | rule |
| NCT07085104 | age_max | 74 years | < 75 years | 3 | < 75 years of age | rule |
| NCT07094269 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT07102264 | age_min | 18 years | > 18 years | 3 | older than 18 years | rule |
| NCT07106749 | age_max | 70 years | < 70 years | 3 | <70 years | rule |
| NCT07121595 | age_min | 18 years | > 18 years | 10 | Age > 18 | rule |
| NCT07123727 | age_max | 70 years | < 70 years | 3 | < 70 years | rule |
| NCT07124559 | age_max | 13 years | < 13 years | 6 | 7 | Children under 13 years old / Children aged 12 weeks to under 13 years old | rule | rule |
| NCT07126236 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT07138144 | age_min | 18 years | > 18 years | 3 | aged over 18 years | rule |
| NCT07138963 | age_max | 18 years | < 18 years | 4 | 10 | below age of 18 years / Patients above 18 years | rule | rule |
| NCT07151339 | age_min | 18 years | > 18 years | 3 | older than 18 yrs | rule |
| NCT07151521 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07152132 | age_min | 40 years | > 40 years | 3 | Patients above 40 years old | rule |
| NCT07154381 | age_min | 40 years | > 40 years | 3 | Age > 40 years | rule |
| NCT07154641 | age_min | 18 years | > 18 years | 3 | over 18 years old | rule |
| NCT07154654 | age_max | 6 years | < 6 years | 3 | less than 6 years | low_confidence |
| NCT07154667 | age_min | 5 years | > 4 years | 11 | ≤4 years old | rule |
| NCT07154667 | age_max | 20 years | < 21 years | 11 | ≥21 years old | rule |
| NCT07156214 | age_min | 18 years | > 18 years | 4 | age >18 years | rule |
| NCT07156214 | age_max | 80 years | < 80 years | 4 | <80 years | rule |
| NCT07161713 | age_min | 18 years | > 18 years | 3 | Adults over 18 years old | low_confidence |
| NCT07161869 | age_min | 18 years | > 18 years | 8 | Age > 18 years | rule |
| NCT07162415 | age_min | 18 years | > 18 years | 5 | age over 18 years | rule |
| NCT07164495 | age_min | 18 years | > 18 years | 4 | aged older than 18 years | rule |
| NCT07164885 | age_min | 18 years | > 18 years | 3 | aged over 18 years old | rule |
| NCT07170514 | age_min | 18 years | > 18 years | 4 | 9 | Age > 18 years / Age < 18 years | rule | rule |
| NCT07171099 | age_min | 0.5 years | > 0.5 years | 3 | aged over 6 months | rule |
| NCT07171099 | age_max | 3 years | < 3 years | 3 | under 3 years | rule |
| NCT07171983 | age_min | 18 years | > 18 years | 3 | onset after age 18 | low_confidence |
| NCT07173296 | age_min | 18 years | > 18 years | 4 | Age over 18 | rule |
| NCT07178600 | age_min | 18 years | > 18 years | 4 | Patients over 18 years of age | rule |
| NCT07186738 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT07201025 | age_min | 6 years | > 6 years | 5 | Ages >6 years old | rule |
| NCT07201480 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07202208 | age_min | 65 years | > 65 years | 3 | over 65 years old | rule |
| NCT07205354 | age_min | 70 years | > 70 years | 3 | aged over 70 | rule |
| NCT07210775 | age_min | 18 years | > 18 years | 5 | 12 | over 18 years old / under 18 years old | rule | rule |
| NCT07214337 | age_min | 18 years | > 18 years | 4 | Over the age of 18 years | rule |
| NCT07220096 | age_min | 18 years | > 18 years | 3 | Age greater than 18 years | rule |
| NCT07220096 | age_max | 50 years | < 50 years | 3 | under 50 years | rule |
| NCT07220512 | age_min | 55 years | > 55 years | 4 | Age > 55 years | rule |
| NCT07221851 | age_max | 17 years | < 18 years | 3 | Chronological age between ≥2 and <18 years | rule |
| NCT07222553 | age_max | 18 years | < 18 years | 5 | Age 2 to < 18 years at the time of screening | rule |
| NCT07226167 | age_min | 18 years | > 18 years | 3 | 9 | Over 18 years old / Under 18 years old | rule | rule |
| NCT07230886 | age_min | 17 years | > 17 years | 3 | Adult (>17 years old) | low_confidence |
| NCT07234695 | age_min | 40 years | > 40 years | 4 | Age over 40 years | rule |
| NCT07237009 | age_min | 60 years | > 60 years | 3 | over 60 years of age | rule |
| NCT07238985 | age_min | 18 years | > 18 years | 3 | adult patients (>18 years) | rule |
| NCT07241182 | age_min | 18 years | > 18 years | 4 | Age greater than 18 years | rule |
| NCT07252492 | age_min | 18 years | > 18 years | 5 | Subjects over 18 years of age | rule |
| NCT07264179 | age_min | 18 years | > 18 years | 3 | 8 | Age greater than 18 years / Age less than 18 years | rule | rule |
| NCT07270744 | age_min | 18 years | > 18 years | 5 | over 18 years old | rule |
| NCT07272499 | age_min | 14 years | > 14 years | 4 | Age > 14 years of age | rule |
| NCT07282782 | age_min | 18 years | > 18 years | 3 | over the age of 18 years | rule |
| NCT07284290 | age_max | 89 years | < 90 years | 5 | 53 | age < 90 / age < 90 | rule | rule |
| NCT07285226 | age_min | 60 years | > 60 years | 3 | Age > 60 years | rule |
| NCT07288684 | age_min | 50 years | > 50 years | 3 | Over the age of 50 | rule |
| NCT07289191 | age_min | 18 years | > 18 years | 3 | more than 18 years old | rule |
| NCT07292805 | age_min | 18 years | > 18 years | 3 | adult (>18 years) | rule |
| NCT07295652 | age_min | 18 years | > 18 years | 5 | 12 | Aged over 18 years / Aged over 18 years | rule | rule |
| NCT07300163 | age_min | 18 years | > 18 years | 3 | aged over 18 years | rule |
| NCT07301463 | age_max | 11 years | < 11 years | 5 | aged ≥2.5 to <11 years | rule |
| NCT07302256 | age_min | 60 years | > 60 years | 3 | Age over 60 years old | rule |
| NCT07309614 | age_max | 79 years | < 80 years | 7 | 18-<80 years of age | rule |
| NCT07311941 | age_min | 18 years | > 18 years | 3 | Age >18 | rule |
| NCT07330297 | age_min | 18 years | > 18 years | 5 | Age >18 years | rule |
| NCT07333612 | age_min | 18 years | > 18 years | 4 | 10 | Age > 18 years / Age < 18 years | rule | rule |
| NCT07342426 | age_min | 18 years | > 18 years | 5 | Adults aged above 18 years | rule |
| NCT07347171 | age_max | 75 years | < 75 years | 3 | <75 years | rule |
| NCT07348263 | age_max | 18 years | < 18 years | 11 | Age ≥18 years | rule |
| NCT07351799 | age_min | 20 years | > 20 years | 3 | Maternal age > 20 years of age | low_confidence |
| NCT07359547 | age_min | 40 years | > 40 years | 3 | >40 years of age | rule |
| NCT07361796 | age_min | 18 years | > 18 years | 3 | Ages more than 18 years | rule |
| NCT07364474 | age_min | 18 years | > 18 years | 6 | Age > 18 years | rule |
| NCT07370077 | age_min | 18 years | > 18 years | 3 | Age >18 years old | rule |
| NCT07370389 | age_min | 18 years | > 18 years | 3 | Ages more than 18 years | rule |
| NCT07374042 | age_min | 18 years | > 18 years | 4 | Older than 18 years of age | rule |
| NCT07384052 | age_max | 84 years | < 85 years | 3 | <85 years of age | rule |
| NCT07387900 | age_min | 21 years | > 21 years | 3 | Adult patients over 21 years | rule |
| NCT07390903 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT07398170 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT07399808 | age_min | 18 years | > 18 years | 3 | age over 18 years | rule |
| NCT07402187 | age_min | 18 years | > 18 years | 4 | Being over 18 years old | rule |
| NCT07411391 | age_min | 19 years | > 18 years | 3 | >18 years old | rule |
| NCT07425535 | age_min | 30 years | > 30 years | 6 | Over age 30 | rule |
| NCT07428902 | age_max | 1 years | < 1 years | 3 | under 12 months of age | rule |
| NCT07429864 | age_min | 18 years | > 18 years | 8 | 17 | Age ≥18 years / Age ≤18 years | rule | rule |
| NCT07431112 | age_min | 18 years | > 18 years | 3 | >18 years | rule |
| NCT07431112 | age_max | 74 years | < 75 years | 3 | <75 years of age | rule |
| NCT07433582 | age_min | 20 years | > 20 years | 3 | age >20 years | rule |
| NCT07433920 | age_min | 18 years | > 18 years | 4 | Age > 18 years | rule |
| NCT07435623 | age_min | 18 years | > 18 years | 3 | more than 18 years of age | rule |
| NCT07437742 | age_max | 40 years | < 40 years | 3 | 11 | age <40 years / age >=40 years | rule | rule |
| NCT07438938 | age_min | 18 years | > 18 years | 3 | Adult (over 18 years old) | rule |
| NCT07440186 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07440277 | age_max | 63 years | < 64 years | 5 | < 64 years | rule |
| NCT07442357 | age_min | 18 years | > 18 years | 3 | All patients > 18 years of age | rule |
| NCT07445438 | age_min | 2 years | > 2 years | 3 | 13 | aged > 2 year old / Age <2 year old | rule | rule |
| NCT07449793 | age_min | 18 years | > 18 years | 3 | Age above 18 years old | rule |
| NCT07450898 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT07453927 | age_min | 18 years | > 18 years | 4 | 10 | over 18 years of age / under the age of 18 | rule | rule |
| NCT07455994 | age_max | 17 years | < 18 years | 4 | 5 | Children<18 years / Children under 18 years of age | rule | low_confidence |
| NCT07458984 | age_min | 18 years | > 18 years | 6 | Age over 18 years | rule |
| NCT07459270 | age_max | 65 years | < 65 years | 8 | 38 | <65 years / <65 years | rule | rule |
| NCT07468461 | age_max | 18 years | < 18 years | 4 | pediatric age (<18 years) | rule |
| NCT07469163 | age_min | 18 years | > 18 years | 5 | Over 18 years old | rule |
| NCT07469566 | age_min | 5 years | > 5 years | 4 | Aged > 5 to < 50 years | rule |
| NCT07469566 | age_max | 50 years | < 50 years | 4 | Aged > 5 to < 50 years | rule |
| NCT07469761 | age_min | 18 years | > 18 years | 4 | age > 18 | rule |
| NCT07473687 | age_min | 18 years | > 18 years | 3 | 9 | aged >18 years / aged < 18 years | rule | rule |
| NCT07473843 | age_max | 17 years | < 18 years | 3 | Adolescents 12 to <18 years of age | rule |
| NCT07483086 | age_min | 18 years | > 18 years | 7 | Patients older than 18 years | rule |
| NCT07489534 | age_min | 14 years | > 14 years | 3 | Over 14 years old | rule |
| NCT07491237 | age_min | 18 years | > 18 years | 3 | Only patients aged > 18 years | low_confidence |
| NCT07492394 | age_max | 75 years | < 75 years | 5 | <75 years | rule |
| NCT07503821 | age_min | 18 years | > 18 years | 3 | >18 years | rule |
| NCT07508124 | age_max | 0.4167 years | < 0.5 years | 3 | < 6 months old | rule |
| NCT07513038 | age_max | 0.25 years | < 0.25 years | 3 | age <3 months | rule |
| NCT07513792 | age_min | 18 years | > 18 years | 3 | more than 18years old | rule |
| NCT07521462 | age_min | 18 years | > 18 years | 4 | Age: > 18 years | low_confidence |
| NCT07523802 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT07524231 | age_min | 18 years | > 18 years | 3 | Being over 18 years old | rule |
| NCT07527403 | age_min | 18 years | > 18 years | 3 | Patients over 18 | rule |
| NCT07528495 | age_max | 70 years | < 70 years | 3 | 27 | less than 70 years / > 70 years | rule | rule |
| NCT07528729 | age_min | 18 years | > 18 years | 3 | All patients >18 years old | rule |
| NCT07533149 | age_max | 13 years | < 13 years | 5 | less than 13 years | rule |
| NCT07534319 | age_min | 18 years | > 18 years | 3 | >18 years old | rule |
| NCT07545473 | age_min | 30 years | > 30 years | 3 | Aged over 30 years | rule |
| NCT07549347 | age_max | 64 years | < 65 years | 3 | < 65 years old | rule |
| NCT07551856 | age_min | 18 years | > 18 years | 3 | Aged >18 years | rule |
| NCT07553182 | age_max | 18 years | < 18 years | 5 | subject 8 to <18 years of age | rule |
| NCT07553273 | age_min | 18 years | > 18 years | 6 | 16 | aged ≥ 18 years / Patients ≤ 18 years old | rule | rule |
| NCT07558564 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT07562100 | age_min | 20 years | > 20 years | 3 | > 20 years old | rule |
| NCT07562100 | age_max | 70 years | < 70 years | 3 | younger than 70 years old | rule |
| NCT07573150 | age_max | 17 years | < 18 years | 3 | Age 3 to less than 18 years | rule |
| NCT07573371 | age_min | 18 years | > 18 years | 6 | adults and >18 years | rule |
| NCT07579286 | age_min | 60 years | > 59 years | 4 | age> 59 years | rule |
| NCT07585643 | age_max | 15 years | < 16 years | 3 | Children (<16 years old) | low_confidence |
| NCT07594743 | age_min | 18 years | > 18 years | 4 | age >18 years old | rule |
| NCT07595705 | age_min | 18 years | > 18 years | 12 | above 18yrs | rule |
| NCT07600736 | age_max | 21 years | < 22 years | 3 | <22 years | rule |
| NCT07603973 | age_min | 50 years | > 50 years | 3 | Men and women > 50 years | rule |
| NCT07605715 | age_min | 60 years | > 60 years | 3 | older than 60 years | low_confidence |
| NCT07610538 | age_min | 18 years | > 18 years | 3 | Aged over 18 years | rule |
| NCT07614152 | age_max | 12 years | < 12 years | 3 | < 12 years | rule |
| NCT07618403 | age_min | 50 years | > 50 years | 4 | over 50 years of age | rule |
| NCT07627282 | age_min | 18 years | > 18 years | 3 | Patient > 18 years old | rule |
| NCT07636382 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT07641985 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT07642960 | age_min | 18 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07664956 | age_min | 18 years | > 18 years | 3 | 13 | Age >18yo / Age <18yo | rule | rule |
| NCT07668687 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT07670611 | age_max | 18 years | < 18 years | 3 | younger than 18 years of age | rule |
| NCT07674134 | age_min | 18 years | > 18 years | 3 | aged over 18 years | rule |
| NCT07675733 | age_min | 18 years | > 18 years | 4 | Age greater than 18 years old | rule |
| NCT07678177 | age_min | 19 years | > 19 years | 3 | Subjects over 19 years of age | rule |
| NCT07678931 | age_max | 18 years | < 18 years | 3 | <18 years | rule |
| NCT07679828 | age_max | 75 years | < 75 years | 4 | <75 years | rule |
| NCT07682948 | age_max | 54 years | < 55 years | 3 | less than 55 years | rule |
| NCT07691255 | age_min | 18 years | > 18 years | 3 | Age > 18 | rule |
| NCT07699380 | age_max | 69 years | < 70 years | 3 | to <70 years of age | rule |
| NCT07702292 | age_max | 79 years | < 80 years | 4 | < 80 years of age | rule |
| NCT07709143 | age_min | 16 years | > 16 years | 3 | age over 16 years old | rule |
| NCT07721779 | age_max | 16 years | < 16 years | 4 | Aged between 5 - <16 years | rule |
| NCT07724275 | age_min | 18 years | > 18 years | 7 | over the age of 18 | rule |
| NCT07730814 | age_max | 3 years | < 3 years | 3 | Age 6 months to <36 months | rule |
| NCT07732699 | age_max | 12 years | < 12 years | 3 | to <12 years. | rule |
| NCT07739914 | age_max | 80 years | < 80 years | 3 | or <80 years | low_confidence |
| NCT07741292 | age_min | 61 years | > 60 years | 4 | Age older than 60 years | rule |
| NCT07741825 | age_min | 18 years | > 18 years | 3 | Are > 18 years old | rule |
| NCT07747298 | age_min | 19 years | > 19 years | 4 | Aged >19 y | rule |
| NCT07748832 | age_min | 0.0767 years | > 0.0767 years | 3 | older than 28 days | rule |
| NCT07748832 | age_max | 4 years | < 4 years | 3 | under 4 years of age | rule |
| NCT07750717 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT07764029 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT07764133 | age_min | 18 years | > 18 years | 4 | Age >18 years | rule |
| NCT07775391 | age_min | 18 years | > 18 years | 3 | Aged 18 to 40 years | rule |
| NCT07775391 | age_max | 40 years | < 40 years | 3 | Aged 18 to 40 years | rule |
| NCT07779109 | age_min | 18 years | > 18 years | 3 | Aged > 18 years | rule |
| NCT07781137 | age_min | 18 years | > 18 years | 3 | 8 | Age greater than 18 / Age less than 18 | rule | rule |
| NCT07784894 | age_max | 64 years | < 65 years | 3 | Participant is 18 to <65 years of age | rule |
| NCT07785102 | age_min | 18 years | > 18 years | 3 | +18 years old | rule |
| NCT07785141 | age_max | 17 years | < 18 years | 4 | Age <18 | rule |
| NCT07804121 | age_min | 18 years | > 18 years | 3 | An adult over the age of 18 years old | low_confidence |
| NCT07805174 | age_min | 18 years | > 18 years | 3 | Being over 18 years of age | rule |
| NCT07816783 | age_min | 18 years | > 18 years | 3 | Age > 18 years | rule |
| NCT07826936 | age_min | 18 years | > 18 years | 3 | 10 | Over 18 years of age / Under 18 years of age | rule | rule |
| NCT07836751 | age_min | 18 years | > 18 years | 3 | age over 18 | low_confidence |
| NCT07838181 | age_min | 18 years | > 18 years | 3 | Over 18 years of age | rule |
| NCT07840391 | age_max | 80 years | < 80 years | 10 | Age <80 years | rule |
| NCT07841509 | age_min | 18 years | > 18 years | 3 | above 18 years old | low_confidence |
| NCT07844655 | age_min | 19 years | > 18 years | 3 | Age over 18 years | rule |
| NCT07854912 | age_min | 18 years | > 18 years | 4 | Be over 18 years of age | rule |
| NCT07856225 | age_min | 18 years | > 18 years | 3 | older than 18 years | rule |
| NCT07860580 | age_max | 17 years | < 18 years | 5 | 13 | Age under 18 years / Age under 18 years | rule | rule |
| NCT07887945 | age_max | 15 years | < 15 years | 3 | Children under 15 years old | rule |
| NCT07897214 | age_min | 18 years | > 18 years | 3 | over 18 years of age | rule |
| NCT07900100 | age_min | 18 years | > 18 years | 3 | adult patients (>18 years) | rule |
| NCT07909486 | age_min | 18 years | > 18 years | 3 | aged >18 years | rule |
| NCT07909538 | age_max | 59 years | < 60 years | 4 | less than 60 years | rule |
| NCT07911007 | age_min | 30 years | > 30 years | 5 | 16 | age at diabetes diagnosis >30years / age >30 years | low_confidence | rule |
| NCT07917117 | age_min | 18 years | > 18 years | 3 | Patients over 18 years old | rule |
| NCT07917338 | age_min | 19 years | > 18 years | 4 | Adults aged >18 | rule |
| NCT07917338 | age_max | 69 years | < 70 years | 4 | <70 years | rule |
| NCT07933653 | age_min | 18 years | > 18 years | 4 | Age greater than 18 years | rule |
| NCT07933653 | age_max | 70 years | < 70 years | 4 | less than 70 years | rule |
| NCT07953881 | age_max | 75 years | < 75 years | 6 | <75 years | rule |
| NCT07955909 | age_min | 18 years | > 18 years | 3 | The age is greater than 18 years old | rule |
| NCT07955909 | age_max | 80 years | < 80 years | 3 | less than 80 years old | rule |
| NCT07959471 | age_max | 17 years | < 18 years | 3 | Younger than 18 years | rule |
| NCT07962682 | age_min | 18 years | > 18 years | 3 | Patients over 18 years of age | rule |
| NCT07963670 | age_max | 18 years | < 18 years | 3 | Children younger than 18 years | rule |
