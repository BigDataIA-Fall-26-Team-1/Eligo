# Crosscheck: LLM age and sex rules vs registry fields (snapshot 20261201T0531Z)

Scope: 30 trials (reports/sample.json); prompt v1; line categories included: rule, low_confidence. Measured by src/eligo/crosscheck.py.

Agreement rate = agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced a rule. structured_only and both_unrestricted are not conflicts and are outside the rate.

| field | agree | boundary | disagree | llm_only | structured_only | both_unrestricted | agreement rate |
|---|---|---|---|---|---|---|---|
| age_min | 0 | 0 | 0 | 0 | 30 | 0 | n/a |
| age_max | 0 | 0 | 0 | 0 | 18 | 12 | n/a |
| sex | 0 | 0 | 0 | 0 | 2 | 28 | n/a |
| all | 0 | 0 | 0 | 0 | 50 | 40 | n/a |

## disagree

None.

## boundary

None.
