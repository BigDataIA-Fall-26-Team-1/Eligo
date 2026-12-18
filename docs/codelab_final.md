summary: Eligo final project journey: clinical trial pre-screening from free-text eligibility criteria, from raw registry to a deployed, evaluated system
id: eligo-final
categories: Data Engineering, Big Data, LLM, Cloud
tags: dvc, duckdb, airflow, snowflake, pydantic, claude, mcp, langgraph, fastapi, streamlit, aws, ecs
status: Published
authors: Preksha, Pradyumna, Pranav
feedback link: https://github.com/BigDataIA-Fall-26-Team-1/eligo/issues

# Eligo: Clinical Trial Pre-Screening, Final Project

## Overview
Duration: 0:03

Eligo turns the free-text eligibility criteria of clinical trials into validated, machine-checkable rules, and
pre-screens patients against them with a reason and the exact criterion behind every answer. A clinical research
coordinator makes every decision; Eligo never decides eligibility.

This Codelab is our project journey: the problem, the architecture and services, every stage of the pipeline,
the challenges we hit and how we solved them, and the metrics that tell us whether it works. Each step ends with
what to show in the demo video.

### Links

| What | Where |
|---|---|
| Deployed app | https://d120v1g3ieyprh.cloudfront.net |
| Deployed Airflow | https://d322e0pu7zufwh.cloudfront.net (login: user admin, password in the Canvas submission) |
| Repository | https://github.com/BigDataIA-Fall-26-Team-1/eligo |
| Kanban board | https://github.com/orgs/BigDataIA-Fall-26-Team-1/projects/2: GitHub Project "Eligo Delivery Roadmap" |
| Video | Link added after recording (also in the README and the Canvas submission) |
| Proposal Codelab (4 December) | [eligo-proposal](../eligo-proposal/) |

### How numbers are labelled
Every number names the repo file it comes from. **Measured** numbers come from `reports/`. Anything else is
labelled estimate or target.

> aside positive
> In the demo: open the deployed app on the first page and say the one-line purpose under the Eligo name.
> Point at the line "Synthetic patients only, not for clinical use".

## The problem and the user
Duration: 0:03

**The user.** A clinical research coordinator finds patients for clinical trials. Each trial's sponsor writes the
eligibility criteria as free text: ages, diagnoses, lab limits, recent treatments, and sections that apply only to
caregivers, donors or one study arm. The coordinator reads that text by hand for every patient and every trial.
Most possible matches are never checked, and the reason behind a decision is rarely written down.

**Why it is hard**
- The rules live in unstructured text, written in many styles: "Non-inclusion criteria" means exclusion;
  "No exclusion criteria" is a statement, not a heading; 18,622 trials with criteria have no inclusion or
  exclusion heading at all (measured, `reports/metrics.json`).
- Some criteria are about other people or one cohort: 247,111 criteria lines sit under a heading qualifier
  (measured, `reports/cleaning_log.csv`). Matching them against every patient would be wrong.
- Some criteria are judgement calls ("adequate organ function") that no system should decide alone.
- The registry is large and changes daily: 64,893 trials were recruiting in our snapshot (measured,
  `reports/metrics.json`).

**What Eligo gives the coordinator**
- Each trial's criteria become typed rules once, and every rule is checked before it is used.
- Screening a patient takes seconds, and every result shows the rule, the reason and the quoted criterion.
- Unknowns are never guessed: they become a list of what to find out next, such as a recent HbA1c.
- A review queue records every decision, with who made it and why.

## Architecture and services
Duration: 0:05

![Eligo system architecture](diagrams/architecture.png)

![Eligo data flow](diagrams/data_flow_diagram.png)

*The figures were drawn for the 4 December proposal; the dashed band 5 (API, agent, MCP server, deployment) is now
built and deployed, as the table below says.*

