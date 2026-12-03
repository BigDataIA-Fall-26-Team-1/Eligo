summary: Eligo proposal and architecture walkthrough: clinical trial pre-screening from free-text eligibility criteria
id: eligo-proposal
categories: Data Engineering, Big Data, LLM
tags: dvc, duckdb, pydantic, claude, mcp, langgraph, aws, streamlit
status: Draft
authors: Preksha, Pradyumna, Pranav
feedback link: https://github.com/BigDataIA-Fall-26-Team-1/eligo/issues

# Eligo: Clinical Trial Pre-Screening from Free-Text Eligibility Criteria

## Overview
Duration: 0:03

Eligo turns the free-text eligibility criteria of clinical trials into validated, machine-checkable rules, and
screens patients against them with a reason and a quoted criterion behind every answer. A clinical research
coordinator reviews every result; Eligo never decides eligibility.

This Codelab walks through the proposal and the architecture: what runs today, what is planned for 18 December,
and how to reproduce every number.

### What you will see
- The problem, the user and the scope
- The data: the full ClinicalTrials.gov registry, downloaded and reconciled
- The final architecture, with built and planned components marked
- Each built stage: ingest, transform, rule extraction, crosscheck, matching, demo
- How validation and reconciliation work at every hand-off
- How to reproduce everything with one command, or with no AWS at all
- The plan, risks, and token and cost report

### How numbers are labelled
Every number names the repo file it comes from. **Measured** numbers come from `reports/`. Anything else is
labelled publisher-reported, estimate or target.

> aside positive
> Status on 4 December: the data pipeline, rule extraction, crosscheck, matching and a live screening demo run
> today on real data. The MCP server, agent, API, ontology and AWS deployment are planned for 18 December.

## The problem and the user
Duration: 0:04

**Who has the problem.** A clinical research coordinator at a hospital finds patients for clinical trials. For
each trial, the sponsor writes the eligibility criteria as free text: age ranges, diagnoses, lab values, recent
treatments, and sections that apply only to caregivers, donors or one cohort of the study. The coordinator reads
that text by hand and compares it with each patient's record. With many open trials and many patients, most
possible matches are never checked, and the reasoning behind a decision is rarely written down.

**Why the current approach falls short**
- The criteria are unstructured, so nothing can check them automatically.
- The same idea is written many ways: "Non-inclusion criteria" means exclusion; "No exclusion criteria" is a
  statement, not a heading; some trials have no inclusion or exclusion headings at all.
- Some criteria are judgement calls ("adequate organ function") that no system should decide alone.
- The registry is large and changes daily: 64,893 trials were recruiting in our snapshot
  (measured, `reports/audit_flatten.json`).

**What Eligo changes for the coordinator**
- The criteria of each trial are turned into typed rules once, and every rule is checked before it is used.
- Screening a patient takes seconds, and every answer shows the rule, the reason and the exact words of the
  criterion it came from.
- Unknowns are not guessed. They become a list of what to collect next, such as a recent HbA1c result.
- The coordinator still makes every decision. Eligo pre-screens; it does not decide eligibility.

**Stakeholders:** clinical research coordinators (primary users); patients, who get considered for more trials;
trial sponsors, whose recruitment depends on finding eligible patients.

## Objectives and scope
Duration: 0:04

**Objective.** Build a reproducible pipeline that ingests the full ClinicalTrials.gov registry, turns
free-text eligibility criteria into validated rules, and lets a coordinator screen any patient against them with
a clear reason for every result. The final system adds an agent that explains results in plain language and runs
on AWS, while keeping every decision with a person.

**The four required components (Canvas 2.2):**
- Data engineering: ingest, reconcile, flatten, audit and version the full registry
- Agentic components: an MCP server and a LangGraph agent that explains results (planned)
- Cloud-native deployment: AWS (S3 today; ECS Fargate, ECR, Secrets Manager, CloudWatch planned)
- User-facing application: the screening app (Streamlit today, behind FastAPI later)

**Committed for 18 December**
- Everything that runs today (steps 5 to 10 of this Codelab)
- Ontology (MeSH, SNOMED CT, UMLS) so related codes match
- Lab, medication and pregnancy matching
- MCP server, LangGraph agent, FastAPI, AWS deployment
- Any new trial by NCT ID through the app, with human review of the new rules
- Golden-set evaluation of rule extraction; token and cost report

