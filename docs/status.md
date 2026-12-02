# Eligo status

One living file, updated in every PR that changes what is built, decided or blocked. No dated copies.
All numbers are measured unless labelled otherwise.

## 1. Last updated

2 December 2026. Latest merged PR: "README reproduction section and .env.example" (PR number: **unconfirmed**,
check GitHub).

## 2. Built

| Component | PR | Key measured numbers |
|---|---|---|
| Repo setup, DVC remote (S3 `eligo-dvc`, us-east-2) | Part 0: repo setup and DVC remote | n/a |
| `acquire` | Part 1: acquisition and reconciliation | 613,955 studies, 614 pages, 10,640,562,479 bytes (`reports/manifest.json`) |
| `reconcile` | Part 1 | 7 of 7 checks pass (`reports/reconcile.json`) |
| `flatten` | Part 2: transformation, audit and cleaning log | 5 tables; 12,088,069 criteria lines; 0 lossless failures (`reports/flatten_stats.json`) |
| `audit` | Part 2 | 25 of 25 checks pass (`reports/audit_flatten.json`) |
| `cleaning_log` | Part 2 | 8 rules, each with a verified example (`reports/cleaning_log.csv`) |
| `dvc.yaml` pipeline, committed fixture, CI | Reproducibility: dvc.yaml pipeline, fixture, CI | fixture of 7 trials, 87,930 bytes (`tests/fixtures/reports/manifest.json`) |
| One `params.yaml`, acquire as a stage, `metrics` | Pipeline to CS2B standard | heading coverage 0.969615 (`reports/metrics.json`); 14 tests pass (from the PR description; rerun `pytest -q`) |
| README reproduction section, `.env.example` | README reproduction section and .env.example | n/a |
| Rule contract (`src/eligo/contract.py`), Part 4 step 1 | not yet merged | 7 contract tests on real fixture lines; 21 tests pass in total (`pytest -q`, run 2 December 2026) |

Rule contract decisions:
- Output per line: `{"rules": [...], "decline": null}` or `{"rules": [], "decline": {...}}`.
- Closed field catalog: `age`, `sex`, `condition_present`, `condition_absent`, `pregnancy`, `lab_range`,
  `medication_absent_within` and `procedure_absent_within`. Operators: `gte lte gt lt eq present absent`, with no
  `between` (a range becomes two rules).
- Five refusal codes: `unknown_field`, `bad_unit`, `span_not_found`, `both_rule_and_decline`, `malformed`.
- `confidence` (0 to 1) is required on every rule; the review threshold is not set yet.
- Known limit: `lab_range` requires a unit but does not yet check it against a list.

## 3. In progress

| Who | What |
|---|---|
| **unconfirmed** | Part 4 sample rule extraction and crosscheck |
| **unconfirmed** | Part 5 Synthea patients and matching |
| **unconfirmed** | Part 11 README proposal, Codelab, video |

## 4. Next

1. Choose the disease area from the recruiting trials (64,893 in `reports/audit_flatten.json`).
2. Part 4: prompt v1, record and replay. (The Pydantic rule contract and its quote check against `clean_text`
   are built; they still need to be wired into extraction.)
3. Part 4: crosscheck against `min_age_years`, `max_age_years`, `max_age_unbounded` and `sex`.
4. Part 5: Synthea patients at a fixed seed; matching SQL with three test patients (pass, fail, unknown).
5. Part 8 lite: demo page; Part 11: README proposal sections, Codelab, video, by 4 December.

## 5. Blockers

- UMLS licence requested 1 December 2026; approval not yet received (blocks Part 3 ontology only, not the prototype).
- LLM provider not chosen (blocks Part 4 recording).

## 6. Open decisions

| Decision | Options | Recommendation | Owner | Due |
|---|---|---|---|---|
| Final delivery date | 18 or 19 December | Plan for 18 | | |
| Disease area | from recruiting trials | | | before Part 4 |
| LLM provider | Gemini, Claude | | | before Part 4 |
| Spark/EMR | keep out, or add for a slow stage | Keep out: flatten runs in about two minutes on one machine (`reports/flatten_stats.json`) | | |
| Airflow location | MWAA, one EC2 instance | Price both first | | |
| On-demand rules | provisional or blocked until review | | | |
| Where team notes live | in repo `docs/`, or outside the repo | | | |

## 7. Not started

Ontology (MeSH, SNOMED CT, UMLS crosswalk), rule extraction, crosscheck, coverage and triage, patients, matching,
MCP server, agent, API, app, cloud deployment.
