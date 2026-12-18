# Related work

We compare Eligo with two published systems: TrialGPT and Criteria2Query. Eligo's column comes from our repo. The
other two columns hold only facts from the papers (see References). Where those facts do not cover a cell, it
says "not stated in the parts we read".

## Comparison table

| Question | Eligo (this project) | TrialGPT | Criteria2Query |
|---|---|---|---|
| Citation | n/a | Jin Q. et al., Nature Communications 15:9074 (2024) | Yuan C. et al., JAMIA 26(4):294-305 (2019) |
| How it works | Routing in code, then an LLM turns one criteria line into typed rules or a decline; code validates the rules; SQL-style matching in code (`src/eligo/extract.py`, `contract.py`, `match.py`) | Three modules: retrieval, matching, ranking | Hybrid machine-learning and rule pipeline |
| Is an LLM used? | Yes, `claude-haiku-5-5`, for extraction and for explaining results (`params.yaml`) | Yes | No |
| What is the output? | Typed rules in a closed catalog of 8 fields, or a decline with a reason; then pass, fail or unknown per rule and a rollup per patient and trial | Per criterion: an explanation, relevant sentence locations and an eligibility label; then trial-level scores | An executable OMOP CDM cohort query |
| Does the LLM decide eligibility? | No. The LLM only writes rules. Code matches. A coordinator decides. The agent declines eligibility questions before any LLM call (`reports/agent_eval.md`, D01 and D02) | Yes. The LLM predicts eligibility criterion by criterion | No LLM is used |
| What is validated, and how? | Pydantic contract with 5 refusal codes; every quote word for word in the line; age and sex rules crosschecked against registry fields; low-confidence rules kept out of matching; agent quotes and rollup claims checked in code | Not stated in the parts we read | Not stated in the parts we read |
| How is missing patient data handled? | `unknown`, never a guess (with synthetic data, a mapped condition missing from the record counts as absent) | Not stated in the parts we read | Not stated in the parts we read |
| Data | ClinicalTrials.gov snapshot 20261201T0531Z, 613,955 studies (measured, `reports/manifest.json`); a 30-trial and a 9,918-trial sample; 189 living Synthea patients; the Chia corpus for comparison | Three cohorts of 183 synthetic patients; over 75,000 trial annotations (SIGIR 2016 collection, TREC Clinical Trials 2021 and 2022) | Not stated in the parts we read |
| Patient data: real or synthetic? | Synthetic only (Synthea) | Synthetic patients | Not stated in the parts we read |
| Main results | B1 recall 0.425 and B1-P precision 0.615, both targets missed; B2 kappa 0.726; B3 extended 58 of 60 and B4 20 of 20 outcomes correct; Chia precision 0.899 (measured, `reports/eval_golden.md`, `eval_matching.md`, `eval_baseline.md`, `eval_chia.md`) | 87.3% criterion-level accuracy on 1,015 expert-checked pairs | F1 0.795 for entity recognition and 0.805 for relation extraction; entity normalization accuracy 0.514 |
| Speed or time saved | B5: median 0.8 minutes per pair from the text, 0.47 with Eligo; one reader, 10 pairs, indicative only (measured, `reports/eval_timing.md`) | A user study found 42.6% less screening time | 1.22 s per criterion |
| Is a person in the loop? | Yes: low-confidence rules, crosscheck conflicts, every condition mapping row, every patient-trial decision | Not stated in the parts we read | Version 2.0 (Fang et al., JAMIA 2022) added user correction of parsing and concept mapping |
| Reproducible without the API? | Yes: record once, replay with no key; the whole pipeline runs on a 7-trial committed fixture in CI | Not stated in the parts we read | Not stated in the parts we read |

## How Eligo relates to them

Eligo is closer to Criteria2Query than to TrialGPT. Like Criteria2Query, it turns criteria text into a structure
that a computer can run. TrialGPT instead asks the LLM to judge eligibility. In Eligo the LLM never judges. It only
writes rules, code matches them, missing data gives "unknown", and a coordinator makes every decision. Our numbers
cannot be compared directly with theirs. The data, the tasks and the metrics are different. For example, our B5
timing is one reader and 10 pairs, while TrialGPT's time saving comes from a user study.

## References

1. Jin Q. et al. Matching patients to clinical trials with large language models. Nature Communications 15:9074
   (2024). doi:10.1038/s41467-024-53081-z
2. Yuan C. et al. Criteria2Query: a natural language interface to clinical databases for cohort definition.
   Journal of the American Medical Informatics Association 26(4):294-305 (2019). doi:10.1093/jamia/ocy178
3. Fang Y. et al. Combining human and machine intelligence for clinical trial eligibility querying. Journal of the
   American Medical Informatics Association 29(7):1161-1171 (2022). doi:10.1093/jamia/ocac051
