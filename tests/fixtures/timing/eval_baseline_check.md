# B4 hand check: Eligo-only exclusions (Part 10, #123)

Constructed fixture for tests/test_eval_timing.py: three B4 pairs in the B4 sheet format.

| # | patient | age | sex | trial | failing rule(s): section, line, field, reason, source_span | clean_text of the line(s) | correct? (yes/no) | note |
|---|---|---|---|---|---|---|---|---|
| 1 | t5f00008 | 68 | M | NCT90000011 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "type 2 diabetes" | line 3: Adults with type 2 diabetes | yes |  |
| 2 | t5f00010 | 66 | M | NCT90000012 | inclusion, line 3, condition_present: not in record (active, 1 mapped code); span "type 2 diabetes" | line 3: Adults with type 2 diabetes | yes |  |
| 3 | 922fb35e | 76 | M | NCT90000011 | exclusion, line 8, condition_present: found 59621000 (on record); span "hypertension" | line 8: hypertension | yes |  |
