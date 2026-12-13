# Eligo: project context

The single source of truth for why Eligo is built the way it is. Where this file and the repo disagree, the repo
wins. Every number is labelled: **measured** (with the file it comes from), **publisher-reported**, **estimate** or
**target**. Anything not confirmed from a repo file is marked **unconfirmed**.

## 1. Problem, user and pitch

**Problem.** A clinical trial accepts only patients who meet its eligibility criteria (age range, diagnosis, lab
values, recent treatments). Sponsors write these criteria as free text. A clinical research coordinator reads that
text by hand for every patient and every trial, so most possible matches are never checked.

**User.** A clinical research coordinator at a hospital. Patients and trial sponsors benefit indirectly; we make no
numeric claim about either.

**Pitch.** Eligo turns each trial's free-text eligibility criteria into validated, coded rules once, matches
patients against them with plain SQL, and explains every match by quoting the exact criterion. A human makes every
decision.

## 2. Mandatory course rules

From the Canvas assignment text (released 20 November 2026) and what the team recorded from class:

- Every project must include a data engineering component, agentic components, a deployed cloud-native
  architecture and a user-facing application (Canvas 2.2).
- The volume must be stated in GB or TB with a justification of why it counts as big data (Canvas 5.1).
- Both structured and unstructured data must be used (class; Canvas 5.8 mentions unstructured data cleaning).
- The README is the proposal, with all 12 Canvas sections, a Codelab, a video of at most 10 minutes, code, diagrams,
  proof-of-concept notebooks, a team table totalling 100% and the exact attestation.
- Prototyping must show real ingestion, cleaning and audit checks (row counts, missing values, duplicates, schema
  checks) (Canvas 5.8).
- Guardrails with Pydantic or JSON Schema, human approval points and fallbacks (Canvas 5.6); golden sets, unit and
  integration tests, GitHub Actions CI and accuracy, latency, cost and throughput metrics (Canvas 5.7); a token and
  cost report (Canvas 10).
- The professor treats the proposal as a contract: deliver what is promised, mark stretch goals as stretch.
- The professor's emphasis: a genuine problem, a vast dataset, and above all validation and reconciliation.
- The TA asks in every code review whether the deployed application is dynamic: new data through the UI, live.
- The project must be reproducible to the standard of the earlier case studies (`dvc pull && dvc repro` on a fresh
  clone), with no one needing to create AWS accounts or users to get access.

## 3. Data sources and measured facts

| Fact | Value | Label and source |
|---|---|---|
| Snapshot id | 20261201T0531Z | measured, `reports/manifest.json` |
| Studies downloaded | 613,955 | measured, `reports/manifest.json` |
| Unique NCT IDs, duplicates, missing IDs | 613,955 / 0 / 0 | measured, `reports/manifest.json` |
| API `totalCount` at download time | 613,955 | measured, `reports/manifest.json` |
| Stats endpoint `totalStudies` at download time | 613,955 | measured, `reports/manifest.json` |
| Pages downloaded | 614 | measured, `reports/manifest.json` |
| Bytes on disk | 10,640,562,479 | measured, `reports/manifest.json` |
| Maximum page size | 1,000 (a request for 1,001 returns 1,000) | measured, `data/sample/ctgov_pagesize_1000_2026-11-30.json` and `..._1001_...` |
| Reconcile checks passed | 7 of 7 | measured, `reports/reconcile.json` |
| Rows: trials / conditions / mesh / criteria_lines / sites | 613,955 / 1,107,012 / 4,443,827 / 12,088,069 / 3,570,426 | measured, `reports/flatten_stats.json` |
| Lossless-split failures | 0 | measured, `reports/flatten_stats.json` |
| Audit checks passed | 25 of 25 | measured, `reports/audit_flatten.json` |
| Trials with no criteria text | 1,081 | measured, `reports/audit_flatten.json` |
| Trials with no upper age limit | 288,064 | measured, `reports/audit_flatten.json` |
| Trials with criteria but no inclusion/exclusion heading | 18,622 | measured, `reports/audit_flatten.json` |
| Heading coverage | 0.969615 | measured, `reports/metrics.json` |
| Recruiting trials | 64,893 | measured, `reports/audit_flatten.json` |
| Trials with a MeSH condition tag | 483,482 | measured, `reports/audit_flatten.json` |
| Fixture | 7 trials, 87,930 bytes | measured, `tests/fixtures/reports/manifest.json` |
| Registry size on 25 November 2026 | 613,563 | measured, but the file (`ctgov_stats_size_2026-11-25.json`) is not in the repo: **unconfirmed** in repo terms |

