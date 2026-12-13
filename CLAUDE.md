# CLAUDE.md: operating manual for Claude Code in the Eligo repo

## What Eligo is

Eligo pre-screens patients for clinical trials. It downloads every study from the ClinicalTrials.gov API v2,
reconciles the download against the API's own counts, flattens the nested JSON into five Parquet tables, audits
them, and will turn each trial's free-text eligibility criteria into validated, coded rules that SQL matches against
synthetic patients. A clinical research coordinator reviews every result. DAMG 7245, Fall 2026, team of three.

## Current phase

- **Built (on main):** `acquire`, `reconcile`, `flatten`, `audit`, `cleaning_log`, `metrics` in `dvc.yaml`; the
  committed fixture and tests; CI; README reproduction section.
- **In scope now:** the 4 December prototype: rule extraction on a sample, crosscheck, small Synthea matching, a demo
  page, and the README proposal (written by the team, not by Claude).
- **Not now:** agent, API, cloud deployment.
- **Part 6 MCP server:** merged into `main` (PR #20; see the README section "Running the MCP server").
- **Part 3 ontology:** built on branch `part-3-ontology` (see `docs/status.md` and `reports/ontology_audit.md`).
  Licensed UMLS files and everything built from them stay local in `data/vocab/`.
- Check `docs/status.md` for the latest state before starting work.

## Hard rules

- Never run `git commit`, `git push`, or any history-changing git command (rebase, reset, amend, force push).
  A person commits with GitHub Desktop.
- No AI co-author lines or AI attribution trailers in commits, PRs or files.
- Never commit data. Data lives in DVC and the S3 remote `eligo-dvc` (us-east-2). `.env`, AWS keys and API keys
  never go in Git.
- Never run `dvc repro -f acquire`, and never run `src/eligo/acquire.py` without `--fixture` or `--help`, unless the
  user explicitly asks. It re-downloads about 10.6 GB and changes every number in `reports/`.
- Licensed UMLS or SNOMED CT files never go in Git or the shared DVC bucket. The licence is personal and forbids
  redistribution.
- Label every number as measured (with its source file), publisher-reported, estimate or target.
- Never invent a number, column, file or result. Read data facts from `reports/` or `data/` outputs.
- No em dashes in any file you write.
- Do not write proposal text for the README. The team writes the 12 Canvas sections in their own words.
- When a pull request changes what is built, decided or blocked, update `docs/status.md` in the same PR.

## Environment and setup

```
python3.11 -m venv .venv
source .venv/bin/activate          # on a Mac with conda, run `conda deactivate` first
pip install -r requirements.txt
aws configure --profile eligo      # project key from the team; region us-east-2; output json
dvc remote modify --local storage profile eligo
dvc pull data/flat                 # the five tables only; plain `dvc pull` also fetches 10.6 GB of raw data
pytest -q
```

## Repo layout

```
params.yaml                 every setting; data.use_fixture switches to the fixture
dvc.yaml, dvc.lock          the pipeline and the exact hashes of every input and output
src/eligo/config.py         load_params() and parse_args(), shared by every script
src/eligo/acquire.py        download with retries and resume; writes reports/manifest.json
src/eligo/reconcile.py      seven checks; writes reports/reconcile.json
src/eligo/flatten.py        five Parquet tables; writes reports/flatten_stats.json
src/eligo/audit_flatten.py  DuckDB checks and EDA; writes reports/audit_flatten.json and .md
src/eligo/cleaning_log.py   rules with verified examples; writes reports/cleaning_log.csv and docs/cleaning_log.md
src/eligo/metrics.py        writes reports/metrics.json
src/eligo/make_fixture.py   rebuilds the 7-trial fixture from the real snapshot
tests/                      test_flatten.py (unit), test_pipeline_fixture.py (whole pipeline on the fixture)
tests/fixtures/             raw/FIXTURE (committed fixture), reports/manifest.json (committed), out/ (ignored)
data/                       raw, flat, sample (DVC only, never Git)
reports/                    every measured result (in Git)
docs/                       cleaning_log.md, project_context.md, status.md, lessons.md
.github/workflows/ci.yml    pytest -q on every PR and push to main
```

## Running

```
dvc repro                    # rebuilds every stage whose inputs changed; acquire is skipped while dvc.lock matches
dvc repro                    # a second run must say "Data and pipelines are up to date."
dvc metrics show             # key counts from reports/metrics.json
pytest -q                    # 14 tests, including the whole pipeline on the fixture
python src/eligo/flatten.py --fixture    # any stage on the 7-trial fixture, no AWS, no network
```

The no-AWS path is `pytest -q` on a fresh clone. The fixture holds 7 real trials, one per cleaning-log example.

## Key data facts (snapshot 20261201T0531Z)

| Fact | Value | Source |
|---|---|---|
| Studies downloaded | 613,955 | `reports/manifest.json` |
| Bytes on disk | 10,640,562,479 | `reports/manifest.json` |
| Reconcile checks | 7 of 7 pass | `reports/reconcile.json` |
| Rows: trials / conditions / mesh / criteria_lines / sites | 613,955 / 1,107,012 / 4,443,827 / 12,088,069 / 3,570,426 | `reports/flatten_stats.json` |
| Audit checks | 25 of 25 pass | `reports/audit_flatten.json` |
| Trials with criteria but no heading | 18,622 | `reports/audit_flatten.json` |
| Recruiting trials | 64,893 | `reports/audit_flatten.json` |
| Cleaning rules with verified examples | 8 of 8 | `reports/cleaning_log.csv` |

All are measured. Re-read the files if anything has changed since this was written.

## Design principles

- The LLM never decides eligibility. It only turns criteria text into typed rules, and those rules are validated.
- SQL does the matching: pass, fail or unknown per rule. Missing patient data is `unknown`, never a guess.
- Humans approve uncertain rules, crosscheck conflicts and every patient-trial decision.
- `raw_text` is the source of truth; `clean_text` is what extraction reads and what quotes are checked against.
- Every hand-off reconciles or explains its gap. Honest coverage beats forced coverage.
- Lines under caregiver, donor or healthy-volunteer headings (`section_qualifier`) are not patient criteria.
