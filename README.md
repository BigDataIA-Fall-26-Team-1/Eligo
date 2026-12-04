# Eligo: Clinical Trial Pre-Screening from Free-Text Eligibility Criteria

DAMG 7245 Big Data and Intelligent Analytics, Fall 2026. Team: Preksha, Pradyumna, Pranav.

> The project proposal (Canvas sections 1–12), the Codelab and the video link will be added above this section.

## Reproducing the data pipeline

The pipeline downloads every study from the ClinicalTrials.gov API v2, reconciles the download against the
API's own counts, flattens the nested JSON into five Parquet tables, audits them, and writes a cleaning log.

```
acquire → reconcile → flatten → audit → cleaning_log → metrics
```

Every stage is defined in `dvc.yaml`; every setting is in `params.yaml`. The snapshot used in our reports is
`20261201T0531Z` (see `reports/manifest.json`).

## Architecture

![Eligo system architecture](docs/diagrams/architecture.png)

The final architecture for 18 December. Solid arrows and "(built)" components run today as stages of
`dvc repro` or in CI; dashed arrows and "(planned)" components are committed for the final submission.
The diagram is generated from `docs/diagrams/architecture.py`, so it is kept in step with `dvc.yaml`.

### Requirements

- Python 3.11, Git
- Free disk space: at least twice the snapshot size of 10,640,562,479 bytes (`reports/manifest.json`),
  because DVC keeps a cache copy of the data

### Path A: reproduce our exact numbers (needs the project data key)

1. Clone and set up the environment:

   ```
   git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
   cd eligo
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Configure access to the DVC remote (S3 bucket `eligo-dvc`, region `us-east-2`). Ask the team for the
   project data key, then:

   ```
   aws configure --profile eligo
   dvc remote modify --local storage profile eligo
   ```

3. Restore the snapshot and rebuild everything:

   ```
   dvc pull
   dvc repro
   dvc metrics show
   ```

   `dvc repro` skips `acquire` (the pulled snapshot matches `dvc.lock`) and rebuilds every report from it.
   A second `dvc repro` reports "Data and pipelines are up to date."

### Path B: run without AWS (the committed fixture)

`tests/fixtures/` holds 7 real trials from the snapshot, one for each cleaning-log example. The whole pipeline
runs on them with no network and no AWS:

```
git clone https://github.com/BigDataIA-Fall-26-Team-1/eligo.git
cd eligo
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Any stage can also be run on the fixture by hand, for example `python src/eligo/flatten.py --fixture`.
GitHub Actions runs `pytest -q` on every pull request (`.github/workflows/ci.yml`).

### Taking a new snapshot

The registry changes daily, so a new download gives different numbers. To take one deliberately:

```
dvc unfreeze acquire
dvc repro -f acquire
dvc repro
dvc freeze acquire
```

The acquire stage is frozen, so `dvc repro` never re-downloads by accident. These commands unfreeze it, take a new
snapshot (replacing data/raw and reports/manifest.json), rerun every later stage, and freeze it again.

### Where the evidence is

| File | What it shows |
|---|---|
| `reports/manifest.json` | Snapshot id, pages, studies, bytes and SHA-256 of every downloaded file |
| `reports/reconcile.json` | Download vs the API's `totalCount` and the stats endpoint; per-file hash check |
| `reports/flatten_stats.json` | Rows per table, lossless-split result, run time |
| `reports/audit_flatten.md` | Schema, row-count, duplicate, null, orphan and section checks; exploratory profile |
| `reports/cleaning_log.csv`, `docs/cleaning_log.md` | Each cleaning rule, a verified real example, rows affected, its test |
| `reports/metrics.json` | Key counts for `dvc metrics show` |

## Team and attestation

| Member | Contribution |
|---|---|
| Preksha | 33% |
| Pradyumna | 33% |
| Pranav | 33% |

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE STUDENT HANDBOOK.

Contributions total 100%.

WE ATTEST THAT WE HAVEN'T USED ANY OTHER STUDENTS' WORK IN OUR ASSIGNMENT AND ABIDE BY THE POLICIES LISTED IN THE STUDENT HANDBOOK.

## Use of generative AI

Claude (Anthropic) was used to help write and test code, draft documentation and the Codelab, and review designs.
The team reviewed, ran and verified everything submitted, and can explain every file. Claude Haiku 5.5 is also a
component of the system: it proposes rules from criteria text, behind a validation contract, and never decides
eligibility.
