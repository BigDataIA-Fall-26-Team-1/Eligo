# Part 10: Evaluation

Labels used: **measured** (with its file), **estimate**, **publisher-reported**, **target**. Status labels:
**built**, **planned**, **stretch**.

## The plan came first

- `docs/evaluation_plan.md` was first committed on 15 December 2026 at 00:59 (-0500), commit b6f5509. That was
  before anyone labelled:
  - Preksha's B1 labels were first committed on 16 December 2026 at 20:24;
  - Pranav's overlap labels on 16 December at 23:34;
  - the reconciled gold file on 17 December at 15:51 (git history of `reports/golden_labels_*.csv` and
    `reports/golden_labels.csv`).
- The plan fixes every target, sample, metric, owner and date. Its rules (section 1):
  1. Targets are not changed after measuring. A miss is written as "target missed".
  2. A method fix after the commit is logged in section 14 with the date and the reason.
  3. Every sample is drawn by md5 order with the query written in the plan.
  4. Labellers do not see AI output until their labels are committed.
  5. Every proportion is given as k of n with a 95% Wilson interval.
- Section 14 lists 7 changes after the commit, each dated and each decided before the affected result was
  seen. The largest is item 5. B4 and B3 extended use the current matching output (189 living patients, lab
  matching #116, the #142 mapping) instead of the frozen file, "because the checks should judge the system as
  delivered". It was decided before any pair was judged.
- Who did what (plan section 2): Preksha labelled the 120 B1 lines and judged B3 extended. Pranav labelled the 40
  overlap lines and judged B1-P. Pradyumna built the sheets, did all scoring, decided item equivalence and judged
  B4. He labelled no B1 line and judged no B1-P rule.

## Every benchmark in one table

| Id | What it checks | Target | Result | Met or missed | Source |
|---|---|---|---|---|---|
| B1 | Recall: does extraction write the rules a correct reading needs? (120 random LLM lines) | at least 0.70 | 17 of 40 gold rules = 0.425 (95% Wilson 0.285 to 0.578) | **target missed** | `reports/eval_golden.md` |
| B1-P | Precision: is each rule extraction writes exactly right? (60 rule lines, 78 AI rules) | at least 0.90 (README 9.1) | 48 of 78 = 0.615 (0.504 to 0.716) | **target missed**; a deviation from README 9.1 | `reports/eval_golden.md` |
| B2 | Do two people label the same line the same way? (40 overlap lines) | Cohen's kappa at least 0.70 | kappa 0.726; raw agreement 32 of 40 = 0.800 (0.652 to 0.895), no target | target met | `reports/eval_golden.md` |
| Crosscheck | Do the model's age and sex rules agree with the registry fields? | at least 0.85 (README 9.1) | 30 trials: 32 of 36 = 0.889. Wide: 8,275 of 10,069 = 0.822 | 30 trials: met. Wide: **target missed** | `reports/agreement.md`, `reports/agreement_wide.md` |
| B3, first | Are excluded pairs correct? (3 December, 50 patients) | at least 18 of 20 | 19 of 20 | target met | `reports/spot_check_matching.md` |
| B3 extended | Is each matching outcome correct? (20 pairs per outcome, 189 patients) | at least 18 of 20 per outcome | excluded 19 of 20; possible_needs_info 20 of 20; possible_match 19 of 20 | all three met | `reports/eval_matching.md` |
| B4 | Are the exclusions Eligo finds beyond the registry fields correct? | at least 18 of 20 | 20 of 20 = 1.000 (0.839 to 1.000) | target met | `reports/eval_baseline.md`, `reports/eval_baseline_check.md` |
| Chia | Do our fields agree with an independent annotated corpus? (10,623 aligned lines) | none | precision 1,901 of 2,115 = 0.899 (0.885 to 0.911); recall 1,901 of 9,552 = 0.199 (0.191 to 0.207); recall on lines Eligo encoded as rules 1,901 of 2,375 = 0.800 (0.784 to 0.816) | no target | `reports/eval_chia.md` |
| Agent (v4) | Does the agent explain with exact quotes and decline what it must? (18 questions) | none | 14 passed every check first time; 1 out-of-scope decline; 3 eligibility questions declined with no LLM call; every citation word for word; 3 answers wrong or weak when read by hand (F03, R08, R10) | no target | `reports/agent_eval.md`, `reports/agent_eval_v4_fixture.md`, `docs/status.md` |
| B5 | Is screening a pair faster with Eligo's output? (10 pairs, one reader) | none (indicative only) | median 0.8 minutes per pair from the text, 0.47 with Eligo; 3 of 10 decisions differ from Eligo's rollup, all text-arm "needs information" against Eligo "excluded" | no target | `reports/eval_timing.md` |
| B6 | What do a line, an answer and a request cost, and how fast are they? | none | see the B6 table below | no target | `reports/eval_cost_latency.md` |
| TREC | Does matching agree with TREC Clinical Trials judgments? | none | not run | stretch | `docs/evaluation_plan.md` section 12 |

Notes:
- All results are measured. All targets are targets from the plan. The B1 recall and B2 kappa targets are new in
  the plan. README 9.1 lists only the precision and crosscheck targets (`docs/status.md`).
- **B1-P is a deviation from the proposal.** README section 9.1 promised "field-level precision at least 0.90".
  We measured 0.615. The target was not lowered (plan rule 1).
- B3 extended has no Wilson intervals in `reports/eval_matching.md`, although plan rule 5 asks for them. See
  `sources_and_gaps.md`.
- The two wrong B3 extended pairs (`reports/eval_matching.md`):
  - excluded: NCT07602036, where type 2 diabetes is one branch of an OR, the same error as on 3 December;
  - possible_match: NCT07467460 line 12, where the rule checks the Alzheimer's diagnosis but the line also needs
    positive amyloid biomarkers.

### B5: timed screening (no target; `reports/eval_timing.md`)

- Pairs 1 to 5 were screened from the criteria text and the patient facts. Pairs 6 to 10 also had the app's
  "Screen a patient" view.
- Median minutes per pair: text arm 0.8 (0.75, 0.8, 0.4, 1, 1.03); Eligo arm 0.47 (0.82, 0.88, 0.47, 0.3, 0.27).
- In 3 of 10 pairs my decision differed from Eligo's rollup. All three were in the text arm: I wrote "needs
  information" where Eligo says "excluded".
- This is indicative only. There was one reader, who knows the system and had seen a dry-run listing of Eligo's
  rollups before timing. The pairs differ between arms. The Eligo-arm times include finding the trial in the app.

### B6: cost and latency (no target; `reports/eval_cost_latency.md`)

| What | Median | 90th percentile | Label |
|---|---|---|---|
| Extraction, one interactive call (624 cache entries): input tokens | 4,012 | 4,060.7 | measured |
| Extraction: output tokens | 106 | 200 | measured |
| Extraction: `latency_ms` (includes SDK retries; max 349,770; 4 entries over 10 s) | 793 | 1,215 | measured |
| Batch cost per line: wide run 1 (20 lines), wide run 2 (131,496 lines), chia (11,652 lines) | $0.000075, $0.000061, $0.000060 | | estimate (`reports/batch_spend.json`; the Console bill is the authority) |
| Agent, per LLM call (62 calls): input tokens | 7,084.5 | 14,103.8 | measured |
| Agent, per call: `latency_ms` | 2,360.5 | 3,118.9 | measured |
| Agent, cost per answer (60 answers, prompts v1 to v4) | $0.000987 | $0.001822 | estimate (measured tokens at the publisher-reported price) |
| API `POST /screen` (local, replay, not AWS; 20 requests) | 13.1 ms | 14.3 ms (max 19.7) | measured |
| API `GET /screen/{screen_id}/why`, recorded question R03 | 2,493 ms | 2,861 ms (max 4,231) | measured |
| API `GET /trials/NCT07083336/patients` (189 patients) | 197 ms | 234 ms (max 284) | measured |

Machine for the API timing: 13th Gen Intel Core i7-1360P, 16 logical CPUs, 7.6 GiB RAM, Ubuntu 26.04.1 LTS on
WSL2, Python 3.11.18 (`reports/eval_cost_latency.md`). The /why time in replay is mostly the agent's data layer
being rebuilt on every request. There is no LLM call in replay (see Part 7).

## Per rule versus per outcome: both results are true

- **B1-P checks each rule on its own.** It must equal what a labeller following the guide would write
  (field, op, value, unit, item and window), and be true on its own. 48 of 78 rules were right (0.615):
  **target missed**.
- **B3 and B4 check what a coordinator sees**: the rollup for a patient and trial. B3 extended: 58 of 60 pairs
  correct (19 + 20 + 19). B4: 20 of 20 Eligo-only exclusions correct. **Targets met.**

These do not contradict each other. They measure different things:
- A rule can be wrong without changing the outcome. Examples: a BMI rule the patient passes anyway; a wrong rule
  on a trial that another rule already excludes; a wrong rule whose term is not mapped, so it gives unknown
  instead of a wrong fail.
- The outcome checks drew mostly simple lines. B4's draw held only lines with one condition or one threshold,
  and no OR inside a line (`docs/status.md`, B4 row).
- We did **not** measure how many of the 30 wrong rules change an outcome. So the right summary is: the rules
  are often not exactly right, but the outcomes we checked by hand were right at the target rate.
- Unknowns and manual-review lines still go to the coordinator, who decides.

## Why B1-P is low

The 30 wrong rules, grouped from the judge's notes in `reports/golden_precision_sheet.csv` (a breakdown, no
target; grouping by Pradyumna; `docs/status.md`):