| Layer | Services | Status |
|---|---|---|
| Sources | ClinicalTrials.gov API v2; Synthea synthetic patients; MeSH, SNOMED CT and UMLS (local, licensed) | Built |
| Data engineering | acquire, reconcile, flatten, audit, cleaning log, metrics as DVC stages; Parquet + DuckDB | Built |
| Orchestration | DVC pipeline (`dvc.yaml`); Airflow DAG `eligo_daily`, one task per DVC stage | Built, Airflow deployed |
| Warehouse | Snowflake: one-time load of the five tables with a reconciliation report | Built (not used by the deployed system) |
| Intelligence | Claude Haiku 5.5 behind a Pydantic contract and a replay cache; deterministic matching; ontology with Chroma candidates | Built |
| Agentic | MCP server (read-only tools); LangGraph agent that explains results and never decides | Built |
| Serving | FastAPI (`src/eligo/api.py`); Streamlit app (`app/`) | Built, deployed |
| AWS | S3 (DVC remote); ECR; ECS Fargate (`deploy/ecs-taskdef.json`, `deploy/ecs-taskdef-airflow.json`); CloudFront; Secrets Manager | Built |
| CI/CD | GitHub Actions: tests on every pull request (`.github/workflows/ci.yml`), deploy (`.github/workflows/deploy.yml`) | Built |

**Design principles**
- The LLM only turns one criteria line into typed rules. It never decides eligibility.
- Matching is plain code: pass, fail or unknown per rule, always with a reason.
- People approve uncertain rules, every condition mapping and every patient-trial decision.
- Every hand-off reconciles or explains its gap. Honest coverage beats forced coverage.

> aside positive
> In the demo: show this architecture figure for 20 seconds while saying the four parts: data pipeline, rule
> extraction and matching, agent, deployed app.

## Ingest and reconcile
Duration: 0:03

`src/eligo/acquire.py` pages through the ClinicalTrials.gov API, retries timeouts, 429 and 5xx with backoff, saves
every response as raw bytes, can resume a stopped run, and writes a manifest with the SHA-256 of every file. The
stats endpoint is captured in the same run, so the download is checked against two independent counts.

| Check | Result (measured) |
|---|---|
| Studies downloaded vs API total vs stats endpoint | 613,955 each (`reports/manifest.json`) |
| Raw size | 10,640,562,479 bytes (`reports/manifest.json`) |
| Reconcile checks, including a re-hash of every file | 7 of 7 pass (`reports/reconcile.json`) |

The acquire stage is frozen in `dvc.yaml`, so `dvc repro` never downloads the registry again by accident.

## Transform, audit and cleaning
Duration: 0:04

`src/eligo/flatten.py` writes five Parquet tables one page at a time and never reads people's contact details.

| Table | Rows (measured, `reports/metrics.json`) |
|---|---|
| trials | 613,955 |
| conditions | 1,107,012 |
| mesh | 4,443,827 |
| criteria_lines | 12,088,069 |
| sites | 3,570,426 |

- **Lossless split:** 0 failures; every line joins back to the original text (`reports/metrics.json`).
- **Audit:** 25 of 25 checks pass (`reports/audit_flatten.json`).
- **Cleaning log:** 8 rules, each with a real example the script verifies (`reports/cleaning_log.csv`,
  `docs/cleaning_log.md`). Heading coverage: 0.969615 of trials with criteria (`reports/metrics.json`).

| Trial | Text | What a naive parser gets wrong |
|---|---|---|
| NCT05893030 | "Non inclusion criteria:" | Treats exclusion criteria as inclusion |
| NCT06610045 | "No exclusion criteria" | Treats a statement as a heading over missing criteria |
| NCT07060235 | A heading with the Turkish dotted capital I | Mislabels the section |
| NCT07584135 | No maximum age in the registry | Treats "no upper limit" as unknown |

**Why no Spark:** the full flatten runs on one laptop in about two minutes with DuckDB
(`reports/flatten_stats.json`), so a cluster would add cost without need.

## Rule extraction with guardrails
Duration: 0:05

Every criteria line ends in exactly one category, and the stage fails if lines in and lines accounted for differ.

1. **Routing in code, before any LLM call:** headings and blanks, "No exclusion criteria" statements, lines with
   no section heading, non-patient populations, cohort-only sections and "at least one of" lists are triaged,
   never guessed.
2. **Claude Haiku 5.5** proposes rules for the remaining lines from a frozen, versioned prompt
   (`prompts/extract_v1.md`), with one forced tool call.
3. **A Pydantic contract** accepts a closed catalog of eight fields and refuses anything else with one of five
   codes; every rule must quote its source words verbatim from the line.
4. **Record once, replay forever:** every response is cached under a hash of the full request, so the pipeline
   and CI run with no API key.

**30 recruiting type 2 diabetes trials** (measured, `reports/extract_stats.json`, `reports/sample.json`): 795
lines in, 795 accounted for; 172 matchable rules in 27 of the 30 trials.