**Stretch**
- More disease areas; change tracking across trial versions; Claude Desktop through the MCP server

**Out of scope**
- Real patient data (synthetic Synthea patients only); automatic eligibility decisions; clinical use

## Data sources and volume
Duration: 0:04

| Source | What it gives | Volume |
|---|---|---|
| ClinicalTrials.gov API v2 | Every registered study: structured fields and free-text criteria | 613,955 studies, 10,640,562,479 bytes (measured, `reports/manifest.json`) |
| Synthea | Synthetic patients with coded conditions | 64 records, 50 living (measured, Parts 4-5 report from `src/eligo/match.py`) |
| MeSH, SNOMED CT, UMLS | Medical vocabularies and their hierarchy | Planned; UMLS licence requested 1 December 2026 |

**Why this is big data:** hundreds of thousands of deeply nested records, a long tail of very large records,
daily change in the registry, and 12,088,069 free-text criteria lines (measured, `reports/flatten_stats.json`)
that must be turned into structured rules.

**Structured and unstructured, and why both:** the rules live only in the free text, so the text must be read.
The registry's structured fields (age limits, sex, MeSH tags) are the independent truth that checks what the LLM
extracts.

## Final architecture
Duration: 0:05

![Eligo final architecture](diagrams/architecture.png)

Solid arrows and "(built)" components run today; dashed arrows and "(planned)" components are committed for
18 December.

| Layer | Components | Status |
|---|---|---|
| Sources | ClinicalTrials.gov API v2, Synthea | built |
| | MeSH, SNOMED CT, UMLS | planned |
| Data engineering | acquire + reconcile, flatten + audit, Parquet + DuckDB, DVC pipeline | built |
| | Airflow daily refresh; Snowflake (if access is confirmed) | planned |
| Intelligence | Claude Haiku 5.5 behind a Pydantic contract and replay cache; extract + crosscheck; match | built |
| | Chroma candidate codes for the ontology | planned |
| Serving | Streamlit app with live screening (local) | built |
| | MCP server, LangGraph agent, FastAPI | planned |
| AWS | S3 as the DVC remote | built |
| | ECS Fargate, ECR, Secrets Manager, CloudWatch | planned |
| Operations | GitHub Actions CI on every pull request | built |

**Design principles**
- The LLM only turns criteria text into typed rules. It never decides eligibility.
- Matching is deterministic code: pass, fail or unknown per rule, always with a reason.
- Humans approve uncertain rules, crosscheck conflicts, every condition mapping and every patient-trial decision.
- Every hand-off reconciles or explains its gap. Honest coverage beats forced coverage.

## Ingest and reconcile
Duration: 0:04

`src/eligo/acquire.py` pages through the API, retries timeouts, 429 and 5xx with growing waits, saves every
response as raw bytes, can resume a stopped run, and writes a manifest with the SHA-256 of every file. The stats
endpoint is captured in the same run, so the download is checked against two independent counts.

`src/eligo/reconcile.py` runs seven checks and re-hashes every file on disk.

| Check | Result (measured) |
|---|---|
| Studies downloaded vs API `totalCount` vs stats endpoint | 613,955 = 613,955 = 613,955 (`reports/manifest.json`) |
| Duplicate and missing NCT IDs | 0 and 0 (`reports/manifest.json`) |
| All reconcile checks | 7 of 7 pass (`reports/reconcile.json`) |

> aside positive
> The API silently caps page size at 1,000: a request for 1,001 returned 1,000, byte-identical
> (`data/sample/ctgov_pagesize_*`). The script never assumes how many studies a page holds.

## Transform, audit and cleaning
Duration: 0:05

`src/eligo/flatten.py` writes five Parquet tables, one page at a time, and never reads people's contact details.

| Table | Rows (measured, `reports/flatten_stats.json`) |
|---|---|
| trials | 613,955 |
| conditions | 1,107,012 |
| mesh | 4,443,827 |
| criteria_lines | 12,088,069 |
| sites | 3,570,426 |

- **Lossless split:** every criteria line is kept, so the lines join back to the exact original text:
  0 failures (`reports/flatten_stats.json`).
- **Audit:** 25 of 25 checks pass: schema, row counts, nulls, duplicates, orphans, section labels
  (`reports/audit_flatten.json`).