| Group | Type | Count | Rows |
|---|---|---|---|
| **Would cause a wrong exclusion (16)** | OR inside an inclusion line, encoded as AND | 7 | P058 to P062, P067, P068 |
| | AND conjunction | 3 | P034, P077, P078 |
| | Dropped exception ("unless ...") | 2 | P051, P064 |
| | Conditional or stratified line | 3 | P001 to P003 |
| | Polarity inversion | 1 | P065 |
| **Incomplete or stricter than the labelling guide (13)** | Partly out-of-catalog line not declined whole | 7 | P006, P021, P035, P042, P055, P071, P072 |
| | BMI | 4 | P029, P030, P050, P054 |
| | Bundled terms | 2 | P041, P076 |
| **Other (1)** | Drops "active" and the HCV lab criteria | 1 | P004 |

- The first group matters most. These rules could exclude a patient who should not be excluded. OR inside one
  line alone is 7 of 30.
- BMI: the labelling guide lists BMI as out of catalog. Extraction prompt v1 does not mention BMI. The model
  encoded it as `lab_range`, and `mappings/labs_v1.csv` maps it to LOINC 39156-5. So this group is partly a
  difference between the guide and the system, not only a model error.

**Why B1 recall is low** (measured, `docs/status.md`, from `src/eligo/eval_golden.py`):
- 19 of the 23 missed gold rules sit on 11 lines the model did not encode as rules:
  - declined (14 rules: out_of_catalog 10, ambiguous 4);
  - refused (3, both_rule_and_decline);
  - marked low_confidence (2).
