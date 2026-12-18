# Eligo: Clinical Trial Pre-Screening from Free-Text Eligibility Criteria

DAMG 7245 Big Data and Intelligent Analytics, Fall 2026. Final project, 18 December 2026 (proposal: 4 December 2026).

| | |
|---|---|
| **Deployed app** | https://d120v1g3ieyprh.cloudfront.net (no login; synthetic patients only) |
| **Deployed Airflow** | https://d322e0pu7zufwh.cloudfront.net/ (user `admin`; password in the Canvas submission, not in the repo) |
| **Codelab** | [https://bigdataia-fall-26-team-1.github.io/Eligo/](https://bigdataia-fall-26-team-1.github.io/Eligo/)|
| **Repository** | https://github.com/BigDataIA-Fall-26-Team-1/eligo |
| **Kanban board** | [https://github.com/orgs/BigDataIA-Fall-26-Team-1/projects/2](https://github.com/orgs/BigDataIA-Fall-26-Team-1/projects/2) |
| **Demo Video** | [https://drive.google.com/file/d/1mKx4aqqSJBBADsfEPjOY71B4P7swk4u8/view](https://drive.google.com/file/d/1yzRPMbjVlIEse4QpGjy7mW3_HNMAgkvy/view) |
| **Proposal (PDF)** | [docs/Eligo_Proposal.pdf](docs/Eligo_Proposal.pdf) |

Every number in this README is **measured** and names the repository file it comes from, unless it is labelled
publisher-reported, estimate or target.

## Team and attestation

| Member | Contribution |
|---|---|
| Preksha | 33.3% |
| Pradyumna | 33.3% |
| Pranav | 33.3% |
| **Total** | **100%** |

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE STUDENT HANDBOOK

- Preksha: 33.3%
- Pradyumna: 33.3%
- Pranav: 33.3%

**AI usage disclosure.** Claude (Anthropic), through claude.ai, was used to help write and test code,
draft documentation, the proposal, the report and the Codelab, suggest condition mapping rows, and review designs. The
team reviewed, ran and verified everything submitted. Every mapping row was approved by a person. The golden-set
labels (B1, B2) and the hand checks (B3, B4, B1-P) were done by people, blind to AI output where
`docs/evaluation_plan.md` requires it. Claude Haiku 5.5 is also a component of the system: it proposes rules from
criteria text behind a validation contract, and the deployed agent explains results; neither decides eligibility.

---

## 1. Title

Eligo: Clinical Trial Pre-Screening from Free-Text Eligibility Criteria.

## 2. Introduction

### 2.1 Background

A clinical research coordinator at a hospital finds patients for clinical trials. Each trial's sponsor writes its
eligibility criteria as free text: age ranges, diagnoses, lab values, recent treatments, and sections that apply only
to caregivers, donors or one cohort of the study. The coordinator reads that text by hand and compares it with each
patient's record. With many open trials and many patients, most possible matches are never checked, and the reasoning
behind a decision is rarely written down.

The data challenge is real: the full ClinicalTrials.gov registry holds 613,955 studies, 10,640,562,479 bytes of nested
JSON (`reports/manifest.json`), with 12,088,069 lines of criteria text (`reports/flatten_stats.json`) written in many
inconsistent styles.

### 2.2 Objective

Build a reproducible system that ingests the full registry, turns free-text eligibility criteria into validated rules,
and lets a coordinator screen any patient against them with a clear reason for every result. A person makes every
decision; the system pre-screens.

- **Data engineering component:** ingest, reconcile, flatten, audit and version the full registry (built).
- **Agentic components:** an MCP server with six read-only tools and a LangGraph agent that explains results and asks for missing information (built; `src/eligo/mcp_server.py`, `src/eligo/agent.py`, `reports/agent_eval.md`).
- **Deployed cloud-native architecture:** AWS: S3, ECS Fargate (app, API and MCP server in one task; Airflow in its own), ECR, Secrets Manager, CloudWatch, a load balancer and CloudFront (built; see `docs/deployment.md`).
- **User-facing application:** a six-page Streamlit screening app behind FastAPI, served on AWS (built; `app/`, `src/eligo/api.py`).

## 3. Project overview

### 3.1 Scope

| Area | In scope | Out of scope |
|---|---|---|
| Data sources | Full ClinicalTrials.gov registry; Synthea synthetic patients; MeSH, SNOMED CT and UMLS (built, UMLS 2026AB) | Real patient data; other registries |
| ETL pipelines | acquire, reconcile, flatten, audit, cleaning log, metrics, sample, extract, crosscheck, match as DVC stages; Airflow runs them daily on AWS on the committed fixture (a refresh of the real snapshot is not built) | Streaming ingestion |
| LLM components | Rule extraction behind a contract; an agent that explains results (built) | An LLM deciding eligibility |
| Cloud infrastructure | S3 DVC remote; ECS Fargate, ECR, Secrets Manager, CloudWatch, a load balancer and CloudFront (built) | Multi-region deployment |
| Guardrails and logging | Pydantic contract, quote check, triage before the LLM, human review, recorded responses | Clinical safety certification |
| Evaluation and validation | Reconciliation, audit, crosscheck, hand checks, golden set, baseline, timing, cost and the Chia corpus (built; results in 9.1) | Clinical outcome studies |

**Stretch goals:** more disease areas; change tracking across trial versions; Claude Desktop through the MCP server.

### 3.2 Stakeholders and end users

- **Clinical research coordinators (primary users):** screen a patient in seconds, see why each trial is a match, an exclusion or a question, and get a list of what to collect next.
- **Patients:** considered for more trials than manual screening reaches.
- **Trial sponsors:** recruitment depends on finding eligible patients.

## 4. Problem statement

### 4.1 Current challenges

- **Manual workflows:** criteria are read by hand, for every patient and every trial.
- **Unstructured, inconsistent text:** "Non-inclusion criteria" means exclusion; "No exclusion criteria" is a statement, not a heading; 18,622 trials with criteria have no inclusion or exclusion heading at all (`reports/audit_flatten.json`).
- **Criteria for other people:** 247,111 lines sit under a heading with a qualifier, such as "key", "main", "patient" or "donor" (`reports/cleaning_log.csv`). The qualifier is kept on every line, so lines written for donors, caregivers or other non-patient groups can be kept out of patient matching.
- **Judgement calls:** some criteria ("adequate organ function") should not be decided by any system alone.
- **Big-data and LLM bottlenecks:** sending every line of every trial to an LLM is slow, costly and unverifiable.

### 4.2 Opportunities

- **Scalable pipeline:** the whole registry is ingested, reconciled and flattened reproducibly with one command.
- **LLM-assisted analysis with guardrails:** the LLM only proposes rules; code routes lines first and a contract checks every output.
- **Automated, explainable screening:** deterministic matching gives pass, fail or unknown per rule, always with a reason.
- **Near-real-time insight:** screening runs live in the app; Airflow runs the pipeline daily on AWS on the committed fixture, but a refresh that keeps the app's trials current is not built.

## 5. Methodology

### 5.1 Data sources

| Source | Access | Volume | Role |
|---|---|---|---|
| ClinicalTrials.gov API v2 | Public REST API, paged JSON | 613,955 studies; 10,640,562,479 bytes (`reports/manifest.json`) | Structured fields and free-text criteria |
| Synthea | Open-source generator, fixed seed | 203 records, 189 living: the 50 original plus 139 condition-targeted (`data/patients`, `reports/patient_expansion.json`, `src/eligo/match.py`) | Synthetic patients with SNOMED-coded conditions |
| MeSH, SNOMED CT, UMLS | NLM; UMLS licence requested 1 December 2026 | Slice of 1,670 concepts and 3,090 "is a" links (`reports/ontology_audit.md`) | Hierarchy so related codes match |

**Why this is big data:** 10.6 GB of deeply nested JSON across 613,955 records, a long tail of very large records,
daily change in the registry, and 12,088,069 criteria lines that must be transformed into structured rules. The data is
both structured (age limits, sex, MeSH tags, sites) and unstructured (criteria text); the structured fields act as an
independent check on what is extracted from the text.

### 5.2 Technology stack

| Layer | Choice | Why this one | Status |
|---|---|---|---|
| Cloud | AWS (us-east-2); Snowflake | One cloud for storage and serving; Snowflake only if account access and record-size limits are confirmed | AWS built: S3 (DVC remote), and the app, API and Airflow served on AWS (`deploy/`); Snowflake: one-time load built, 5 of 5 tables reconcile (`reports/snowflake_load.json`), not used by the deployed system |
| Storage | S3 as the DVC remote; Parquet files | Raw data never in Git; graders restore it with `dvc pull`; Parquet is columnar and typed | Built |
| Compute | Python + DuckDB on one machine; ECS Fargate for serving | Flatten of the full snapshot runs on one laptop in about two minutes (`reports/flatten_stats.json`), so Spark is not justified; Fargate runs containers without managing servers | DuckDB built; serving containers on ECS Fargate built (`deploy/ecs-taskdef.json`) |
| Data orchestration | DVC pipeline (`dvc.yaml`); Airflow | DVC gives a one-command, hash-checked rebuild; Airflow adds the scheduled daily refresh using the same stage scripts | DVC built; Airflow built and deployed as its own ECS task, running the DAG on the committed fixture (`dags/eligo_daily.py`, `reports/airflow_deploy_runs.txt`) |
| LLM provider | Claude Haiku 5.5 | The task is narrow (criteria line to typed rules); a small model behind a strict contract is enough and cheap | Built |
| Agent orchestration | LangGraph | Explicit states and stopping rules: the agent explains and asks, never decides | Built (`src/eligo/agent.py`; `reports/agent_eval.md`) |
| Tool access | MCP server | One read-only gate between any agent and the data, with a closed tool catalog | Built |
| Vector store | Chroma | Retrieves candidate ontology codes for condition terms, so the LLM picks from a closed list | Built, local (`src/eligo/candidates.py`; a person approves every mapping row) |
| API | FastAPI | Typed endpoints, input validation with Pydantic, the single audited write path | Built (`src/eligo/api.py`), served on AWS |
| CI/CD | GitHub Actions | Tests on every pull request with no AWS or keys; deploy to ECR and ECS on every merge that changes the images (OIDC, no stored AWS keys) | CI built; deploy on merge built (`.github/workflows/deploy.yml`) |
| Front end | Streamlit | Fast to build; runs live screening | Built, served on AWS |

### 5.3 Architecture

**System architecture**, as delivered (generated from [`docs/diagrams/architecture.py`](docs/diagrams/architecture.py)):

![Eligo system architecture](docs/diagrams/architecture.png)

**Data flow diagram:**

![Eligo data flow diagram](docs/diagrams/data_flow_diagram.png)

*The two figures show the plan of 4 December: band 5 (dashed) is now built and deployed, as the tables in 5.2 and 5.3 say. Every pipeline stage writes a data store that a check or a person can open; the screening app recomputes matches live with the same match code. Generated by `docs/diagrams/data_flow_diagram.py`.*

| Architecture element | How Eligo does it | Status |
|---|---|---|
| Data ingestion | `acquire.py`: pages the API, retries 429 and 5xx, saves raw bytes, resumes, writes a SHA-256 manifest; stats endpoint captured in the same run | Built |
| Cleaning and preprocessing | `flatten.py`: lossless split into lines; escapes and bullet markers removed in `clean_text`; heading variants, non-inclusion and none-declared statements handled; 8 verified cleaning rules | Built |
| Parallel big-data transformation | One page at a time into Parquet; DuckDB's multi-threaded engine for audits; Spark measured as unnecessary | Built |
| Embedding and vector pipelines | Ontology concept names embedded into Chroma; candidate codes retrieved for each condition term | Built, local (`src/eligo/candidates.py`); a person approves every mapping row |
| LLM workflows | Extraction: routing in code, Claude Haiku 5.5 proposes rules, contract validates; crosscheck against registry fields; agent explains results through MCP tools | Built: extraction, crosscheck and the agent (`src/eligo/agent.py`) |
| Guardrail and moderation layers | Pydantic contract with five refusal codes; verbatim quote check; triage before the LLM; app inputs validated | Built |
| HITL decision points | Low-confidence rules, crosscheck disagreements, every condition mapping (`checked_by`), every patient-trial decision | Built, including the app's review queue (advance to investigator review or pre-screen exclude, with a reason) |
| REST API endpoints | `GET /trials/{nct_id}`, `POST /screen` (patient in, results out), `GET /screen/{id}/why`, `POST /trials/{nct_id}/extract` (new trial, held for review), `GET /evidence` | Built (`src/eligo/api.py`), served on AWS |
| Front-end application | Six pages: screen a patient (typed in or synthetic), patients for a trial, trial criteria, look up any trial, review queue, how results are checked | Built (Streamlit), served on AWS |

### 5.4 Data processing and transformation

- **Batch or stream:** batch. One reconciled snapshot (`20261201T0531Z`) feeds every stage; Airflow runs the stages daily on the committed fixture, and a refresh of the real snapshot is not built. Streaming adds no value for trials that change daily at most.
- **Formats and storage schemas:** raw API pages as JSON (exact bytes, hashed); five Parquet tables: `trials`, `conditions`, `mesh`, `criteria_lines`, `sites`; rules as `rules.parquet` (19 typed columns, including field, operator, value, unit, source span, confidence); reports as JSON, CSV and Markdown in Git.
- **Processing strategy:** every hand-off reconciles or explains its gap: download counts against two source counts, every trial exactly once, lines that join back to the original text, every criteria line in exactly one category.
- **Feature engineering:** ages normalised to years with an explicit `max_age_unbounded` flag; section labels and population qualifiers on every line; MeSH condition and ancestor terms kept for hierarchy.
- **Embedding generation:** built for ontology concept names (Chroma, `all-MiniLM-L6-v2`, local index, `src/eligo/candidates.py`); criteria lines are not embedded, because citations use exact line lookups.

### 5.5 LLM integration strategy

- **Prompt design:** a frozen, versioned prompt (`prompts/extract_v1.md`) with a closed catalog of eight fields, literal polarity (the code, not the model, applies inclusion or exclusion), decline reasons and invented examples. The model gets only one line's clean text and its parent line, and must answer with one forced tool call.
- **Retrieval-augmented generation:** not used for extraction. Built for the condition mapping: retrieve up to 10 candidate ontology codes so a person picks a code from a closed list (`src/eligo/candidates.py`, `mappings/conditions_v2.csv`).
- **Agentic workflows (built):** a LangGraph agent calls read-only MCP tools (get trial, get rules, match patient), explains results in plain language and asks for missing information. It never decides eligibility (`src/eligo/agent.py`; measured in `reports/agent_eval.md`).
- **API usage pattern:** record once, replay forever. Each response is cached under a hash of prompt version, model, effort and text; replay needs no key. Only lines that survive routing are sent: 572 of 795 lines in the sample (`reports/extract_stats.json`).

### 5.6 Guardrails and fallbacks

- **Input moderation:** app inputs are validated (age range, sex, conditions from a closed list); criteria text is passed to the model as data, so instructions inside it cannot trigger actions.
- **Output validation and schema enforcement:** a Pydantic contract refuses malformed output with one of five codes (`both_rule_and_decline`, `unknown_field`, `bad_unit`, `malformed`, `span_not_found`); every rule's source span must appear verbatim in the line.
- **Safety layers (hallucination detection):** the quote check; the crosscheck against registry fields the model never saw; low-confidence rules kept out of matching.
- **Human approval required for:** low-confidence rules, crosscheck disagreements, every condition mapping, and every patient-trial decision. The app never says "eligible".
- **Fallbacks:** a replay cache miss marks the line `not_recorded` instead of guessing; a model or tool failure leaves the line triaged; missing patient data gives `unknown`, never a pass; a trial with no matchable rules is "review manually", never a match.

### 5.7 Evaluation and testing

- **LLM evaluation framework:** fixed in `docs/evaluation_plan.md` before any labelling: crosscheck agreement with registry fields (`reports/agreement.md`, `reports/agreement_wide.md`); a golden set of hand-labelled rules for recall and precision (B1, B1-P) and agreement between two labellers (B2) (`reports/eval_golden.md`); hand checks of matching outcomes (B3, `reports/spot_check_matching.md`, `reports/eval_matching.md`); a registry-only baseline (B4, `reports/eval_baseline.md`); screening time (B5, `reports/eval_timing.md`); cost and latency (B6, `reports/eval_cost_latency.md`); and the public Chia corpus (`reports/eval_chia.md`). Results are in 9.1. The TREC Clinical Trials track was not run.
- **Unit tests:** one per cleaning rule and per refusal code; age, sex and condition matching; demo data functions.
- **Integration tests:** the whole pipeline runs on 7 committed real trials with no AWS; live screening must reproduce `reports/match_summary.csv` for real patients.
- **CI pipeline:** GitHub Actions runs `pytest -q` on every pull request and push to main (`.github/workflows/ci.yml`).
- **Metrics:** accuracy (agreement, hand checks, golden set, baseline), latency (flatten run time in `reports/flatten_stats.json`; `/screen` latency in `reports/eval_cost_latency.md`), screening time (`reports/eval_timing.md`), cost (tokens per call from the replay cache, `reports/eval_cost_latency.md`), throughput (trials and lines per run).

### 5.8 Proof of concept (data prototyping)

| What was done | Audit or result | Source |
|---|---|---|
| Downloaded the full registry | 613,955 studies = API totalCount = stats endpoint; 0 duplicates, 0 missing IDs | `reports/manifest.json` |
| Reconciled the download | 7 of 7 checks pass, including a re-hash of every file | `reports/reconcile.json` |
| Flattened into five tables | 12,088,069 criteria lines; 0 lossless-split failures | `reports/flatten_stats.json` |
| Audited the tables | 25 of 25 checks: schema, row counts, nulls, duplicates, orphans, section labels | `reports/audit_flatten.json`, `reports/audit_flatten.md` |
| Cleaned with evidence | 8 rules, each with a real example verified in the data | `reports/cleaning_log.csv`, `docs/cleaning_log.md` |
| Extracted rules (30 Type 2 diabetes trials) | 795 lines in, 795 accounted for; 172 matchable rules in 27 trials | `reports/extract_stats.json` |
| Matched 189 living patients x 30 trials | 2,959 excluded, 1,716 need information, 567 no rules, 428 possible matches | `reports/match_summary.csv` |
| Built a live screening app | Any typed-in or synthetic patient, screened with the pipeline's own matching code | `app/streamlit_app.py` |

**Examples found in the data:** NCT05893030 ("Non inclusion criteria" means exclusion), NCT06610045 ("No exclusion
criteria" is a statement), NCT07083336 (the text says "Age between 18 and 75 years" while the registry has no upper
limit), NCT07911007 (a schema-valid rule that is still wrong, kept out of matching by its low confidence).

## 6. Project plan and timeline

### 6.1 Milestones

| Milestone | Focus | Status at submission (18 December) |
|---|---|---|
| M1 | Data ingestion: acquire, reconcile, manifest | Done |
| M2 | Big-data processing: flatten, audit, cleaning log, metrics | Done |
| M3 | LLM integration and guardrails: extraction, contract, crosscheck | Done: 30-trial sample and a wide sample of 9,918 trials (`reports/extract_stats_wide.json`); ontology built (Part 3) |
| M4 | Backend APIs: MCP server, FastAPI | Done: MCP server and FastAPI (`src/eligo/mcp_server.py`, `src/eligo/api.py`) |
| M5 | Front end: screening app | Done: six pages, including the review queue and the new-trial lookup (`app/streamlit_app.py`) |
| M6 | Cloud deployment on AWS | Done: S3, ECS Fargate, ECR, Secrets Manager, CloudWatch, CloudFront (`docs/deployment.md`) |
| M7 | Testing and evaluation | Done: tests and CI; golden set, hand checks, baseline, timing, cost and Chia (results in 9.1) |
| M8 | Final polish: code freeze 15 December, rehearsed deployment | Deployment rehearsed 17 December (#85) |

### 6.2 Timeline

| Milestone | 30 Nov - 4 Dec | 5 - 9 Dec | 10 - 14 Dec | 15 - 19 Dec |
|---|:---:|:---:|:---:|:---:|
| M1 Data ingestion | X | | | |
| M2 Big-data processing pipeline | X | X | | |
| M3 LLM integration and guardrails | X | X | | |
| M4 Backend APIs (MCP server, FastAPI) | | X | X | |
| M5 Front end and application | X | X | X | |
| M6 Cloud deployment (AWS) | | | X | X |
| M7 Testing and evaluation | X | X | X | X |
| M8 Final polish (code freeze 15 Dec) | | | | X |

Final delivery: 19 December (Canvas section 6.2); we plan to submit on 18 December, as the Canvas header states.

## 7. Team roles and responsibilities

| Member | Role | Responsibilities |
|---|---|---|
| Preksha | Data engineering lead | Parts 0 to 2: setup, acquisition and reconciliation, transformation and audit; reproducible pipeline, fixture, CI and metrics; demo app; architecture |
| Pradyumna | LLM and matching lead | Parts 4 and 5: rule extraction and validation, crosscheck, synthetic patients and matching |
| Pranav | Proposal and evaluation lead | Part 11: proposal, Codelab and video; evaluation and documentation |

Work runs in parallel by Part: each Part has its own branch and pull request, CI must pass before merging, and a
teammate who did not write the code reviews it.

## 8. Risks and mitigation

### 8.1 Potential risks and 8.2 Mitigation strategies

| Risk | Mitigation |
|---|---|
| Rule extraction errors or LLM hallucination | Contract, verbatim quote check, crosscheck, low-confidence rules held back, golden set |
| Criteria for non-patients or one cohort matched against everyone | Triage before the LLM; inline cohorts documented as a known limit |
| Inconsistent source data | Heading normalisation, cleaning rules with verified examples, audit on every run |
| API failures or rate limits | Retries with backoff, resume from the last saved page, manifest of every file |
| High API cost | Record once and replay; route lines before the LLM; prompt caching |
| Scaling to more trials and patients | Columnar Parquet and DuckDB; extraction once per criteria version |
| UMLS licence delayed | MeSH-only hierarchy and the hand-checked mapping |
| Licensed vocabulary files leaking | Never stored in Git or the shared DVC bucket |

## 9. Expected outcomes and metrics

### 9.1 KPIs

| KPI | Now (measured) | Target for the final submission |
|---|---|---|
| Download reconciliation gap | 0 (`reports/reconcile.json`) | 0 |
| Lossless-split failures | 0 (`reports/flatten_stats.json`) | 0 |
| Criteria lines accounted for | 795 of 795 (`reports/extract_stats.json`) | All lines, every run |
| Crosscheck agreement | 32 of 36 = 0.889 on 30 trials (`reports/agreement.md`); 8,275 of 10,069 = 0.822 on the wide sample of 9,918 trials, target missed (`reports/agreement_wide.md`) | At least 0.85 on a larger sample (target) |
| Excluded pairs correct on hand check | B3 extended: excluded 19 of 20, possible_needs_info 20 of 20, possible_match 19 of 20 (`reports/eval_matching.md`); B4 Eligo-only exclusions 20 of 20 (`reports/eval_baseline.md`) | At least 18 of 20 (target) |
| Rule extraction accuracy on golden set | B1-P precision 48 of 78 = 0.615, target missed: a deviation from the 0.90 promised here; B1 recall 17 of 40 = 0.425, target missed (target at least 0.70, `docs/evaluation_plan.md`) (`reports/eval_golden.md`) | Field-level precision at least 0.90 (target) |
| Cost per extracted line | $0.000061 per extracted line (batch, wide sample, estimate; `reports/eval_cost_latency.md`, from `reports/batch_spend.json`) | Reported per run from the cache |

### 9.2 Expected benefits

For a coordinator, screening a patient becomes seconds instead of reading every trial, with the reason and the exact
criterion behind each answer and a list of what to collect next. Technically, the project shows a reproducible,
reconciled big-data pipeline in which an LLM is used narrowly, checked by code and by independent data, and never
trusted to decide.

## 10. Token and cost report

- **Total tokens:** 2,181,530 input and 70,811 output tokens over 542 calls for the sample (`reports/extract_stats.json`); the wide sample's batch recording and the per-line cost are in `reports/eval_cost_latency.md` (from `reports/batch_spend.json`); the agent's tokens are in `reports/agent_eval.md`.
- **Cost:** about $0.25 at the published Haiku 5.5 price (estimate, from a publisher-reported price); replay runs cost nothing.
- **Cost drivers:** the repeated system prompt on every call; the number of lines sent to the model.
- **Prompt optimisation:** a short, frozen prompt; one line per call; forced tool output; routing removes lines that need no model.
- **Caching and batching:** responses recorded once and replayed; prompt caching for the system prompt (planned); extraction only for trials whose criteria change.

## 11. Conclusion

Trial recruitment depends on matching patients to criteria written for people, not machines. Eligo makes that step
checkable: the whole registry is ingested and reconciled, criteria become validated rules, and a coordinator can screen
any patient in seconds and see exactly why each trial is a match, an exclusion or a question. It runs end to end on
real trial data and synthetic patients, matches related medical codes, explains results through an agent, and runs on
AWS, with a person still making every decision. Its measured weak point is rule extraction (B1 and B1-P missed their
targets, 9.1); matching on the rules it does produce met every hand-check target.

## 12. References

- ClinicalTrials.gov API v2 (U.S. National Library of Medicine): https://clinicaltrials.gov/data-api/api
- Synthea synthetic patient generator: https://synthetichealth.github.io/synthea/
- DVC: https://dvc.org. DuckDB: https://duckdb.org. Apache Parquet: https://parquet.apache.org
- Pydantic: https://docs.pydantic.dev
- Anthropic Claude documentation and pricing: https://docs.claude.com
- Model Context Protocol: https://modelcontextprotocol.io. LangGraph: https://langchain-ai.github.io/langgraph/
- FastAPI: https://fastapi.tiangolo.com. Streamlit: https://streamlit.io. Chroma: https://www.trychroma.com
- MeSH: https://www.nlm.nih.gov/mesh/. UMLS: https://www.nlm.nih.gov/research/umls/. SNOMED CT: https://www.snomed.org
- Kury F. et al., Chia, a large annotated corpus of clinical trial eligibility criteria, Scientific Data, 2020 (used for the external comparison, `reports/eval_chia.md`)
- TREC Clinical Trials track: https://www.trec-cds.org (considered; not run)
- Amazon Web Services documentation (S3, ECS Fargate, ECR, Secrets Manager, CloudWatch, CloudFront); GitHub Actions documentation
- Apache Airflow: https://airflow.apache.org. Snowflake: https://docs.snowflake.com

---

## Running the demo app

The app is the coordinator's screen on top of the API (`src/eligo/api.py`): every result comes from the API over
HTTP, and the app reads no data file itself. Start the API, then the app (two terminals, from the repo root):

```
dvc pull data/flat data/rules data/patients
uvicorn eligo.api:app --app-dir src --port 8000
ELIGO_API_URL=http://localhost:8000 streamlit run app/streamlit_app.py
```

It opens at http://localhost:8501 with six pages: **Screen a patient** (pick a synthetic patient or describe a new
one; results first, then what to find out next), **Patients for a trial** (every patient against one trial),
**Trial criteria** (every criteria line and what Eligo did with it), **Look up any trial** (any NCT ID in the
snapshot; extract a new trial's rules, held for review and never used in matching), **Review queue** (advance a
result to investigator review or pre-screen exclude it with a reason; download the pre-screening log as CSV) and
**How results are checked** (the checks behind the numbers). Locally the agent runs in replay mode, so "Ask why"
answers only the recorded questions. The deployed app's agent runs live (`ELIGO_AGENT_MODE=record`) with a
spend-capped Anthropic key from AWS Secrets Manager until grading ends; local runs and CI stay in replay and need no
key.

**Deployed version.** The same app runs on AWS at https://d120v1g3ieyprh.cloudfront.net (no login, synthetic
patients only), and the Airflow UI for the daily `eligo_daily` run at https://d322e0pu7zufwh.cloudfront.net/ (user
`admin`; the password is in AWS Secrets Manager, not in the repo). How it is built, deployed on merge, priced and
torn down: [`docs/deployment.md`](docs/deployment.md).

## Running the MCP server

The MCP server (Part 6) is the only door from an agent to Eligo's data. It has exactly six read-only tools and writes
one ledger row for every call, refusal and error. It never writes data and never decides eligibility: `match_patient`
runs the pipeline's own matching code (`src/eligo/match.py`). No LLM call and no API key. Library: `mcp==1.30.0`
(FastMCP).

```
dvc pull data/flat data/rules data/patients
python src/eligo/mcp_server.py --check                  # load everything, list the six tools, exit
python src/eligo/mcp_server.py                          # stdio (Claude Desktop and most MCP clients)
python src/eligo/mcp_server.py --transport http         # HTTP on http://127.0.0.1:8765/mcp; Ctrl+C to stop
python src/eligo/mcp_server.py --fixture                # the committed 7-trial fixture instead (no AWS)
```

Try it with the demo client. It calls each tool once, plus three calls that must be refused, then finds every call in
the ledger by `call_id`:

```
python src/eligo/mcp_client_demo.py --fixture           # stdio, fixture data
python src/eligo/mcp_client_demo.py                     # stdio, real data
python src/eligo/mcp_client_demo.py --transport http    # HTTP, to a server started with --transport http
```

Or in a browser with the MCP Inspector (needs Node.js; nothing is added to the repo). Use the virtual environment's
Python (`.venv\Scripts\python.exe` on Windows):

```
npx @modelcontextprotocol/inspector .venv/bin/python src/eligo/mcp_server.py
```

![The six Eligo tools in the MCP Inspector](docs/mcp_inspector.png)

| Tool | Returns |
|---|---|
| `get_trial` | Registry facts for one trial: title, status, age and sex limits, conditions, MeSH terms, number of sites, whether its criteria were extracted |
| `get_criteria` | The trial's criteria lines with what extraction did with each line, and the trial's coverage counts (paged) |
| `get_rules` | The extracted rules of one trial, each with its verbatim quote (`rule` by default; `low_confidence` on request) |
| `get_patient_summary` | Age, sex and mapped conditions of one synthetic patient; nothing else |
| `match_patient` | Pass, fail or unknown per rule with a reason, and a rollup per trial, for a patient by id or described inline; not an eligibility decision |
| `search_criteria` | Keyword search (every word must appear) in the criteria lines of the extracted trials |

**Refusals.** A call is refused with one of five codes: `invalid_input` (bad arguments, a limit above the
`params.yaml` maximum, or an inline condition not in the mapping), `not_found` (trial or patient), `not_extracted`
(the trial has no rules to show or match), `patient_deceased`, `unknown_tool`. A server fault is reported as an
`error`, never as a refusal.

**Ledger.** `outputs/ledger/mcp_ledger.jsonl` (`mcp.ledger_path`); with `--fixture`,
`tests/fixtures/out/ledger/mcp_ledger.jsonl`. Git ignores both. One JSON line per call: `call_id`, tool, arguments,
outcome (`ok`, `refused`, `error`), refusal code or error type, `response_chars`, `latency_ms`, caller. It stores the
exact length of each answer, not tokens: the server calls no LLM, and the agent's token counts are joined later by
`call_id`. An inline patient is stored as given unless `mcp.ledger_store_inline_patient` is `false`, which real patient
data would need. All settings are under `mcp:` in `params.yaml`; the page sizes are starting values, not measured.

**Expected messages.** `Tool '...' not listed, no validation will be performed` when an unknown tool is called (the
call is then refused and ledgered). With HTTP, `Error in standalone SSE writer` and `ClosedResourceError` can appear
when a client disconnects; they come from the `mcp` library after the calls have finished.

## Asking the agent

The agent (Part 7, LangGraph) answers a coordinator's question about one patient and one trial, or one patient across
the extracted trials: why a rule failed, what is still unknown, and what to collect next. It explains the results of
`match_patient`; it never decides eligibility.

What it does:

- reads data only through the six MCP tools above, over the MCP protocol (the server runs in the same process, so
  every call is in the MCP ledger);
- makes one LLM call (`claude-haiku-5-5`, prompt `prompts/agent_v4.md`) and at most one repair call;
- checks the answer in plain code: every quote must be word for word in the cited criteria line, the answer must not
  state a decision in its own words, an answer over many trials must say how many trials it saw without per-rule
  detail, and rollup claims in a few fixed sentence patterns ("3 possible_needs_info", "NCT05893030 is excluded",
  "excluded: NCT..., NCT...") must agree with `match_patient`. The rollup check catches count and rollup claims in
  those patterns only, not every possible misstatement. An answer that still fails after the repair is replaced by
  a fixed decline message;
- fills two fields by code, never by the LLM: `outcome_summary` (one line per trial, copied from `match_patient`) and
  `missing_information` (every rule `match_patient` left unknown, in every trial: what to collect next).

What it does not do:

- decide eligibility. A question that asks for a decision ("Is this patient eligible?", "Should I enrol her?")
  declines before any tool or LLM call. A question about a result ("Why is this patient ineligible for
  NCT07083336?") is answered with the rule results;
- answer questions outside the screening results (for example dosing): the LLM declines them;
- wait for input. `missing_information` is a list for the coordinator, not a question.

```
python src/eligo/agent.py --fixture --question "Why was this patient excluded from NCT00052104?"    # a recorded fixture question, replayed from outputs/cache_agent/
python src/eligo/agent.py --fixture --question "Is this patient eligible?"    # declines with no LLM call
dvc pull data/flat data/rules data/patients
python src/eligo/agent.py --patient 75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8 --nct-id NCT07083336 \
    --question "What should I collect next for this patient?"
python src/eligo/agent.py ... --nct-id all              # one patient across every extracted trial
python src/eligo/agent.py ... --json                    # the full answer as JSON
python src/eligo/agent.py ... --stdio                   # the MCP server as a subprocess instead
```

From Python (the API calls this for `GET /screen/{id}/why`). `patient` is a patient id or an inline patient
`{age_years, sex, current_conditions, past_conditions}`; `nct_id=None` covers every extracted trial. The contract is
in the docstring of `src/eligo/agent.py`.

```python
from eligo.agent import explain, aexplain

answer = explain("75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8", "NCT07083336", "What should I collect next?")
answer = await aexplain(patient, nct_id, question)     # inside an event loop (FastAPI)
answer.answer, answer.citations, answer.outcome_summary, answer.missing_information, answer.declined
```

**Replay by default.** Every LLM response is stored once in `outputs/cache_agent/` and replayed from there, so the
agent runs with no API key; a question that was never recorded stops with "no cached agent response ... record it
with --record". Recording calls the API only for questions not yet in the cache and needs `ANTHROPIC_API_KEY` in
`.env`: `python src/eligo/agent.py ... --record`. CI and the tests only replay.

**When the recorded answers go stale.** The cache key includes the full request, which holds `match_patient`'s
output and the criteria text. A change to `match.py`, the condition mapping, the patients or `mcp.rules_paths`
therefore stops the recorded answers from replaying, and `tests/test_agent_replay.py` fails (in CI for the
fixture set; locally, with the data pulled, for the real set). That is intended: the explanations are stale and
must be re-recorded. Report-only stages, the API, the app and deployment do not affect the agent. The re-record
plan and its owner are under "Next" in `docs/status.md`.

**Results (prompt v4, measured).** 18 questions, 12 on the real demo pairs and 6 on the fixture
(`python src/eligo/agent_eval.py`; reports `reports/agent_eval.md` and `reports/agent_eval_v4_fixture.md`): 14 passed
every check first time with no repair, 1 dosing question declined as out of scope, and 3 eligibility questions
declined with no LLM call. 15 LLM calls, 122,013 input and 7,398 output tokens, $0.0159 at the standard price of
$0.10 / $0.50 per million tokens (publisher-reported). The v1, v2 and v3 baselines are in `reports/agent_eval_v1.md`,
`reports/agent_eval_v2.md` and `reports/agent_eval_v3.md`, and the v1 / v2 / v3 / v4 comparison is at the end of
`reports/agent_eval.md`. Passing the checks does not make an answer right: the answers were also read by hand, and
the errors found are listed in `docs/status.md`.

**Ledgers.** One row per LLM call in `outputs/ledger/agent_ledger.jsonl` (fixture: `tests/fixtures/out/ledger/`), with
the token usage and the `call_id`s of the MCP calls in its context, so tokens join the MCP ledger. Git ignores both.
LangSmith tracing is off unless `LANGSMITH_TRACING` is set.

## Rebuilding the ontology (Part 3)

Part 3 links the condition words in rules to patient codes through the SNOMED CT "is a" hierarchy, so a more specific
patient code meets a broader rule term ("a kind of"), never the reverse. Matching reads `patients.match_mapping`
(`mappings/conditions_v2_expanded.csv`); a person approved every row behind it in `mappings/conditions_v2.csv`. The
results are in `reports/ontology_audit.md`.

Everything matching needs is committed, so `pytest -q`, the app and the MCP server need no UMLS files. Rebuilding the
ontology needs a UMLS licence and the release pinned in `params.yaml` under `ontology:` (UMLS 2026AB, with the SHA-256
of every file read). The licensed files and everything built from them stay in `data/vocab/`, which Git and DVC ignore.

```
# put the UMLS 2026AB META files in data/vocab/umls/2026AB/META/ (ontology.meta_dir)
dvc pull data/synthea data/patients              # the Synthea jar and the patients generated with it
python src/eligo/synthea_codes.py                # codes Synthea can generate: mappings/synthea_condition_codes.csv
python src/eligo/ontology.py                     # slice: seed codes plus every "is a" ancestor (local)
python src/eligo/ancestors.py                    # ancestors table (local)
python src/eligo/candidates.py                   # Chroma index of candidate codes for review (local)
python src/eligo/expand_mapping.py               # mappings/conditions_v2_expanded.csv
python src/eligo/ontology_match_diff.py          # before and after, rule by rule: reports/ontology_match_diff.*
dvc repro -s match                               # match with the expanded mapping
python src/eligo/ontology_rdf.py                 # independent check with RDF and SPARQL: reports/ontology_rdf_check.json
python src/eligo/ontology_audit.py               # reports/ontology_audit.md and .json
```

Every script also runs on small constructed files with `--fixture`, with no licence; the tests do this. To add mapping
rows: review candidates with `python src/eligo/mapping_review.py`, add the approved rows to `mappings/conditions_v2.csv`
(checked by `tests/test_conditions_v2.py`), then rerun from `expand_mapping.py`. The MeSH to SNOMED CT crosswalk
sample: `python src/eligo/crosswalk_sample.py` writes a local marking sheet of 20 pairs; once it is marked,
`--report --marked-by "..."` writes `reports/crosswalk_precision.csv` and `.json`.

## Reproducing the data pipeline

The pipeline downloads every study from the ClinicalTrials.gov API v2, reconciles the download against the API's own
counts, flattens the nested JSON into five Parquet tables, audits them, writes a cleaning log, then samples trials,
extracts and cross-checks rules, and matches synthetic patients.

```
acquire -> reconcile -> flatten -> audit -> cleaning_log -> metrics -> sample -> extract -> crosscheck -> match
```

Every stage is defined in `dvc.yaml`; every setting is in `params.yaml`. The snapshot used in our reports is
`20261201T0531Z` (see `reports/manifest.json`).

### Requirements

- Python 3.11, Git
- Free disk space: at least twice the snapshot size of 10,640,562,479 bytes (`reports/manifest.json`), because DVC
  keeps a cache copy of the data

### Path A: reproduce our exact numbers (needs the project data key)

1. Clone and set up the environment:

   ```
   git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
   cd eligo
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Configure access to the DVC remote (S3 bucket `eligo-dvc`, region `us-east-2`). Ask the team for the project data
   key, then:

   ```
   aws configure --profile eligo
   dvc remote modify --local storage profile eligo
   ```

3. Restore the data and rebuild everything:

   ```
   dvc pull
   dvc repro
   dvc metrics show
   ```

   The acquire stage is frozen, so `dvc repro` never re-downloads; it rebuilds every report from the pulled snapshot.
   A second `dvc repro` reports "Data and pipelines are up to date." If you pulled only some folders (for example
   `dvc pull data/flat data/rules data/patients`), run single stages with `dvc repro -s <stage>`.

### Path B: run without AWS (the committed fixture)

`tests/fixtures/` holds 7 real trials from the snapshot, one for each cleaning-log example. The whole pipeline runs on
them with no network and no AWS:

```
git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
cd eligo
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Any stage can also be run on the fixture by hand, for example `python src/eligo/flatten.py --fixture`. GitHub Actions
runs `pytest -q` on every pull request (`.github/workflows/ci.yml`).

### Taking a new snapshot

The registry changes daily, so a new download gives different numbers. To take one deliberately:

```
dvc unfreeze acquire
dvc repro -f acquire
dvc repro
dvc freeze acquire
```

The acquire stage is frozen, so `dvc repro` never re-downloads by accident. These commands unfreeze it, take a new
snapshot (replacing `data/raw` and `reports/manifest.json`), rerun every later stage, and freeze it again.

### Where the evidence is

| File | What it shows |
|---|---|
| `reports/manifest.json` | Snapshot id, pages, studies, bytes and SHA-256 of every downloaded file |
| `reports/reconcile.json` | Download vs the API's `totalCount` and the stats endpoint; per-file hash check |
| `reports/flatten_stats.json` | Rows per table, lossless-split result, run time |
| `reports/audit_flatten.md` | Schema, row-count, duplicate, null, orphan and section checks; exploratory profile |
| `reports/cleaning_log.csv`, `docs/cleaning_log.md` | Each cleaning rule, a verified real example, rows affected, its test |
| `reports/metrics.json` | Key counts for `dvc metrics show` |
| `reports/extract_stats.json`, `reports/coverage.csv` | Where every criteria line went in the sample; token totals |
| `reports/agreement.md`, `reports/agreement.csv` | LLM age and sex rules vs the registry's structured fields |
| `reports/match_summary.csv`, `reports/match_results.csv` | Every patient-trial result and every rule outcome, with reasons |
| `reports/ontology_audit.md`, `reports/ontology_audit.json` | Ontology build counts and checks, the independent SPARQL check, the crosswalk sample and the effect on matching |
| `reports/ontology_match_diff.csv`, `reports/ontology_match_diff.json` | Every rule outcome the ontology changed, with the reason before and after |
| `reports/ontology_rdf_check.json` | SPARQL ancestors compared with the ancestors table, pair by pair |
| `reports/crosswalk_precision.csv`, `reports/crosswalk_precision.json` | The MeSH to SNOMED CT crosswalk sample, its verdicts and who gave them |

## Use of generative AI

Claude (Anthropic) was used to help write and test code, draft documentation, the proposal and the Codelab, and review
designs. The team reviewed, ran and verified everything submitted, and can explain every file. Claude Haiku 5.5 is also
a component of the system: it proposes rules from criteria text, behind a validation contract, and never decides
eligibility.
