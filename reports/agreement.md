# Crosscheck: LLM age and sex rules vs registry fields (snapshot 20261201T0531Z)

Scope: 30 trials (reports/sample.json); prompt v1; line categories included: rule, low_confidence. Measured by src/eligo/crosscheck.py.

Agreement rate = agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced a rule. structured_only and both_unrestricted are not conflicts and are outside the rate.

| field | agree | boundary | disagree | llm_only | structured_only | both_unrestricted | agreement rate |
|---|---|---|---|---|---|---|---|
| age_min | 19 | 1 | 0 | 0 | 10 | 0 | 19/20 = 0.950 |
| age_max | 12 | 0 | 2 | 0 | 5 | 11 | 12/14 = 0.857 |
| sex | 1 | 0 | 1 | 0 | 1 | 27 | 1/2 = 0.500 |
| all | 32 | 1 | 3 | 0 | 16 | 38 | 32/36 = 0.889 |

## disagree

| nct_id | field | registry | LLM | line_no | source_span | line_category |
|---|---|---|---|---|---|---|
| NCT07083336 | age_max | unbounded | <= 75 years | 4 | Age between 18 and 75 years | rule |
| NCT07702890 | age_max | 75 years | <= 55 years | 6 | 13 | 19 | 25 | aged between 18-55 years / aged between 18-55 years / aged between 18-75 years / aged between 18-75 years | rule | rule | rule | rule |
| NCT07702890 | sex | ALL | MALE | 13 | Male participants | rule |

## boundary

| nct_id | field | registry | LLM | line_no | source_span | line_category |
|---|---|---|---|---|---|---|
| NCT07911007 | age_min | 30 years | > 30 years | 5 | 16 | age at diabetes diagnosis >30years / age >30 years | low_confidence | rule |