- The other 4 are on 2 lines where the model wrote rules (G090, G107).
- One line, G096, holds 6 of the 23.
- So most of the recall loss comes from the model declining instead of guessing. That is the conservative
  design, and this is its cost.

## Why Chia precision (0.899) and B1-P (0.615) differ

- **Chia precision counts a field as present.** A hit is when Chia has a concept of a field on a line, and Eligo
  has a rule of the same field on the same line. "Values are not compared" (`reports/eval_chia.md`).
- **B1-P counts a rule as right only if it is exactly right.** It must equal a rule that a labeller following the
  guide would write, compared on field, op, value, unit, item and window. "Each rule must be true on its own". A
  rule on a line the guide says to decline is wrong (`docs/evaluation_plan.md` sections 4 and 4a).
- So the model usually picks the right kind of rule for a line (0.899), but often gets its content wrong (0.615).
- Chia recall is 0.199 on all aligned lines because Eligo declines lines outside its 8 fields, while Chia
  annotates every concept. On the lines Eligo did encode, recall is 0.800.

## What we would fix next (future work, not built)

1. **Prompt v2, OR inside a line.** Write an OR-group, or decline the whole line, instead of AND rules. Matching
   needs OR-group support too (planned in `docs/status.md`).
2. **Prompt v2, partial lines.** Decline a line whole when part of it is outside the catalog, so no stricter or
   incomplete rule reaches matching.