Ontology sources (Part 3, branch `part-3-ontology`): UMLS 2026AB with SNOMED CT (US, 2026-09-01) and MeSH (2027),
used locally only; a slice of 1,670 concepts and 3,090 "is a" links (`reports/ontology_audit.md`). Synthea
synthetic patients (Part 5): 64 records, 50 living (`data/patients`).

## 4. Structured vs unstructured data

- **Structured:** trial fields from the API (status, phase, sex, `minimumAge`, `maximumAge`, `healthyVolunteers`,
  `stdAges`, MeSH condition tags, sites), and later Synthea patient tables and ontology codes.
- **Unstructured:** the free-text eligibility criteria, flattened into one row per line in `criteria_lines`.
- **Why both:** the rules that decide eligibility live only in the free text, so the text must be read. The
  structured fields are the independent truth that checks what the LLM extracts from the text (age, sex, MeSH tags).
  Neither alone can do the job.

## 5. Architecture and data flow

The pipeline in `dvc.yaml` is the source of truth for what is built.

```
acquire -> reconcile -> flatten -> audit -> cleaning_log -> metrics
```

| Component | Status |
|---|---|
| `acquire` (API paging, retries, resume, hashed manifest) | built |
| `reconcile` (counts vs two independent source counts, file hashes) | built |
| `flatten` (five Parquet tables, lossless split, cleaning rules) | built |
| `audit` (schema, row counts, nulls, duplicates, orphans, sections, EDA) | built |
| `cleaning_log` (rules, verified examples, rows affected) | built |
| `metrics` (`reports/metrics.json` for `dvc metrics show`) | built |
| Committed fixture and tests (`--fixture`, 14 tests) | built |
| CI (GitHub Actions, `pytest -q` on every PR) | built |
| Ontology: MeSH, SNOMED CT, UMLS crosswalk, ancestors table, vector index | built on `part-3-ontology` (`reports/ontology_audit.md`) |
| Rule extraction with Pydantic contract and quote check | planned |
| Crosscheck against structured fields and MeSH tags | planned |
| Coverage and triage | planned |
| Synthea patients and matching SQL | planned |
| MCP server (read-only, closed catalog, ledger) | built (Part 6) |
| LangGraph agent | planned |
| FastAPI and Streamlit app with dynamic inputs | planned |
| Cloud deployment on AWS | planned |

## 6. Decisions made

| Decision | Alternatives considered | Why | What would change it |
|---|---|---|---|
| Clinical trial pre-screening as the project | Drug-shortage early warning, supply-chain reconciliation, hospital prices, patents, grants, others | Real data on both sides, measured volume, no overlap with past class projects | n/a (made) |
| Parquet + DuckDB for the prototype | Snowflake from the start | Works locally with no account setup; DuckDB is parallel | Snowflake access confirmed and the final architecture needs it |
| No Spark or EMR for flatten | PySpark on EMR Serverless | Flatten runs on one laptop in about two minutes (between 98.9 s and 123.5 s across our runs; committed value in `reports/flatten_stats.json`, measured) | A later stage (for example patients x rules) measures too slow on one machine |
| Airflow for the daily refresh | GitHub Actions schedule, cron | Named in Canvas 5.2; same stage scripts as DVC | Cost of MWAA vs EC2 (unconfirmed, not priced yet) |
| One `params.yaml` with `data.use_fixture` and a `--fixture` flag | A second params file, an environment variable | Matches the CS2B parameter design | n/a (made) |
| `acquire` as a `dvc.yaml` stage, recorded with `dvc commit` | Keeping raw data under `dvc add` outside the pipeline | Matches CS2B Part 5; `dvc repro` skips acquire because `dvc.lock` matches | n/a (made) |
| One project IAM user (`eligo-dvc`) for the DVC remote | Per-person users, a separate read-only grader user | Matches the one-user-per-project pattern; no one creates users later | Course staff require separate read-only access |
| AWS as the main cloud | GCP | Team decision; S3 already in use | n/a (made) |
| Criteria lines keep `raw_text` and `clean_text` | Cleaning in place | Lossless check runs on raw; extraction and quote check use clean | n/a (made) |

## 7. Scope

**Committed (18 December):** the built pipeline above; ontology for one disease area; rule extraction with
validation; crosscheck; coverage and triage; Synthea patients; matching SQL with hierarchy; MCP server; LangGraph
agent; FastAPI and Streamlit app with dynamic inputs (any trial by NCT ID, any patient by form); AWS deployment; CI;
golden-set evaluation; token and cost report.