- **Cleaning log:** 8 rules, each with a real example that the script verifies actually shows the artifact
  (`reports/cleaning_log.csv`, `docs/cleaning_log.md`).

**Hard cases the rules handle**

| Trial | Text | What a naive parser gets wrong |
|---|---|---|
| NCT05893030 | "Non inclusion criteria:" | Treats exclusion criteria as inclusion |
| NCT06610045 | "No exclusion criteria" | Treats a statement as a heading over missing criteria |
| NCT07060235 | A heading written with the Turkish dotted capital I | Mislabels the section |
| NCT03183115 | "Life expectancy \<2 yr." | Reads the escape as text, so the bound never parses |
| NCT07584135 | No maximum age in the registry | Treats "no upper limit" as unknown |

## Rule extraction with guardrails
Duration: 0:06

Every criteria line ends in exactly one category, and the stage fails if lines in and lines accounted for differ.

1. **Routing in code, before any LLM call:** blank lines and headings, "No exclusion criteria" statements,
   trials with no section heading, non-patient populations, cohort-specific sections and "at least one of" lists
   are triaged, never guessed.
2. **Claude Haiku 5.5** proposes rules for the remaining lines, from a frozen, versioned prompt.
3. **A Pydantic contract** accepts a closed catalog of eight fields and refuses anything else with one of five
   codes. Every rule must quote its source words verbatim from the line.
4. **Record once, replay forever:** each response is cached under a hash of the full request, so the pipeline and
   CI run with no API key.

**Results on 30 recruiting Type 2 diabetes trials** (measured, `reports/extract_stats.json`,
`reports/sample.json`)
- 720 recruiting trials carry the MeSH term "Diabetes Mellitus, Type 2"; 30 were selected by `md5(nct_id)`
- 795 lines in, 795 accounted for
- 172 matchable rules in 27 of the 30 trials; low-confidence rules are kept for review, never matched