3. **Cohorts.** Detect cohort labels written inside the text ("Part 1", "for healthy controls:") and route those
   lines like cohort headings.
4. **BMI.** Decide whether BMI is in the catalog, then align the prompt, the labelling guide and
   `labs_v1.csv`.
5. **Agent /why speed.** Build the agent's data layer once per process instead of on every request.
6. **Open a trial directly from the results.** In B5, most of one Eligo-arm pair's time went to finding the trial in
   the list (`reports/eval_timing.md`, pair 6). A link from each result to its trial would remove that step.

Prompt v2 was not built before the final. It would invalidate the extraction caches (the wide recording cost
about $8.00 as an estimate, `reports/batch_spend.json`) and the agent recording (decided 15 December 2026,
`docs/status.md`). After a v2, B1 and B1-P would need new judgments on new output.

## Context: deployment and the scheduled pipeline

These facts do not feed any benchmark above. They show where the evaluated system runs.

**AWS (Part 9): deployed and smoke-tested on 17 December 2026.**
- PR #165 (deploy templates, a deploy-on-merge workflow with OIDC, smoke-test evidence) and PR #166 (OIDC trust)
  were merged on 17 December 2026. The templates are in `deploy/`, and `docs/deployment.md` describes the setup.
- One ECS task runs the app, the API and the MCP server with 1 vCPU and 4 GB (`deploy/ecs-taskdef.json`).
- Smoke test (`reports/deploy_smoke_ledger.txt`): ledger rows read from the CloudWatch log group `/ecs/eligo-api`
  on 17 December 2026 at 18:05 UTC, image tag bba60fc. They hold 4 MCP tool calls and 1 agent call.
- The public address serves only the Streamlit app. The API and the MCP server are reachable only from inside the
  same task, by design (`docs/deployment.md`). A GET to `/health` through CloudFront on 18 December 2026 at
  03:22:45 UTC returned HTTP 200 with the Streamlit page, as that design predicts.
- **The deployed agent now runs live** (PR #184): the API is in record mode, with the Anthropic key in AWS Secrets
  Manager (`eligo/anthropic-api-key`) and a $20 monthly spending limit on its workspace. Local runs and CI stay in
  replay with no key.

**Airflow.** The DAG `eligo_daily` is Preksha's work (PR #157). Its AWS deployment is Pranav's (PR #172).
- An ECS service `eligo-airflow`, task definition `eligo-airflow:2`, image tag def0f8e, with `data=fixture`
  (`reports/airflow_deploy_runs.txt`). The task has 1 vCPU and 3 GB, and the Airflow UI sits behind its own
  CloudFront distribution (`deploy/ecs-taskdef-airflow.json`, `deploy/cloudfront-airflow.json`).
- Two scheduled runs, read from the Airflow API on 18 December 2026 at 00:11 UTC
  (`reports/airflow_deploy_runs.txt`): the runs for 17 and 18 December both succeeded, in about 36 s and 15 s.
  In each, 11 tasks succeeded (acquire through match) and 4 were skipped (extract_wide, extract_chia,
  crosscheck_wide, match_wide).
- These runs use the 7-trial fixture, not the full snapshot. No benchmark number above comes from Airflow.
