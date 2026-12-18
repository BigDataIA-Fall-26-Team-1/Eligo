summary: Eligo final report: clinical trial pre-screening from free-text eligibility criteria, from the raw registry to a deployed, evaluated system
id: eligo-final
categories: Data Engineering, Big Data, LLM, Cloud
tags: dvc, duckdb, airflow, snowflake, pydantic, claude, mcp, langgraph, fastapi, streamlit, aws, ecs
status: Published
authors: Preksha, Pradyumna, Pranav
feedback link: https://github.com/BigDataIA-Fall-26-Team-1/eligo/issues

# Eligo: Clinical Trial Pre-Screening, Final Report

## Overview
Duration: 0:04

Eligo turns the free-text eligibility criteria of clinical trials into validated, machine-checkable rules, and
pre-screens patients against them with a reason and the exact criterion behind every answer. A clinical research
coordinator makes every decision; Eligo never decides eligibility.

This Codelab is our final project report: the problem, the architecture and the reasons behind each technology, every
stage of the pipeline, the agent, the deployment on AWS, the evaluation with its misses stated plainly, the challenges
we hit and how we solved them, and our limits. Steps that have something to show end with an "In the demo" note.

### Links

| What | Where |
|---|---|
| Deployed app | [d120v1g3ieyprh.cloudfront.net](https://d120v1g3ieyprh.cloudfront.net) (no login; synthetic patients only) |
| Deployed Airflow | [d322e0pu7zufwh.cloudfront.net](https://d322e0pu7zufwh.cloudfront.net) (user admin; password in the Canvas submission) |
| Repository | [BigDataIA-Fall-26-Team-1/eligo](https://github.com/BigDataIA-Fall-26-Team-1/eligo) |
| Kanban board |[Eligo Delivery Roadmap](https://github.com/orgs/BigDataIA-Fall-26-Team-1/projects/2) |
| Deploy runs | [deploy.yml runs](https://github.com/BigDataIA-Fall-26-Team-1/Eligo/actions/workflows/deploy.yml) |
| Demo Video | [https://drive.google.com/file/d/1mKx4aqqSJBBADsfEPjOY71B4P7swk4u8/views](https://drive.google.com/file/d/1mKx4aqqSJBBADsfEPjOY71B4P7swk4u8/view) |
| Proposal Codelab (4 December) | [eligo-proposal](../eligo-proposal/) |

### How numbers are labelled
Every number names the repo file it comes from and carries a label: **measured** (read from a repo file),
**estimate** (for example tokens times a published price), **target** (fixed in the evaluation plan before
measuring), **setting** (a value in `params.yaml`) or **publisher-reported**. If this Codelab and a file disagree,
the file is right.

### The team

| Member | Parts |
|---|---|
| Preksha | Parts 0 to 2 (data pipeline), Part 8 (API and app), Snowflake load, Airflow DAG, wide-sample batch extraction, patient expansion, golden-set labels, B3 hand check |
| Pradyumna | Part 4 (rule extraction, crosscheck), Part 5 (matching, lab matching), Part 7 (agent), Part 10 (evaluation plan and scoring) |
| Pranav | Part 3 (ontology), Part 6 (MCP server), Part 9 (AWS deployment and CI/CD) |

> aside positive
> In the demo: open the deployed app on its first page, say the one-line purpose under the Eligo name, and point at
> "Synthetic patients only, not for clinical use".

## The problem, the user and the value
Duration: 0:04

### The user and the task
A clinical research coordinator at a hospital finds patients for clinical trials. Each trial's sponsor writes the
eligibility criteria as free text: age ranges, diagnoses, lab limits, recent treatments, and sometimes sections that
apply only to caregivers, donors or one study arm. Today the coordinator reads that text by hand, for every patient
and every trial. Most possible matches are never checked, and the reason behind a decision is rarely written down.

### Why it is hard
- **The rules live in unstructured text written in many styles.** "Non-inclusion criteria" means exclusion; "No
  exclusion criteria" is a statement, not a heading; 18,622 trials with criteria have no inclusion or exclusion
  heading at all (measured, `reports/metrics.json`).
- **Some criteria are about other people or one cohort.** 247,111 criteria lines sit under a heading qualifier
  (measured, `reports/cleaning_log.csv`). Matching them against every patient would be wrong.
- **Some criteria are judgement calls** ("adequate organ function") that no system should decide alone.
- **The registry is large and changes daily:** 613,955 studies in our snapshot, 64,893 of them recruiting (measured,
  `reports/manifest.json`, `reports/metrics.json`).

### What Eligo does
- An LLM turns each criteria line into typed rules **once**; every rule is checked by code before it is used.
- **Plain code matches** a patient against the rules: pass, fail or unknown per rule, always with a reason and the
  quoted criteria line. Unknown is never guessed; it becomes a list of what to collect next.
- An **agent explains** results in plain language, with exact quotes checked by code. It never decides.
- A **coordinator makes every decision**, recorded with who, when and why.

### Design principles
1. The LLM only turns one criteria line into typed rules. It never decides eligibility.
2. Matching is deterministic code: pass, fail or unknown per rule, always with a reason.
3. People approve uncertain rules, every condition mapping and every patient-trial decision.
4. Every hand-off reconciles or explains its gap. Honest coverage beats forced coverage.
5. Every LLM answer is recorded once and replayed, so anyone can reproduce our numbers without an API key.

### What was promised and what was delivered
- **Committed in the proposal (4 December):** the data pipeline; an ontology for one disease area; rule extraction
  with validation; the crosscheck; coverage and triage; Synthea patients; matching with the hierarchy; the MCP server;
  the LangGraph agent; FastAPI and Streamlit with dynamic inputs (any trial by NCT ID, any patient by form); AWS
  deployment; CI; golden-set evaluation; a token and cost report. **All delivered.**
- **Stretch in the proposal:** more disease areas, lab (LOINC) rules, change tracking, a Claude Desktop demo.
  **Delivered from the stretch list:** more disease areas (a batch run on 9,918 trials in 23 areas) and lab matching.
- **Deviation from the proposal, stated openly:** README 9.1 promised rule extraction precision of at least 0.90; we
  measured 0.615 (see "Evaluation").

## Architecture and technology choices
Duration: 0:06

![Eligo system architecture](diagrams/architecture.png)

![Eligo data flow](diagrams/data_flow_diagram.png)

### Layers

| Layer | What runs | Status |
|---|---|---|
| Sources | ClinicalTrials.gov API v2 and its stats endpoint; Synthea synthetic patients; MeSH, SNOMED CT and UMLS (local, licensed) | Built |
| Data engineering | acquire, reconcile, flatten, audit, cleaning log, metrics as DVC stages; Parquet and DuckDB | Built |
| Orchestration | DVC pipeline (`dvc.yaml`); Airflow DAG `eligo_daily`, one task per DVC stage | Built; Airflow deployed on AWS |
| Warehouse | Snowflake: one-time load of the five tables with a reconciliation report | Built (not read by the deployed system) |
| Intelligence | Claude Haiku 5.5 behind a Pydantic contract and a replay cache; deterministic matching; ontology with Chroma candidates | Built |
| Agentic | MCP server (six read-only tools, ledger); LangGraph agent that explains and never decides | Built; agent live on AWS |
| Serving | FastAPI (the single audited writer); Streamlit app (six pages) | Built; deployed |
| AWS | S3 (DVC remote), ECR, ECS Fargate, Application Load Balancer, CloudFront, Secrets Manager, CloudWatch | Built |
| CI/CD | GitHub Actions: tests on every pull request; deploy on merge to main through OIDC | Built |

### The four flows
1. **Batch build:** acquire, reconcile, flatten and audit, sample, extract rules, crosscheck, match. Each stage writes
   a report that a check or a person can open; a failed balance check stops the run.
2. **Daily schedule:** Airflow runs the same stage scripts in `dvc.yaml` order; a failing check stops every later task.
3. **On-demand trial:** a coordinator enters any NCT ID in the snapshot; the API extracts its rules live and holds
   them for review; matching never uses held rules.
4. **Screening request:** the app sends a patient to the API; the API runs the same matching code as the pipeline; the
   coordinator can ask the agent why; the agent reads data only through the MCP server; decisions are written by the
   API.

### Why each technology earns its place

| Choice | Why | Alternative rejected |
|---|---|---|
| Parquet + DuckDB | The flatten of the full snapshot runs on one laptop in about two minutes (measured, `reports/flatten_stats.json`) | Spark or EMR: added cost with no measured need |
| DVC + S3 | One-command, hash-checked rebuild; raw data never in Git; graders restore with `dvc pull` | Data in Git |
| Claude Haiku 5.5 | The task is narrow (one line to typed rules); a small model behind a strict contract is enough and cheap | A larger model |
| Message Batches API | About 131,500 extraction calls for the wide sample at about $8 (estimate) | One call at a time |
| Pydantic contract | Refuses malformed output with a precise code instead of trusting the model | Free-form JSON |
| MCP server | One read-only, logged door between any agent and the data | An agent querying tables directly |
| LangGraph | Explicit states and stopping rules: guard, check, one repair, decline | A free-running agent loop |
| FastAPI | Typed inputs, one audited write path | The app writing files |
| Streamlit | Fast to build a coordinator screen | A custom front end |
| ECS Fargate | Long-running containers without managing servers; Streamlit needs a server | Lambda (does not fit Streamlit) |
| GitHub OIDC | Deploys with no stored AWS keys | Long-lived keys in GitHub |
| Airflow | Scheduled runs of the same stage scripts as DVC | Cron |

> aside positive
> In the demo: trace the five bands of the architecture figure with the cursor, then point at band 5 of the data
> flow figure: the app talks only to FastAPI, and the model is called in two places, rule extraction and the agent.

## Parts 0 and 1: acquisition and reconciliation
Duration: 0:05

### Acquisition (`src/eligo/acquire.py`)
- Pages through `/api/v2/studies` with `nextPageToken`, retries timeouts, 429 and 5xx with growing waits, stops on
  other 4xx, saves every response as raw bytes, can resume a stopped run, and writes a manifest with the SHA-256 of
  every file.
- The stats endpoint is captured in the same run, so the download is checked against two independent counts taken at
  the same moment.
- A request for 1,001 studies per page returned 1,000, byte-identical to a request for 1,000 (measured,
  `data/sample/ctgov_pagesize_*`): the API caps pages silently, so the script never assumes a page size.
- Snapshot **20261201T0531Z**: **613,955 studies, 614 pages, 10,640,562,479 bytes** (measured,
  `reports/manifest.json`).
- The acquire stage is frozen in `dvc.yaml`, so `dvc repro` never downloads the registry again by accident.

### Reconciliation (`src/eligo/reconcile.py`)
Seven checks, **7 of 7 pass, gap 0** (measured, `reports/reconcile.json`):

| Check | What it proves |
|---|---|
| Download complete | The run finished without a stopped page |
| Count vs stats endpoint | Our count equals the registry's own total, taken in the same run |
| Count vs API total | Our count equals the total the paging API reported |
| Pages sum to total | No page was lost or counted twice |
| No duplicate IDs | No study appears twice |
| No missing IDs | Every expected study is present |
| Every file re-hashed | Every raw file still matches its SHA-256 in the manifest |

## Part 2: transformation, audit, cleaning and Snowflake
Duration: 0:06

### Transformation (`src/eligo/flatten.py`)
Writes five Parquet tables one page at a time and never reads people's contact details (data minimisation).

| Table | One row per | Rows (measured, `reports/flatten_stats.json`) |
|---|---|---|
| trials | study | 613,955 |
| conditions | study and condition | 1,107,012 |
| mesh | study and MeSH term | 4,443,827 |
| criteria_lines | criteria line | 12,088,069 |
| sites | study and location | 3,570,426 |

- **Lossless split:** every line, blanks included, joins back to the exact original text: **0 failures** (measured,
  `reports/metrics.json`).
- `raw_text` is never edited; `clean_text` drops markdown escapes and bullet markers.
- Ages become years; a missing maximum age is stored as "no upper limit", not unknown (288,064 trials, measured,
  `reports/cleaning_log.csv`).
- Heading detection handles the Turkish dotted capital I, bullets, numbers, escaped bold, full-width colons,
  qualifier words, "Non-inclusion criteria" (exclusion) and "No exclusion criteria" (a statement).

### Audit and cleaning log
- **25 of 25 DuckDB checks pass** (measured, `reports/audit_flatten.json`): schema, row counts, non-null IDs,
  duplicates, orphans and section labels, plus an exploratory profile.
- **8 cleaning rules**, each with a real example that the script verifies shows the artifact (measured,
  `reports/cleaning_log.csv`, `docs/cleaning_log.md`). This verification caught a real bug: DuckDB and Python
  lowercase the Turkish dotted I differently.
- Heading coverage: 0.969615 of trials with criteria (measured, `reports/metrics.json`).

| Trial | Text | What a naive parser gets wrong |
|---|---|---|
| NCT05893030 | "Non inclusion criteria:" | Treats exclusion criteria as inclusion |
| NCT06610045 | "No exclusion criteria" | Treats a statement as a heading over missing criteria |
| NCT07060235 | A heading with the Turkish dotted capital I | Mislabels the section |
| NCT07584135 | No maximum age in the registry | Treats "no upper limit" as unknown |

The `population_qualifier_kept` rule counts criterion lines under any heading qualifier except key, main, general
and none_declared: other people, single cohorts or arms, and other labels (247,111 lines, `reports/cleaning_log.csv`).

### Snowflake
`src/eligo/snowflake_load.py` loads the five cleaned tables (not the raw JSON) into Snowflake and reconciles them
against the Parquet files: **5 of 5 tables match**, including 12,088,069 criteria lines (measured,
`reports/snowflake_load.json`). It is a one-time cloud load, not a DVC stage; the deployed system reads the Parquet
files, so no Snowflake login is needed on AWS.

## Part 3: the ontology
Duration: 0:07

### The problem in one example
A trial rule names a condition in words; a patient record holds SNOMED CT codes. Trial NCT07420023, line 29 (an
exclusion), says "Have a malignant disease". Patient 1dd852e2 has `254837009`, "Malignant neoplasm of breast". The
words and the code do not match, so before Part 3 the rule said `term 'malignant disease' not mapped` and the result
was unknown, although the patient clearly has a cancer (`reports/ontology_match_diff.csv`).

**The fix:** add the SNOMED CT "is a" hierarchy, so a more specific patient code (breast cancer) meets a broader rule
term (malignant disease), but never the reverse.

### How it works
1. **Seeds:** every condition code Synthea can generate, 333 codes from 242 module files
   (`mappings/synthea_condition_codes.csv`).
2. **Slice** (`src/eligo/ontology.py`): from UMLS 2026AB, the seeds plus all their "is a" parents up to the top:
   **1,670 concepts and 3,090 "is a" links**; 430 of them also have a MeSH heading (`reports/ontology_audit.md`).
3. **Ancestors table** (`src/eligo/ancestors.py`): for every code, every code above it and how many steps away:
   **24,468 rows**, longest chain 10 steps, 1,002 codes with more than one parent (`reports/ontology_audit.md`). "Is
   breast cancer a kind of malignant disease?" becomes one lookup.
4. **Candidates** (`src/eligo/candidates.py`): a local Chroma index of concept names suggests up to 10 codes for a
   rule term. It only suggests; it never decides.
5. **Mapping** (`mappings/conditions_v2.csv`): a person picks the code for each rule term and says whether it means
   "this code only" (self) or "this code and everything below it" (children): **112 rows for 107 terms**, 40 self and
   72 children. Mapping v1 had 14 rows; 93 rows were added for the most frequent wide-sample terms (PR #156).
6. **Expand** (`src/eligo/expand_mapping.py`): each mapping row becomes the patient codes it covers: **293 rows**
   (`mappings/conditions_v2_expanded.csv`). The one row "malignant disease" covers 19 Synthea cancer codes.
7. **Match:** the normal matching code reads the expanded mapping. No LLM at match time.

### How to read a match reason
`found 254837009 (active), a kind of 363346000 (254837009 > 188361007 > 363346000)` means the record has breast
cancer with no stop date (still active), 363346000 ("Malignant neoplastic disease") is the code the rule term is
mapped to, and the path up the hierarchy takes two steps. Line 29 is an exclusion, so having the condition fails it.
A patient with none of the 19 cancer codes now passes the same rule, with `not in record (active, 19 mapped codes)`.

### Three rules that keep it safe
1. **Direction:** a specific code meets a broader rule term, never the reverse. Checked in
   `reports/ontology_rdf_check.json` (passed).
2. **Only "is a" links:** other links such as "due to" would make a diabetes complication count as diabetes itself.
3. **Type 2 diabetes stays exact:** no Synthea code sits under 44054006, and type 2 diabetes matching had 0 changes
   (`reports/ontology_audit.md`, `reports/ontology_match_diff.json`). Prediabetes is never mapped to diabetes.

### Key numbers

| What | Number | File |
|---|---|---|
| Vocabulary versions | UMLS 2026AB, SNOMEDCT_US_2026_09_01, MSH2027_2026_09_18 | `reports/ontology_audit.md` |
| Independent check | SPARQL over RDF: 24,468 pairs, 0 differences; 293 expanded rows checked | `reports/ontology_rdf_check.json` |
| Effect (30 trials, 189 patients) | 945 of 32,508 rule outcomes went from unknown to a decision | `reports/ontology_match_diff.json` |
| Unknown outcomes | 13,932 before, 12,987 after | `reports/ontology_match_diff.json` |
| Unknown because the term is not mapped | 6,615 before, 5,670 after | `reports/ontology_match_diff.json` |
| Patient-trial results changed | 41 (needs information to excluded), 38 patients, 3 trials | `reports/ontology_audit.md` |
| Wide sample | mapped terms 15 to 107 of 4,252; mapped rules 415 to 2,172 of 9,214 | `reports/mapping_coverage_wide.csv` |

**Why the effect looks small on 30 trials:** of the 12,987 unknowns left, 5,670 are condition terms with no mapping
row yet and the rest are labs (4,650), pregnancy (1,344), medications (1,134) and procedures (189), which the
hierarchy cannot reach.

**Licensing:** the UMLS files stay in `data/vocab/`, ignored by Git, DVC and Docker; tests use constructed fixtures.

> aside positive
> In the demo: "Patients for a trial", NCT07420023, open patient 1dd852e2 in "Screen a patient" and point at the
> line 29 row with the "a kind of" reason. Avoid NCT07911007 and NCT05651919 (known inline-cohort limit).

## Part 4: rule extraction with guardrails
Duration: 0:07

### The pipeline
1. **Routing in code, before any LLM call.** Every line gets exactly one category: blank or heading
   (`not_a_criterion`); "No exclusion criteria" (`none_declared`, zero rules is correct); no section heading
   (`no_section_heading`, never guessed); a heading naming a non-patient group (`non_patient_population`); another
   non-patient qualifier (`cohort_specific`); a nested inclusion line under "at least one of"
   (`inclusion_disjunction`). The stage fails if lines in and lines accounted for differ.
2. **Claude Haiku 5.5** gets one line's clean text and its parent line, with a frozen, versioned prompt
   (`prompts/extract_v1.md`), and must answer with one forced tool call.
3. **The contract** (`src/eligo/contract.py`), a closed catalog of 8 fields:

| Field | Operators | Value |
|---|---|---|
| age | gte, lte, gt, lt, eq | number with a time unit |
| sex | eq | male or female |
| condition_present / condition_absent | present / absent | a condition term |
| pregnancy | present, absent | none |
| lab_range | gte, lte, gt, lt, eq | number, unit and lab item |
| medication_within / procedure_within | present, absent | term, time unit and window |

   The output is either rules or one decline (out_of_catalog, subjective, administrative, not_patient_criterion,
   ambiguous). Five refusal codes: both_rule_and_decline, unknown_field, bad_unit, malformed, span_not_found. Every
   rule must quote a span that appears verbatim in the line. Polarity comes from the line's section, never from the
   model. A rule below confidence 0.7 (setting, not tuned) sends its line to low_confidence, kept out of matching.
4. **Record once, replay forever:** each response is stored under a SHA-256 of prompt version, model, effort and
   text; a cached entry is refused if the prompt or tool schema changed without a version bump. Replay needs no key.

### The 30-trial sample
- 720 recruiting trials carry the MeSH term "Diabetes Mellitus, Type 2"; 30 were chosen by md5 order (measured,
  `reports/sample.json`).
- 795 lines in, 795 accounted for; not_a_criterion 218, no_section_heading 5; 572 reached the model: rule 114,
  low_confidence 60, declines 349 (out_of_catalog 121, ambiguous 86, administrative 75, subjective 56,
  not_patient_criterion 11), refused 49 (both_rule_and_decline 37, malformed 9, bad_unit 3) (measured,
  `reports/extract_stats.json`).
- 274 rules written; 172 matchable rules in 27 trials: lab_range 53, condition_present 52, age 42, pregnancy 12,
  medication_within 6, condition_absent 4, sex 2, procedure_within 1 (measured, `docs/status.md`).
- Recording: 2,181,530 input and 70,811 output tokens over 542 calls, about $0.25 (estimate).

### The wide sample (9,918 trials)
- 23 MeSH disease areas, 600 recruiting trials per area by md5 order (8,659), plus 1,259 trials so every one of 4,180
  conditions is covered: 9,918 trials (measured, `reports/sample_wide.json`, `reports/sample_wide_areas.csv`).
- 218,361 lines, balanced, not_recorded 0. Routed before the model: not_a_criterion 64,978; no_section_heading 4,847;
  cohort_specific 4,205; inclusion_disjunction 964; non_patient_population 602; none_declared 13. 142,752 lines
  reached the model: rule 23,802; low_confidence 9,287; declines 101,913; refused 7,750. 46,785 rules, 31,641 of them
  on rule lines in 7,889 trials (measured, `reports/extract_stats_wide.json`).
- Recorded with the Message Batches API: a 20-request trial run, then 131,496 requests; 0 errored, expired or
  canceled; about $8.00 (estimate, `reports/batch_spend.json`; the Anthropic Console bill is the authority).
  Results per disease area: `reports/area_results_wide.md`.

> aside positive
> In the demo: open "Trial criteria", pick a trial, and point at the four cards and the "What Eligo did with it"
> column: used in matching, held back for review, or left for a person, with the reason.

## The crosscheck against the registry
Duration: 0:04

The registry's structured minimum age, maximum age and sex are compared with the model's rules; the model never sees
those fields. An exclusion flips side and strictness, several bounds are combined, and each row gets one of six
outcomes (agree, boundary, disagree, llm_only, structured_only, both_unrestricted). Rate = agree / (agree + boundary
+ disagree + llm_only).

| Sample | Agreement | Target | Result |
|---|---|---|---|
| 30 trials | 32 of 36 = 0.889 | 0.85 | met (`reports/agreement.md`) |
| Wide | 8,275 of 10,069 = 0.822 | 0.85 | **missed** (`reports/agreement_wide.md`) |

- Wide by field: age_min 0.854, age_max 0.821, sex 0.525 (measured, `reports/agreement_wide.md`).
- The non-agreeing rows on 30 trials were read by hand: NCT07083336 (the text says "Age between 18 and 75 years", the
  registry has no upper limit); NCT07702890 (four inline cohorts merged into one rule); NCT07911007 ("age at diabetes
  diagnosis over 30" encoded as age, flagged low confidence and kept out of matching).
- **Why sex agreement is 0.525:** of 327 disagreements, 246 (75.2%) are sex rules taken from subgroup lines
  (pregnancy, breastfeeding, childbearing potential, contraception, menopause); 34 cohort lines; 32 registry ALL
  without a subgroup keyword; 15 other (measured, `reports/sex_disagreement_wide.md`). A hand check of 20: registry
  right 18, model right 2 (measured, `reports/sex_disagreement_check.md`).
- **The fix (#145, in matching):** a sex rule from a subgroup line is unknown; pairs failing on that rule alone went
  from 4,158 to 21 (measured, `docs/status.md`). A pregnancy rule now passes a man where he satisfies it.

## Part 5: patients and matching
Duration: 0:07

### Patients
- Synthea with fixed seeds, Massachusetts, ages 18 to 90, reference date 2026-12-01 (settings, `params.yaml`).
- The first 50 living patients covered few of the conditions the wide sample asks about, and the TA asked for more
  patients. `src/eligo/patient_targets.py` lists which Synthea condition codes the trials need against the patients
  who have them (`reports/patient_targets.csv`). `src/eligo/synthea_expand.py` then runs Synthea once per disease
  batch with its own seed and a "keep" module, living patients only, with the original 50 unchanged.
- Result: **203 records, 189 living** (50 original plus 139 condition-targeted) in batches such as HIV, type 2
  diabetes, several cancers, heart failure and stroke, rheumatoid arthritis and lupus, epilepsy and dementia,
  substance use, kidney disease and COPD, atrial fibrillation and depression (measured,
  `reports/patient_expansion.json`, `params.yaml patients.expansion`).
- Some batches came up short because Synthea ran out of attempts (rare cancers, rheumatoid arthritis and lupus, atrial
  fibrillation), and the acute myeloid leukaemia batch produced no living patient, so it was dropped; each batch's
  count is in `reports/patient_expansion.json`. The 50 kept their ids, so the agent's recorded demo pairs stayed valid.

### Matching rules (`src/eligo/match.py`)
- Only rules from `rule` lines are used; low-confidence rules never reach matching.
- Each rule gives pass, fail or unknown with a reason that names only the code the rule asks about.
- Rollup per patient and trial: any fail gives **excluded**; otherwise any unknown gives **needs information**; all
  pass gives **possible match**; no matchable rules gives **review manually**. Possible match is not "eligible"; lines
  Eligo did not encode are counted as needing manual review.
- "Not in record" counts as absent, because Synthea writes complete records for the conditions it models. With real
  health records this would have to be unknown.

### Lab matching (#116)
- `mappings/labs_v1.csv`: 23 hand-made rows mapping a rule's lab item to a LOINC code and the unit Synthea records
  (HbA1c 4548-4, BMI 39156-5, body weight 29463-7, hemoglobin 718-7, hematocrit 4544-3, triglyceride 2571-8).
- No unit conversion ever; a different unit is unknown. The latest result on or before the reference date is used if
  it is no older than 365 days (setting).
- On the 30 trials (50 patients at the time), lab rule outcomes went from 2,650 unknown to pass 984, fail 271,
  unknown 1,395 (measured, `docs/status.md`).

### Results
- 30 trials x 189 patients = **5,670 pairs:** excluded 2,959; needs information 1,716; review manually 567; possible
  match 428 (measured, `reports/match_summary.csv`).
- **32,508 rule outcomes:** pass 14,326; fail 5,195; unknown 12,987 (measured, `reports/match_results.csv`).
- Wide batch: 5,980,149 rule outcomes; excluded 405,102; needs information 753,813; possible match 332,106; review
  manually 383,481 (measured, `reports/match_summary_wide.csv`).

### Worked example: patient 08917fa9 and NCT07083336
The patient is 29 years old and female; the registry gives the trial a minimum age of 18, no maximum, sex ALL. Every
row comes from `reports/match_results.csv` (measured).

| Line | Section | Line text | Rule | Outcome | Reason |
|---|---|---|---|---|---|
| 3 | inclusion | "Patients diagnosed with type 2 diabetes and NAFLD." | condition present: type 2 diabetes | **fail** | not in record |
| 3 | inclusion | same | condition present: NAFLD | unknown | term not mapped |
| 4 | inclusion | "Age between 18 and 75 years." | age 18 or more | pass | age 29 |
| 4 | inclusion | same | age 75 or less | pass | age 29 |
| 5 | inclusion | "Body mass index (BMI) > 18.0 kg/m2" | lab range: BMI over 18 | pass | 26.1 kg/m2 on 2026-04-14 |
| 39 | exclusion | "Currently suffering from uncontrolled thyroid dysfunction;" | condition present | unknown | term not mapped |
| 45 | exclusion | "Pregnant or breastfeeding women;" | pregnancy present | unknown | not decided for a female patient |

Rollup: **excluded** (3 pass, 1 fail, 3 unknown over 7 rules); 36 of 46 lines need manual review (measured,
`reports/match_summary.csv`). The agent's answer for this pair cites the same line 3 failure and the same unknowns.

> aside positive
> In the demo: "Screen a patient", patient 08917fa9. Show the four result cards, open Excluded and NCT07083336 with
> its first failed criterion (line 3), then a Needs information trial and "What to find out for this patient".

## Part 6: the MCP server
Duration: 0:06

The MCP server is the only door between the AI agent and Eligo's data. The agent cannot open files or run queries; it
can only ask the server, by name, for one of **six read-only tools**. `match_patient` runs the pipeline's own matching
code, so there is **no LLM** in the server and no API key. Every call, including every refused call and every error,
writes **one row to a ledger**.

![The six tools in the MCP Inspector](mcp_inspector.png)

### How one call flows
`src/eligo/mcp_server.py` lists the six tools and passes every call to the gate in `src/eligo/mcp_tools.py`, which
takes the same six steps every time: make a `call_id`; refuse a tool that is not one of the six (`unknown_tool`);
refuse wrong arguments (`invalid_input`); run the tool (which may refuse with `not_found`, `not_extracted`,
`patient_deceased` or `invalid_input`); report a crash as an error, never as a refusal; write one ledger row and return
the result. The data layer (`src/eligo/mcp_data.py`) reads the Parquet and CSV files read-only.

### The six tools

| Tool | You give it | You get back |
|---|---|---|
| `get_trial` | `nct_id` | title, status, phases, sex, age limits, conditions, MeSH terms, number of sites, whether it was extracted |
| `get_criteria` | `nct_id` (+ section, paging) | every criteria line, what extraction did with it, and the trial's coverage counts |
| `get_rules` | `nct_id` | the typed rules, each with the exact words it came from |
| `get_patient_summary` | `patient_id` | short id, age, sex and mapped conditions; nothing else |
| `match_patient` | `patient_id` or a typed-in patient (+ `nct_id`) | per trial: rollup, pass, fail and unknown counts, coverage; per rule: outcome, reason, quote |
| `search_criteria` | `query` (+ section, trials, limit) | criteria lines containing every word of the query |

The tools serve 30 extracted trials, 274 rules and 189 living patients (measured, `reports/eval_cost_latency.md`);
`get_trial` and `get_criteria` work for any trial in the snapshot. `match_patient` gives the same rollup as `match.py`,
checked for all 1,500 patient-trial pairs before the patient expansion (`docs/status.md`).

### The ledger
- One JSON line per call in `outputs/ledger/mcp_ledger.jsonl` (ignored by Git), never edited: `call_id`, time, tool,
  caller, arguments, outcome (ok, refused, error), refusal code, item count, response size, latency, snapshot id.
- No tokens here, because the server calls no model. The agent's own ledger stores its token counts and the
  `call_id`s of the MCP calls it used, so the two ledgers join on `call_id`.
- Evidence on AWS: one "Ask why" in the deployed app gave 4 MCP ledger rows and 1 agent ledger row whose
  `mcp_call_ids` are exactly those 4 (`reports/deploy_smoke_ledger.txt`).

### On AWS
The `mcp` container runs in the same ECS Fargate task as the app and the API, over HTTP on port 8765, with no inbound
rule, so only its own task can reach it. The deployed agent runs the same tools in process inside the API container,
and `docker/entrypoint.sh` copies every new ledger row to CloudWatch Logs (kept 7 days).

**Tests:** 82 tests in seven files (contracts, data, ledger, tools, server, host, client demo), all on the committed
fixture and in CI.

## Part 7: the agent
Duration: 0:06

### The graph (LangGraph, `src/eligo/agent.py`)
1. **guard:** a question asking for a decision ("Is this patient eligible?", "Should I enrol her?") is declined here,
   before any tool or model call.
2. **load_context:** the patient summary; for one trial, the trial and its criteria.
3. **screen:** `match_patient` with per-rule reasons; across all trials, at most 10 shown in detail (setting).
4. **ask_coordinator:** builds "what to collect next" from the unknown rules, by code.
5. **explain:** one LLM call with one forced tool call.
6. **check_citations:** code checks every quote word for word, decision words in the agent's own words, rollup counts
   and claims, and that a multi-trial answer states how many trials it saw without detail.
7. **repair:** at most one more call listing exactly what failed; then **respond**, or a fixed **decline**.

`outcome_summary` and `missing_information` are written by code, never by the model. Off-topic questions are declined
as out of scope.

### Prompt history (a real-data set of 12 questions, measured, `reports/agent_eval.md`)

| Prompt | LLM calls | Passed first time | Input / output tokens | Cost | What changed |
|---|---|---|---|---|---|
| v1 | 10 | 9 | 86,639 / 5,639 | $0.0115 | Baseline; four problems found by reading |
| v2 | 10 | 9 | 90,560 / 5,340 | $0.0117 | Fixed v1's four problems; two new errors found |
| v3 | 11 | 8 (+1 after repair) | 122,335 / 6,021 | $0.0152 | Added the code check on rollup claims |
| v4 | 10 | 9 | 91,303 / 5,118 | $0.0117 | Labs decided (#116), pregnancy passes a man (#145); recorded on 189 patients |

Costs are measured tokens at the published standard price. **v4 overall:** 18 questions (12 real, 6 fixture); 14
passed every check first time, 1 dosing question was declined as out of scope, and 3 eligibility questions were
declined with no model call; 15 LLM calls, 122,013 input and 7,398 output tokens, $0.0159; every citation word for word
(measured, `reports/agent_eval.md`, `reports/agent_eval_v4_fixture.md`). Answers were also read by hand: three known
issues pass the checks (a count error, a vague answer, a garbled one). **Lesson:** passing the checks does not make an
answer right; a person still reads.

### Replay and live
Locally and in CI the agent replays recorded answers with no key. On AWS, since PR #184, it runs live (record mode)
with a key in Secrets Manager under a dedicated workspace with a $20 monthly limit; recorded questions still answer
from the cache at no cost.

> aside positive
> In the demo: in "Ask why", ask "Why was this patient excluded from NCT07083336?" and point at the quoted criteria,
> then ask "Is this patient eligible?" to show the decline.

## Part 8: the API and the coordinator's app
Duration: 0:06

### FastAPI (`src/eligo/api.py`), the single audited writer
Endpoints: `GET /health`; `GET /conditions`; `GET /patients`; `GET /questions`; `POST /screen` (one patient against
every extracted trial, or one); `GET /screen/{id}/why` (the agent); `GET /trials`; `GET /trials/{nct_id}`;
`GET /trials/{nct_id}/criteria`; `GET /trials/{nct_id}/patients`; `POST /trials/{nct_id}/extract` and its `GET` (a new
trial, rules held for review); `GET /evidence`; `POST /decisions`; `GET /decisions`. Inputs are validated (age range,
sex, conditions from a closed list).

**New-trial extraction (#53):** the endpoint extracts a trial's lines live with the same prompt and contract, and
writes the rules to `outputs/ledger/extract/held/<nct_id>.json`, which matching never reads. Clear refusals cover a
trial not in the snapshot, one already extracted, one with no criteria lines, the daily cap (300 calls per UTC day,
setting `api.extract_calls_per_day`) and a model error.

### The Streamlit app (`app/streamlit_app.py`)

| Page | What the coordinator does |
|---|---|
| Screen a patient | Pick one of the 189 synthetic patients or describe a new one; results first, then "What to find out for this patient"; Excluded collapsed with the first failed criterion |
| Patients for a trial | Every patient against one trial; open one patient's full results in Screen a patient |
| Trial criteria | Every criteria line, what Eligo did with it, and the rules it became, in Inclusion and Exclusion tables |
| Look up any trial | Any NCT ID in the snapshot: trial facts, criteria lines, and "Extract rules (held for review)" |
| Review queue | Advance a result to investigator review, or pre-screen exclude it with a required reason; download the pre-screening log as CSV with short patient ids only |
| How results are checked | The pipeline checks behind the numbers, each with its file |

**Design choices from the redesign (#171):** plain-language labels instead of data-field names; one colour per result
(green possible match, amber needs information, red excluded, grey review manually); tables that wrap long criteria
text instead of cutting it; page navigation the app can switch, so "Open in Screen a patient" really opens that
patient and trial; and wording rules kept throughout: never "eligible" or "ineligible", "Synthetic patients only, not
for clinical use" on every page, only short id, age and sex for a patient, and "N rules checked; M lines need manual
review" on every result.

- The app reads no data file; every result comes from the API over HTTP.
- The live app serves the 30-trial sample; the 9,918 trials are batch results (decided on 13 December, to keep the
  recorded agent answers valid).

> aside positive
> In the demo: "Look up any trial" with a pre-chosen trial outside the 30 (few criteria lines), then "Extract rules
> (held for review)". In "Review queue", pre-screen exclude a result with a reason and your name, show it in Recorded
> decisions, and download the CSV.

## Airflow
Duration: 0:04

- **The DAG** `eligo_daily` (`dags/eligo_daily.py`) has one BashOperator per `dvc.yaml` stage, in order, read from
  `dvc.yaml` so the two cannot drift (15 tasks).
- **Parameters:** `data` = fixture (each stage script with `--fixture`) or real (`dvc repro --single-item <stage>`);
  `fail_at` = a stage name to fail on purpose, to show that later tasks never run. The trigger form needs a value in
  `fail_at`; a word that is not a stage name (for example none) runs normally.
- **On the fixture,** stages that run on the real snapshot only are skipped: any `--scope` other than sample
  (extract_wide, extract_chia, crosscheck_wide, match_wide). `reconcile.py` exits with an error on a failed check, so
  every later task becomes upstream_failed.
- **The image** (`docker/airflow.Dockerfile`, Airflow 3.4.0, Python 3.11) holds the pipeline code, the fixture and the
  DAG, but no DVC data, S3 access or API key. `docker/airflow_start.py` writes the admin password from Secrets Manager
  at start-up, then starts Airflow.
- **Deployed** as its own ECS service behind CloudFront, scheduled daily at 00:00 UTC. Two scheduled runs: both
  success, 11 tasks succeeded and 4 skipped each; a manual run with fail_at=reconcile showed every later task
  upstream_failed (measured, `reports/airflow_deploy_runs.txt`). It shows the schedule working; it does not refresh
  the app's data, and run history is kept in SQLite inside the container.
- **Tests:** `tests/test_dag_eligo_daily.py` checks the DAG structure without Airflow, including that every non-sample
  scope stage in `dvc.yaml` is skipped on the fixture.

> aside positive
> In the demo: log in to the deployed Airflow, open eligo_daily, show the grid of a fixture run (green and skipped
> tasks) and the run with fail_at=reconcile (red reconcile, orange upstream_failed).

## Part 9: AWS deployment and CI/CD
Duration: 0:06

Eligo runs on AWS in us-east-2, every resource tagged `Project=eligo`, as two ECS Fargate services behind one load
balancer and two CloudFront addresses (HTTPS).

### What runs where

| Service | Containers | Size | Reached from |
|---|---|---|---|
| `eligo` | app (Streamlit, 8501), api (FastAPI, 8000), mcp (MCP server, 8765) | 1 vCPU, 4 GB (`deploy/ecs-taskdef.json`) | the app's CloudFront address |
| `eligo-airflow` | airflow (UI on 8080) | 1 vCPU, 3 GB (`deploy/ecs-taskdef-airflow.json`) | Airflow's CloudFront address |

- Only the Streamlit app is public. The app calls the API at `http://localhost:8000` inside the task, and no security
  group rule opens 8000 or 8765.
- The two services are separate on purpose: Deploy updates only service `eligo`, so a merge never restarts Airflow.
- Other pieces: load balancer `eligo-alb` (reachable only from CloudFront); ECR repositories for the app, API, MCP and
  Airflow images (last 3 kept); Secrets Manager `eligo/airflow-password` and `eligo/anthropic-api-key`; CloudWatch log
  groups per container (7 days); IAM roles for task execution and the GitHub deploy; the S3 DVC bucket from Part 0.
- Memory measured in the local Compose run: app 52 MiB, API 627 MiB, MCP 947 MiB (`docs/deployment.md`).

### How a merge reaches AWS (`.github/workflows/deploy.yml`)
1. A pull request runs `ci.yml`: the tests on the committed fixture and the CI build of the three images.
2. After the merge, Deploy runs if the merge changed what the images are built from (`src/`, `app/`, `docker/`,
   `prompts/`, `mappings/`, `params.yaml`, `requirements.txt`, `deploy/`, the DVC files and others). Docs-only merges
   do not deploy.
3. Deploy signs in to AWS through **GitHub OIDC**, so no AWS key is stored in GitHub; pulls the data with DVC; builds
   and pushes the three images tagged with the commit; registers a new task definition and updates the service. A run
   took 12 to 24 minutes.
4. If the new task does not become healthy, ECS rolls back to the last working revision by itself.

### Secrets and the live agent
Secrets live only in Secrets Manager and are read by the execution role at task start, by full ARN; the repository and
the images hold no password, key or account number. The live agent's key belongs to a dedicated Anthropic workspace
with a $20 monthly spend limit, and new-trial extraction is capped at 300 calls a day.

### Evidence and cost
- Smoke test: MCP and agent ledger rows read from CloudWatch for a request to the deployed API
  (`reports/deploy_smoke_ledger.txt`).
- Measured AWS cost: 3.9872 USD of usage from 1 to 17 December, covered by credits; largest items VPC 2.0383, S3
  0.9519, EC2-Other 0.8602 (measured, AWS estimate, `reports/aws_cost_measured.md`). Estimate from AWS prices: about
  19 USD per week for the app, about 30 USD with Airflow (`docs/deployment.md`).
- The full guide, rollback and tear-down order: `docs/deployment.md`.

## Evaluation and metrics
Duration: 0:08

### How the evaluation stayed honest
- `docs/evaluation_plan.md` was committed on **15 December 2026 (commit b6f5509), before anyone labelled**: every
  target, sample, metric, owner and date. Labels came later: Preksha and Pranav on 16 December, the reconciled file on
  17 December (git history).
- Targets are never changed after measuring (a miss is written "target missed"); method changes are logged with date
  and reason in the plan's section 14, each decided before the affected result was seen; samples are drawn by md5
  order with the query written in the plan; labellers do not see AI output until their labels are committed; every
  proportion is k of n with a 95% Wilson interval.
- Who did what: Preksha labelled the 120 golden-set lines and judged B3 extended (she did not write the matching code);
  Pranav labelled the 40 overlap lines and judged B1-P after reconciliation; Pradyumna built the sheets, did all the
  scoring and decided term equivalence, and labelled nothing.

### Results

| Id | Question | Target | Result | Met? | Source |
|---|---|---|---|---|---|
| B1 | Recall: does extraction write the rules a correct reading needs? (120 lines) | 0.70 | 17 of 40 = 0.425 (0.285 to 0.578) | **missed** | `reports/eval_golden.md` |
| B1-P | Precision: is each rule exactly right? (78 AI rules) | 0.90 | 48 of 78 = 0.615 (0.504 to 0.716) | **missed** (deviation from README 9.1) | `reports/eval_golden.md` |
| B2 | Do two labellers agree? (40 lines) | kappa 0.70 | 0.726; raw 32 of 40 = 0.800 | met | `reports/eval_golden.md` |
| Crosscheck | Age and sex rules vs the registry | 0.85 | 0.889 (30 trials); 0.822 (wide) | met / **missed** | `reports/agreement.md`, `reports/agreement_wide.md` |
| B3 first | Excluded pairs correct (3 December) | 18 of 20 | 19 of 20 | met | `reports/spot_check_matching.md` |
| B3 extended | Each outcome correct (20 pairs each) | 18 of 20 each | excluded 19 (0.764 to 0.991), needs information 20 (0.839 to 1.000), possible match 19 (0.764 to 0.991) | met | `reports/eval_matching.md` |
| B4 | Exclusions the registry fields would miss: correct? | 18 of 20 | 20 of 20 (0.839 to 1.000) | met | `reports/eval_baseline.md` |
| Chia | Agreement with an external annotated corpus | none | precision 0.899, recall 0.199, rule-line recall 0.800 | report | `reports/eval_chia.md` |
| B5 | Screening time with and without Eligo | none | median 0.8 min vs 0.47 min | indicative | `reports/eval_timing.md` |
| B6 | Cost and latency | none | see below | report | `reports/eval_cost_latency.md` |

### Why B1 and B1-P missed
- **B1-P, the 30 wrong rules grouped from the judge's notes** (`docs/status.md`): 16 would cause a wrong exclusion (an
  "or" inside one inclusion line written as rules that must all hold, 7; AND conjunctions, 3; dropped exceptions, 2;
  conditional or stratified lines, 3; one polarity inversion); 13 are incomplete or stricter than the labelling guide
  (partly out-of-catalog lines not declined whole, 7; BMI encoded as a lab although the guide lists it as out of
  catalog, 4; bundled terms, 2); 1 other.
- **B1 recall:** 19 of the 23 missed gold rules sit on 11 lines the model declined, refused or marked low confidence;
  one line alone holds 6. The conservative design (decline rather than guess) costs recall.
- **B2:** 8 lines disagreed, 7 of them "rules vs decline", so the labellers mostly differed on whether a line is
  encodable, not on its content.

### Per rule vs per outcome
B1-P checks each rule exactly. B3 and B4 check the rollup a coordinator actually sees: 58 of 60 and 20 of 20 correct.
Both are true: a rule can be wrong without changing the outcome (another rule already excludes, or the wrong rule gives
unknown instead of a wrong fail). We did not measure how many wrong rules change an outcome. The two wrong B3 pairs:
NCT07602036 (an "or" inside a line, the same error as on 3 December) and NCT07467460 line 12 (the rule checks the
Alzheimer's diagnosis; the line also needs positive amyloid biomarkers).

### B4 and Chia
- **B4:** of 5,670 pairs, both Eligo and the registry fields exclude 1,454; Eligo alone excludes 1,505 (1,228 after
  leaving out the two inline-cohort trials); the registry alone 417; neither 2,294 (measured,
  `reports/eval_baseline.md`). 20 drawn Eligo-only exclusions were all correct; 12 rely on "not in record counts as
  absent".
- **Chia** (Kury et al., Scientific Data, 2020): 1,000 trials annotated by hand; 10,623 lines aligned with our
  extraction. Precision 1,901 of 2,115 = 0.899 counts whether Eligo wrote the right kind of rule on a line (values not
  compared); recall 1,901 of 9,552 = 0.199 is low because Eligo declines lines outside its 8 types; on lines Eligo
  encoded as rules, recall is 1,901 of 2,375 = 0.800 (measured, `reports/eval_chia.md`).

### B5 and B6
- **B5:** 10 pairs, one reader who knows the system; 5 from the text alone, 5 with the app. Median 0.8 minutes vs
  0.47; 3 of 10 decisions differed, all text-arm "needs information" vs Eligo "excluded" (mostly the "not in record"
  rule). The reader had seen a dry-run listing of rollups, and the Eligo-arm times include finding the trial in the
  app. No target; indicative only.
- **B6** (measured unless labelled, `reports/eval_cost_latency.md`): extraction per call (624 recorded entries) median
  4,012 input and 106 output tokens, latency median 793 ms; batch cost per extracted line about $0.00006 (estimate);
  agent per call (62 calls, prompts v1 to v4) median 7,084.5 input tokens, latency median 2,360.5 ms, cost per answer
  median $0.000987 (estimate); API, local, replay, 20 requests each: `POST /screen` 13.1 ms median,
  `GET /screen/{id}/why` 2,493 ms, `GET /trials/{nct_id}/patients` 197 ms. The /why time in replay is mostly the agent
  rebuilding its data layer per request (known, not fixed).

### Token and cost report

| Item | Amount | Label |
|---|---|---|
| 30-trial extraction | 2,181,530 input / 70,811 output tokens, about $0.25 | measured tokens, estimate cost |
| Wide extraction (batch) | 131,516 requests, about $8.00 | estimate |
| Chia extraction (batch) | 11,652 entries, about $0.70 | estimate |
| Agent v4 recording | 122,013 input / 7,398 output tokens, $0.0159 | measured tokens, cost at published price |
| AWS, 1 to 17 December | 3.9872 USD, covered by credits | measured (AWS estimate) |

Cost controls: record once and replay; the Batches API with prompt caching; routing keeps about 28% of lines away from
the model on the 30 trials (223 of 795); the live key is capped at $20 a month; new-trial extraction is capped at 300
calls a day.

## Impact: how Eligo optimises the work
Duration: 0:05

Eligo does not replace the coordinator; it removes the reading and sorting so the coordinator's time goes to the
patients who might enrol. Below, every claim says whether it is **measured**, **reasoned** from how the system works,
or an **estimate**.

### Measured
- **Screening is effectively instant:** `POST /screen` answers in a median of 13.1 ms, one patient against every
  extracted trial (measured, local, replay, `reports/eval_cost_latency.md`). By hand, every criteria line of every
  trial is read again for every patient.
- **Time per decision (B5):** median 0.8 minutes from the criteria text alone vs 0.47 minutes with Eligo, about 41%
  less per patient-trial pair (`reports/eval_timing.md`). Indicative only: one reader who knows the system, 10 pairs.
- **The outcomes a coordinator sees are right:** 58 of 60 hand-checked outcomes (B3 extended) and 20 of 20 Eligo-only
  exclusions (B4) (`reports/eval_matching.md`, `reports/eval_baseline.md`).

### Reasoned: how the work changes
- **Triage instead of reading everything.** Of the 5,670 patient-trial pairs, 2,959 (52%) come back Excluded with the
  exact failing line quoted (`reports/match_summary.csv`). A coordinator confirms an exclusion by reading one line, not
  the whole criteria text, and spends the effort on the 2,144 pairs (38%) that are a possible match or need
  information.
- **A next step instead of a dead end.** "Needs information" comes with what to collect (for example a recent HbA1c or
  a pregnancy status), so the coordinator knows exactly what to ask the patient or look up in the chart.
- **Read each trial once.** Rules are extracted once per trial and reused for every patient; manual screening repeats
  the reading for every patient.
- **Coverage.** Every patient is checked against every extracted trial, including pairs nobody would have time to
  check by hand.
- **The record comes for free.** Every decision is saved with who, when and why, and exported as a pre-screening log,
  which sites otherwise keep by hand.
- **Errors cost reading, not wrong calls.** When Eligo is unsure it says unknown or declines, so a weak rule sends a
  pair to a person instead of excluding a patient silently (see "Per rule vs per outcome" in the evaluation).

### Estimates
- **Scale of the reading Eligo pre-sorts:** 5,670 pairs at the B5 manual median of 0.8 minutes is about 75.6 hours of
  reading for 189 patients and 30 trials (estimate built on an indicative number).
- **Cost of the automation:** about $0.00006 per extracted criteria line, paid once per trial (estimate,
  `reports/eval_cost_latency.md`); screening patients has no model cost at all, because matching is plain code.
- **Outside support:** TrialGPT (Jin et al., Nature Communications, 2024) reported 42.6% less screening time in a user
  study (publisher-reported). Our 41% points the same way but is not directly comparable: different data, task and
  design.

### Not proven yet
We have not measured time saved with real coordinators and real health records. That study, with several coordinators
and a larger sample, is the next step after prompt v2.

> aside positive
> In the demo: on "Screen a patient", point at the Excluded group (one quoted failing line per trial) and at "What to
> find out for this patient": that is the triage and the next step described here.

## Testing
Duration: 0:03

- **824 tests pass** with no API key (measured, pytest run on 18 December 2026). CI (`.github/workflows/ci.yml`) runs
  them on every pull request and push to main, plus Docker builds of the app, API and MCP images.
- **Unit tests:** one per cleaning rule, refusal code, route and matching case (age, sex, condition, labs: pass, fail,
  unit mismatch, no result), MCP tool and refusal, API endpoint, and each evaluation script on a constructed fixture.
- **Integration tests:** the whole pipeline on 7 committed real trials with no network; the agent through the MCP
  server in replay; `POST /screen` reproducing `reports/match_summary.csv` exactly; an in-memory MCP client listing
  exactly six tools; the Airflow DAG structure; on AWS, the deploy smoke test.

## Challenges and how we solved them
Duration: 0:06

| Challenge | What happened | How we solved it |
|---|---|---|
| Heading variants | The Turkish dotted I, bullets and bold broke section labels; DuckDB and Python lowercase differently | Headings normalised first; the cleaning log verifies every example on real data |
| Page size | The API silently caps pages at 1,000 | Measured, never assumed |
| "Or" inside one line | NCT07602036 line 3 read as a required diagnosis (found by the 3 December check) | Nested "at least one of" lists triaged; the in-line OR documented as a limit and a prompt v2 item |
| Sex rules from pregnancy lines | Would exclude every woman; sex agreement 0.525 | Subgroup-line sex rules are unknown in matching (#145): 4,158 to 21 |
| Too few relevant patients | 50 patients had few of the wide-sample conditions | 139 condition-targeted patients added with Synthea keep modules, the original 50 unchanged |
| Matching changes vs recorded answers | A mapping change merged before the agent re-record turned 12 replay tests red | One re-record (v4) after all matching changes; merges ordered from then on |
| "Nothing counts if it only runs locally" | A local Airflow would not meet the course rule | Airflow packaged as its own image and deployed on ECS Fargate, with deployed runs as evidence |
| Airflow and new stages | extract_chia failed on the fixture (found in review) | The DAG skips any non-sample scope, read from `dvc.yaml` |
| First AWS deploy refused | GitHub's OIDC token carries owner and repository ids | The trust policy accepts both forms, main only (#166) |
| Secrets by name | ECS read a bare secret name as an SSM parameter | Secrets passed by full ARN; an early check in `deploy.yml` |
| A docs merge reverted lines | A docs PR started from older copies of the README and status | Restored (#183); always pull main before editing the README or `docs/status.md` |
| Line endings | `cleaning_log.csv` in CRLF would make `dvc repro` rerun on a fresh clone | Written with LF, like the other stage CSVs |
| Windows | `csv.field_size_limit(sys.maxsize)` overflowed where C long is 32-bit | Capped at 2**31 - 1; path checks built with `Path` |
| UI wording | Columns copied from data fields; long text cut off | Plain labels, one colour per result, wrapping tables, pages the app can switch |

## Limits and future work
Duration: 0:03

**Limits**
- Synthetic patients only; "not in record" counts as absent, which would not hold for real records.
- Inline cohorts (NCT05651919, NCT07702890, NCT07911007) and an "or" inside one line are not handled.
- Medications and procedures are always unknown; labs have no unit conversion and no sex-specific thresholds.
- Prompt v1 only: rule precision 0.615 and recall 0.425 against the golden set.
- The live app serves the 30-trial sample; the 9,918 trials are batch results.
- The deployed Airflow runs the fixture, not the full snapshot; Snowflake is a one-time load.
- The agent's wording uses internal labels; cross-patient questions are not routed to the trial view.

**Future work**
1. Prompt v2: OR groups, decline partial lines whole, detect inline cohorts, decide on BMI.
2. OR-group support in matching.
3. Load the wide rules into the live app, with patients generated per disease area, and search or paging in the UI.
4. Medication and procedure matching (RxNorm).
5. Build the agent's data layer once per process (the /why latency).
6. Open a trial directly from the screening results (from B5).

## Related work
Duration: 0:03

| Question | Eligo | TrialGPT (Jin et al., Nature Communications 15:9074, 2024) | Criteria2Query (Yuan et al., JAMIA 26(4):294-305, 2019) |
|---|---|---|---|
| Output | Typed rules per line, then pass, fail or unknown per rule | Criterion-level eligibility predictions, then trial-level ranking scores | An executable OMOP CDM cohort query |
| Does the model decide eligibility? | No: code matches, a coordinator decides | Yes, criterion by criterion | No LLM (a hybrid machine-learning and rule pipeline) |
| Data | ClinicalTrials.gov snapshot; 30 and 9,918 trials; 189 Synthea patients | Three cohorts of 183 synthetic patients, over 75,000 trial annotations | Clinical trial eligibility criteria |
| Reported results | See "Evaluation and metrics" | 87.3% criterion-level accuracy on 1,015 expert-checked pairs; 42.6% less screening time in a user study (publisher-reported) | F1 0.795 entity recognition, 0.805 relation extraction (publisher-reported) |
| Human in the loop | Uncertain rules, every mapping, every decision | Not stated in the parts we read | Version 2.0 (Fang et al., JAMIA, 2022) added user correction |

Eligo is closer to Criteria2Query (structure the criteria into something checkable) than to TrialGPT (the model judges
eligibility). The numbers are not directly comparable: different data, tasks and metrics.

## Project management and reproducing it
Duration: 0:03

**Project management:** a GitHub Project board ([Eligo Delivery Roadmap](https://github.com/orgs/BigDataIA-Fall-26-Team-1/projects/2)); every task an issue, every pull request linked with
"Closes #n"; work split by Part, one branch per Part, pull requests reviewed by someone who did not write the code
where possible.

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

**Run the MCP server locally:** `python src/eligo/mcp_server.py --check` lists the six tools; `--transport http`
serves them on `http://127.0.0.1:8765/mcp`.

## Team, attestation and AI use
Duration: 0:02

| Member | Parts and responsibilities |
|---|---|
| Preksha | Parts 0 to 2 (acquisition, reconciliation, flatten, audits, cleaning log); Part 8 (FastAPI extraction endpoint and the app redesign); Snowflake load; Airflow DAG and image; wide-sample batch extraction; patient expansion; B1 golden-set labels; B3 extended; report editor; Codelab |
| Pradyumna | Part 4 (extraction, contract, crosscheck, sex and pregnancy fixes); Part 5 (matching, lab matching); Part 7 (agent, prompts v1 to v4); Part 10 (evaluation plan, scoring, B4, B5, B6, Chia); reviews; live agent configuration; report sections; final video |
| Pranav | Part 3 (ontology, mapping, Chroma); Part 6 (MCP server); Part 9 (AWS deployment, CI/CD, OIDC, Airflow on AWS, cost); B1 overlap labels and B1-P judging; report sections for Parts 3, 6 and 9 |

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE
STUDENT HANDBOOK

- Preksha: 33.3%
- Pradyumna: 33.3%
- Pranav: 33.3%

**AI usage disclosure.** Claude (Anthropic), through claude.ai and Claude Code, was used to draft code, tests, mapping
suggestions, documentation, report sections and this Codelab, and to review designs; the team reviewed, ran and
verified everything submitted. Every condition mapping row was suggested and then approved by a person. The golden-set
labels and the hand checks (B3, B4, B1-P) were done by people, blind to AI output where the plan requires. Claude Haiku
5.5 is also a component of the system: it proposes rules from criteria text behind a validation contract and explains
results, and it never decides eligibility.

**References:** ClinicalTrials.gov API v2; Synthea; Anthropic Claude documentation; DVC; DuckDB; Apache Parquet;
Pydantic; Apache Airflow; Snowflake; FastAPI; Streamlit; LangGraph; Model Context Protocol; Chroma; MeSH; SNOMED CT;
UMLS; Amazon Web Services documentation (S3, ECR, ECS Fargate, CloudFront, Secrets Manager, CloudWatch); GitHub Actions.
Kury F. et al., Chia, a large annotated corpus of clinical trial eligibility criteria, Scientific Data, 2020. Jin Q. et
al., Matching patients to clinical trials with large language models, Nature Communications 15:9074, 2024. Yuan C. et
al., Criteria2Query: a natural language interface to clinical databases for cohort definition, JAMIA 26(4):294-305,
2019. Fang Y. et al., Combining human and machine intelligence for clinical trial eligibility querying, JAMIA
29(7):1161-1171, 2022.

**Detailed sources in the repo:** `docs/report_part3.md`, `report_part4.md`, `report_part5.md`, `report_part6.md`,
`report_part7.md`, `report_part9.md`, `report_part10.md`, `report_related_work.md`, `docs/deployment.md`,
`docs/evaluation_plan.md`, `docs/status.md`, `docs/cleaning_log.md`.