> aside negative
> Known limit: a schema-valid rule can still be wrong. NCT07911007 line 5 ("age at diabetes diagnosis
> \>30 years") passed the contract as patient age; its low-confidence flag kept it out of matching.

## Crosscheck and validation
Duration: 0:04

The crosscheck compares the LLM's age and sex rules with the registry's own structured fields, which the LLM
never saw.

- Agreement: 32 of 36 comparable rows (measured, `reports/agreement.md`), on a 30-trial sample
- Every disagreement has a real cause, for example NCT07083336, whose text says "Age between 18 and 75 years"
  while the registry has no upper limit

**Hand spot-check of matching**
- 20 excluded patient-trial pairs are being checked by hand against the original criteria text, by a reviewer
  who did not build the matching. The result will be recorded in `reports/spot_check_matching.md`.

**Validation at every hand-off**

| Hand-off | Check |
|---|---|
| Source to raw | Download count vs two source counts, captured together |
| Raw to tables | Every trial exactly once; lossless split |
| Lines to rules | Every line in exactly one category |
| Rules to registry | Crosscheck against structured fields |
| Matches to truth | Hand spot-check; golden set planned |

## Matching and the live demo
Duration: 0:05

`src/eligo/match.py` evaluates every rule for every living patient as pass, fail or unknown, with a reason. A trial
with any failing rule is excluded; any unknown makes it "possible, needs information"; no matchable rules means
"review manually", never a match.

Measured on 50 living patients x 30 trials (`reports/match_summary.csv`): 677 excluded, 592 possible but needing
information, 150 with no matchable rules, 81 possible matches.

**Run the demo**

```bash
dvc pull data/flat data/rules data/patients
streamlit run app/streamlit_app.py
```

1. **Screen a patient:** describe a new patient (age, sex, conditions) or pick a synthetic one. Matching runs
   live with the same code that writes `reports/match_results.csv`.
2. **Inside a trial:** every criteria line, what happened to it, and the rules it became.
3. **How we know it is right:** the reconciliation, audit, crosscheck and spot-check results.

> aside positive
> Try it: a 60-year-old woman with type 2 diabetes is "possible, needs information" for NCT07083336.
> Change her age to 80 and the trial moves to "excluded" on line 4, "Age between 18 and 75 years".

## Reproduce it yourself
Duration: 0:04

**Exact numbers (needs the project data key from the team)**

```bash
git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
cd eligo
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
aws configure --profile eligo
dvc remote modify --local storage profile eligo
dvc pull
dvc repro
dvc metrics show
```

A second `dvc repro` reports "Data and pipelines are up to date." The acquire stage is frozen, so nothing
re-downloads by accident.

**No AWS at all**

```bash
pytest -q
```

The tests run the whole pipeline on 7 committed real trials, one for each cleaning-log example. GitHub Actions
runs the same tests on every pull request.

## Evaluation, tokens and cost
Duration: 0:04

**Testing:** unit tests per cleaning rule and refusal code, a fixture test of the whole pipeline, a check that
live screening reproduces the committed reports, and CI on every pull request.

**Planned evaluation:** a golden set of hand-labelled rules for the sample, to measure extraction accuracy.
Public answer keys to check: the Chia corpus and the TREC Clinical Trials track (unconfirmed, not yet checked).

**Tokens and cost (Canvas 10)**
- Recording: 2,181,530 input and 70,811 output tokens over 542 calls (measured, `reports/extract_stats.json`)
- Cost: about $0.25 at the published Haiku 5.5 price (estimate, from a publisher-reported price)
- Replay runs cost nothing: no API calls
- Planned savings: prompt caching for the repeated system prompt; extract once per criteria version

## Plan, roles and risks
Duration: 0:04

| Milestone | Dates | Done when |
|---|---|---|
| Proposal and prototype | to 4 December | This Codelab, README, video, live demo |
| Ontology and matching depth | 5 to 10 December | Hierarchy matching; labs from Synthea observations |
| Agent and serving | 8 to 13 December | MCP server, LangGraph agent, FastAPI |
| Cloud and evaluation | 10 to 14 December | AWS deployment, golden set, token report |
| Code freeze | 15 December | Only fixes, docs and a rehearsed deployment |
| Final submission | 18 December | Final demo |

We plan for final delivery on 18 December, as the Canvas header states (section 6.2 mentions 19 December; we
are confirming with the TA).

| Member | Role | Owns |
|---|---|---|
| Preksha | Data engineering lead | Parts 0 to 2: setup, acquisition and reconciliation, transformation and audit; reproducible pipeline, fixture, CI, metrics; demo app; architecture diagram |
| Pradyumna | LLM and matching lead | Parts 4 and 5: rule extraction and validation, crosscheck, synthetic patients and matching |
| Pranav | Proposal and evaluation lead | Part 11: README proposal, Codelab, video; evaluation and documentation |

Work runs in parallel by Part: every Part has its own branch and pull request, CI must pass before merging, and a
teammate who did not write the code reviews it.

| Risk | Mitigation |
|---|---|
| Rule extraction errors | Contract, quote check, crosscheck, review queue, golden set |
| Criteria for non-patients or one cohort matched against everyone | Triage before the LLM; known limit documented |
| UMLS licence delayed | MeSH-only hierarchy and a hand-checked mapping |
| LLM cost | Record once, replay; prompt caching |
| Licensed vocabulary files leaking | Never in Git or the shared DVC bucket |

## Conclusion
Duration: 0:02

Trial recruitment depends on matching patients to criteria that are written for people, not machines. Eligo
makes that step checkable: the whole registry is ingested and reconciled, criteria become validated rules, and a
coordinator can screen any patient in seconds and see exactly why each trial is a match, an exclusion or a
question. The prototype already runs end to end on real trial data and synthetic patients. By 18 December it will
match related medical codes, explain results through an agent, and run on AWS, with a person still making every
decision.

## Team, attestation and AI use
Duration: 0:01

| Member | Contribution |
|---|---|
| Preksha | 33% |
| Pradyumna | 33% |
| Pranav | 33% |

Contributions total 100%.

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE STUDENT HANDBOOK.

**Use of generative AI.** Claude (Anthropic) was used to help write and test code, draft documentation and
this Codelab, and review designs. The team reviewed, ran and verified everything submitted, and can explain every
file. Claude Haiku 5.5 is also a component of the system itself: it proposes rules from criteria text, behind a
validation contract, and never decides eligibility.

**References:** ClinicalTrials.gov API v2; Synthea; Anthropic Claude documentation and pricing page; DVC;
DuckDB; Streamlit; MeSH; SNOMED CT; UMLS. Add every link the README cites (Canvas 12).