**Wide sample, 9,918 trials across 23 disease areas** (measured, `reports/extract_stats_wide.json`): 218,361
lines, balanced, 46,785 rules, recorded through the Batches API.

> aside positive
> In the demo: open "Trial criteria", pick a trial, and point at the four cards and the "What Eligo did with it"
> column: used in matching, held back for review, or left for a person, with the reason.

## Crosscheck, ontology and the patients
Duration: 0:05

**Crosscheck.** The LLM's age and sex rules are compared with the registry's structured fields, which the LLM
never saw: 32 of 36 comparable rows agree on the 30-trial sample (measured, `reports/agreement.md`); 8,275 of
10,069 = 0.822 on the wide sample (measured, `reports/agreement_wide.md`). Every disagreement is explained; for
example, NCT07083336's text says "Age between 18 and 75 years" while the registry has no upper limit.

**Ontology.** Related medical codes must match ("type 2 diabetes" in a trial and a more specific code in a record).
From UMLS (SNOMED CT "is a" links only) we built a slice of 1,670 concepts and 3,090 links (`docs/status.md`,
Part 3). Condition terms were mapped to codes with Chroma suggesting candidates and a person approving every row:
112 mapping rows, expanded to 293 patient-code rows (`mappings/conditions_v2.csv`, `docs/status.md`). The licensed
UMLS files stay local, never in Git or the DVC bucket.

**Patients.** All patients are synthetic (Synthea). The original 50 living patients covered few of the conditions
the wide sample asks about, so we added 139 condition-targeted living patients in 12 disease groups, keeping the
original 50 unchanged: 189 living patients in total (measured, `reports/patient_expansion.json`). Each batch is a
Synthea run with its own seed and a "keep" module, so the population is reproducible (`src/eligo/synthea_expand.py`,
`params.yaml patients.expansion`).

## Matching and the coordinator's app
Duration: 0:06

`src/eligo/match.py` evaluates every rule for every living patient as pass, fail or unknown, with a reason, and
rolls up each patient-trial pair: any failing rule means **Excluded**; otherwise any unknown means **Needs
information**; no checkable rules means **Review manually**, never a match.

**30-trial sample, 189 living patients, 5,670 pairs** (measured, `reports/match_summary.csv`): 2,959 excluded,
1,716 need information, 428 possible matches, 567 review manually.

**The app** (`app/streamlit_app.py`, served on AWS) talks only to the API. Six pages:

| Page | What the coordinator does |
|---|---|
| Screen a patient | Pick a synthetic patient or describe a new one; results first, then what to find out next; Excluded collapsed with the first failed criterion |
| Patients for a trial | Every patient against one trial; open one patient's full results |
| Trial criteria | Every criteria line, what Eligo did with it, and the rules it became |
| Look up any trial | Any NCT ID in the snapshot; extract a new trial's rules, held for review and never used in matching |
| Review queue | Advance a result to investigator review or pre-screen exclude it with a reason; download the pre-screening log |
| How results are checked | The checks behind the numbers, each with its file |

> aside positive
> In the demo (about 3 minutes):
> 1. Screen a patient: pick patient 08917fa9. Show the four result cards, then open Excluded: NCT07083336 shows its
>    first failed criterion, line 3.
> 2. Open a Needs information trial and its rule table; then "What to find out for this patient".
> 3. Ask why: "What should I collect next for this patient?" Show the answer and its quoted criteria.
> 4. Look up any trial: type a trial Eligo has not read, show the facts and press "Extract rules (held for review)".
> 5. Review queue: pre-screen exclude a result with a reason; show it in Recorded decisions; download the CSV.

## The agent and the MCP server
Duration: 0:04

The MCP server (`src/eligo/mcp_server.py`) is the only door from an agent to the data: a closed set of read-only
tools. The LangGraph agent (`src/eligo/agent.py`) explains screening results in plain language and lists what to
collect; it never decides eligibility. Every quote it gives is checked word for word against the criteria, and an
answer that states an eligibility decision is refused.

**Measured, prompt v4** (`reports/agent_eval.md`, `docs/status.md`): 18 questions; 15 LLM calls; 122,013 input and
7,398 output tokens; $0.0159 at the standard price. 14 passed first time, 1 dosing question was declined as out of
scope, and 3 eligibility questions were declined with no LLM call. Every citation is word for word.