**Stretch:** LOINC lab rules and RxNorm medication classes; more disease areas; change tracking across trial
versions; Claude Desktop demo through the MCP server.

**Out of scope:** real patient data; automatic eligibility decisions; clinical use.

## 8. Validation plan

**Reconciliation chain (each hand-off balances or explains its gap):**
- Source to raw: downloaded count vs `totalCount` and the stats endpoint, captured together (built, `reports/reconcile.json`).
- Raw to flat: every trial exactly once (built, `reports/audit_flatten.json`).
- Text to lines: lines join back to the original text (built, lossless check).
- Words to codes, lines to rules, rules to matches, matches to screen (planned).

**Independent checks:** API structured age, sex and healthy-volunteer fields vs extracted rules; MeSH tags vs rule
condition codes; a hand-checked crosswalk sample; a spot check of about 20 trials against the ClinicalTrials.gov web
page (target).

**Human gates:** low-confidence rules, crosscheck conflicts, declined lines, every crosswalk mapping used, every
patient-trial decision.

**Golden set:** rules labelled by the team for a sample of trials in the chosen disease area; size **unconfirmed**
(not decided).

**External answer keys to check (unconfirmed, nothing downloaded):** the Chia corpus (annotated eligibility
criteria) and the TREC Clinical Trials track (patient-to-trial retrieval). Check licences and fit before use.

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Rule extraction is inaccurate | Pydantic contract, quote check, crosscheck, review queue, golden set |
| UMLS licence delayed | MeSH-only hierarchy and a hand-checked mapping table for the disease area (not needed: UMLS used from 12 December 2026) |
| Volume challenged as not big enough | Measured 10,640,562,479 bytes (`reports/manifest.json`); record count, nesting, daily change |
| Criteria for non-patients matched against patients | `section_qualifier` keeps caregiver, donor and healthy-volunteer headings visible to later stages |
| Cohort-specific criteria (for example NCT05367635) | Separate triage category until designed |
| LLM cost | Extract once per criteria hash, replay cache, batch API if available |
| Licensed UMLS or SNOMED files leak | Never in Git or the shared DVC bucket |
| Re-running acquire by mistake | Documented: never `dvc repro -f acquire` unless agreed |

## 10. Open decisions

- Final delivery 18 or 19 December (Canvas header vs section 6.2).
- Whether every Canvas 5.2 layer is mandatory.
- Disease area for the must-have.
- LLM provider and model ids; budget ceiling.
- Where Airflow runs (MWAA or one EC2 instance).
- Snowflake access and its per-row limit vs the largest record.
- On-demand rules: provisional (labelled) or blocked until review.
- Golden-set size; review confidence threshold.
- Whether synthetic patient data is acceptable to the professor.
- How licensed UMLS content is stored and shared: decided, local only in `data/vocab/`, never in Git or DVC.
- Where team notes (this file, `status.md`, `lessons.md`, `CLAUDE.md`) live.

## 11. Timeline

- **4 December 2026, 4:00 p.m. ET:** proposal (README), Codelab, video, prototype and live demo. Prototype target:
  the built pipeline plus sample rule extraction, crosscheck, small matching and a demo page.
- **15 December 2026:** code freeze (target, following the professor's Tuesday example).
- **18 December 2026:** final submission and live demo (19 December per Canvas 6.2; confirm with the TA).

## 12. Decision history

From merged PR titles (PR numbers and dates: **unconfirmed**, check GitHub):
1. Part 0: repo setup and DVC remote.
2. Part 1: acquisition and reconciliation.
3. Part 2: transformation, audit and cleaning log.
4. Reproducibility: dvc.yaml pipeline, fixture, CI.
5. Pipeline to CS2B standard: one params.yaml, acquire in dvc.yaml, project DVC user, metrics.
6. README reproduction section and .env.example.

## Outdated or unconfirmed

The team design documents differ from the repo in these places; the repo is right:
- They describe four tables; the repo has five (`trials`, `conditions`, `mesh`, `criteria_lines`, `sites`).
- They describe ten stages; `dvc.yaml` has six.
- They plan EMR for flatten; flatten runs on one machine.
- They mention `params_fixture.yaml`; it was removed in favour of `data.use_fixture` and `--fixture`.
- They describe a read-only grader user; the repo uses one project user.

Unconfirmed: PR numbers and merge dates; who owns Tracks B and C; the committed flatten run time (read
`reports/flatten_stats.json`).