Locally the agent replays recorded answers (no key); the deployed API answers live, with a dedicated API key under
a monthly spend limit.

## Airflow and Snowflake
Duration: 0:03

**Airflow.** The DAG `eligo_daily` (`dags/eligo_daily.py`) has one task per `dvc.yaml` stage, in order, read from
`dvc.yaml` so the two cannot drift. On the committed fixture, stages that run on the real snapshot only are
skipped. It is deployed as its own ECS Fargate task (`deploy/ecs-taskdef-airflow.json`). Deployed runs: a fixture
run succeeded with 11 tasks done and 4 skipped (extract_wide, extract_chia, crosscheck_wide, match_wide); a run with
`fail_at=reconcile` left every later task upstream_failed (`reports/airflow_deploy_runs.txt`).

**Snowflake.** `src/eligo/snowflake_load.py` loads the five tables into Snowflake and reconciles them against the
Parquet files: 5 of 5 tables match, including 12,088,069 criteria lines (measured, `reports/snowflake_load.json`).
It is a one-time cloud load, not a DVC stage, and the deployed system does not read Snowflake.

> aside positive
> In the demo (about 1 minute): log in to the deployed Airflow, open eligo_daily, show the grid of the fixture run
> (green and skipped tasks) and the run with fail_at=reconcile (red reconcile, orange upstream_failed).

## Evaluation and metrics
Duration: 0:05

All targets were fixed in `docs/evaluation_plan.md` before anyone labelled or judged anything. Every proportion is
given as k of n with a 95% Wilson interval.

| Benchmark | Question | Target | Result |
|---|---|---|---|
| B3 extended | Is each matching outcome right? 20 pairs per outcome, fresh md5 draw | at least 18 of 20 per outcome | Excluded 19 of 20 (0.764 to 0.991); needs information 20 of 20 (0.839 to 1.000); possible match 19 of 20 (0.764 to 0.991): met (`reports/eval_matching.md`) |
| B3 first check | 20 excluded pairs, 3 December | at least 18 of 20 | 19 of 20 (`reports/spot_check_matching.md`) |
| Crosscheck | Do age and sex rules agree with the registry? | at least 0.85 | 32 of 36 on the 30-trial sample; 0.822 on the wide sample (`reports/agreement.md`, `reports/agreement_wide.md`) |
| B1 | Recall of rules against the human golden set | at least 0.70 | 17 of 40 = 0.425: missed (`reports/eval_golden.md`; equivalence decisions in `reports/golden_equivalence.csv`) |
| B1-P | Precision of AI rules (judged sample) | at least 0.90 | 48 of 78 = 0.615: missed (`reports/eval_golden.md`) |
| B2 | Agreement between two human labellers (40 lines) | Cohen's kappa at least 0.70 | kappa 0.726: met (`reports/eval_golden.md`) |
| B4 | Are Eligo-only exclusions (beyond the registry fields) correct? | at least 18 of 20 | 20 of 20: met (`reports/eval_baseline.md`, judged sheet `reports/eval_baseline_check.md`) |
| B5 | Does screening a pair take less time with Eligo's output? | none (indicative only) | median 0.8 min from the text vs 0.47 min with Eligo (`reports/eval_timing.md`) |
| B6 and Chia | Cost and latency; agreement with an external annotated corpus | none (report only) | about $0.00006 per extracted line (batch, estimate); `/screen` 13 ms median (local, replay) (`reports/eval_cost_latency.md`). Chia: precision 0.899, recall 0.199, rule-line recall 0.800 (`reports/eval_chia.md`) |

**How the human checks stayed honest:** the golden-set labellers labelled blind to AI output; the B3 judge did not
write the matching code; a pair with several failing rules counts as correct only if every failing rule is right.

**Testing:** unit tests per cleaning rule, refusal code, route and matching outcome; an integration test runs the
whole pipeline on 7 committed real trials with no AWS and no key; the app is tested through the real API code;
CI runs every test on every pull request.

**Tokens and cost:** the 30-trial recording used 2,181,530 input and 70,811 output tokens over 542 calls
(measured, `reports/extract_stats.json`); replay runs cost nothing. Batch recording spend is logged in
`reports/batch_spend.json`.

## Challenges and how we overcame them
Duration: 0:06

| Challenge | What happened | How we solved it |
|---|---|---|
| An "or" inside one line | NCT07602036 line 3 ("type 2 diabetes or HbA1c > 6.5%") was encoded as a required diagnosis, excluding a patient who could still qualify; found by the 3 December hand check | Triage routes nested "at least one of" lists away from matching; the in-line OR is a documented limit and a prompt candidate |
| Criteria for other people | Caregiver, donor and single-arm sections would be matched against every patient | Qualifiers are stored per line and triaged before the LLM; the cleaning log states exactly what its 247,111-line count covers |
| A patient population too small | 50 living Synthea patients had none of the conditions many wide-sample trials ask about | 139 condition-targeted patients added with Synthea keep modules, the original 50 unchanged; rare cancers fell short and AML found none, reported per batch (`reports/patient_expansion.json`) |
| "Nothing counts if it only runs locally" | A local Airflow would not satisfy the course rule | Airflow packaged as its own image and deployed on ECS Fargate, with deployed runs as evidence |
| A new pipeline stage broke the DAG | `extract_chia` (`--scope chia`) ran on the fixture and failed, so later tasks were upstream_failed; found in review | The DAG now skips any `--scope` other than sample, read from `dvc.yaml`, so future stages are covered |
| Line endings and reproducibility | `cleaning_log.csv` was written with CRLF while Git stored LF, so a fresh clone's `dvc repro` would rerun the stage | The file is written with LF, like the other stage CSVs |
| Windows-only failure | `csv.field_size_limit(sys.maxsize)` overflowed on Windows, where C long is 32-bit, so tests could not import | Capped at 2**31 - 1; path checks built with `Path` |
| Merge order and recorded answers | A mapping change merged before the agent re-record turned 12 replay tests red | One re-record on top of lab matching, the mapping and the patients; merges ordered from then on |
| Unclear UI wording | Columns copied from data fields; long text cut off | Plain-language labels, one colour per result, wrapping tables, pages the app can switch |

## Reproduce it yourself
Duration: 0:03

**Exact numbers (needs the project data key from the team)**

```bash
git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
cd eligo
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
aws configure --profile eligo
dvc remote modify --local storage profile eligo
dvc pull
dvc repro          # reports that the pipeline is up to date
pytest -q
```

**No AWS at all**

```bash
pytest -q          # runs the whole pipeline on the 7 committed fixture trials
```

**Run the app locally**

```bash
uvicorn eligo.api:app --app-dir src --port 8000
ELIGO_API_URL=http://localhost:8000 streamlit run app/streamlit_app.py
```

## Limits
Duration: 0:02

- Rule extraction missed its two accuracy targets: recall 0.425 (B1, target 0.70) and precision 0.615 (B1-P, target 0.90) against the human golden set (`reports/eval_golden.md`); README section 9.1 records the B1-P miss as a deviation. Matching on the rules it does produce met every B3 and B4 target.
- Synthetic patients only; "not in record" counts as absent because Synthea records are complete for the
  conditions it models, which would not hold for real records.
- Matching does not read lab values for a typed-in patient, medications or procedures; such rules need
  information.
- An "or" inside one criteria line can be encoded as a required condition.
- Some disease batches came up short of 12 patients, and AML produced none (`reports/patient_expansion.json`).
- Snowflake is a one-time load, not a DVC stage.
- The deployed Airflow runs the committed fixture, not the full snapshot.

## Team, attestation and AI use
Duration: 0:02

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE
STUDENT HANDBOOK

- Preksha: 33.3%
- Pradyumna: 33.3%
- Pranav: 33.3%

**AI usage disclosure.** Claude (Anthropic) was used to draft code, tests, mapping suggestions, documentation
and this Codelab, and to review designs; the team reviewed, ran and verified everything submitted. Every
condition mapping row was suggested by Claude and approved by a person. The golden-set labels and the B3 hand
check were done by people, blind to AI output where the plan requires it. Claude Haiku 5.5 is also a component of
the system: it proposes rules from criteria text behind a validation contract, and never decides eligibility.

**References:** ClinicalTrials.gov API v2; Synthea; Anthropic Claude documentation; DVC; DuckDB; Apache Airflow;
Snowflake; FastAPI; Streamlit; LangGraph; Model Context Protocol; MeSH; SNOMED CT; UMLS; Amazon Web Services
documentation (S3, ECR, ECS Fargate, CloudFront, Secrets Manager).
