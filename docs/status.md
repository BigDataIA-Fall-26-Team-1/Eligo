# Eligo status

One living file, updated in every PR that changes what is built, decided or blocked. No dated copies.
All numbers are measured unless labelled otherwise.

## 1. Last updated

17 December 2026 (Preksha), Part 10 B3 extended on branch `part-10-golden-labels` (#173, closes #63):
- `src/eligo/eval_matching.py` draws 20 pairs each for excluded, possible_needs_info and possible_match with the
  selection query of `docs/evaluation_plan.md` section 8, on `reports/match_summary.csv` as of def0f8ee4 (same match
  files as 9b7f814 in section 14 item 5: 189 living patients, lab matching, #142 mapping), and writes
  `reports/eval_matching.md` with every rule, its outcome and reason, and the full criteria line per pair.
- Hand-checked by Preksha (a pair with several failing rules counts only if every failing rule is right, item 5):
  excluded 19 of 20, possible_needs_info 20 of 20, possible_match 19 of 20 correct, each with a 95% Wilson interval
  in the report; target at least 18 of 20 per outcome: met for all three. Each "no" is explained in its note.
- `tests/test_eval_matching.py`: 5 tests on a made-up repo.

17 December 2026 (Preksha), two small fixes:
- #61 on branch `part-2-snowflake`: the cleaning-log text for `population_qualifier_kept` now says what its count
  covers (criterion lines under any heading qualifier except key, main, general and none_declared, 247,111 lines,
  unchanged). `reports/cleaning_log.csv` is now written with LF line endings, so `dvc.lock` hashes the bytes a fresh
  clone checks out. `dvc repro -s cleaning_log` and `-s metrics` updated `dvc.lock`.
- Branch `part-5-synthea-population`: `csv.field_size_limit` in `src/eligo/synthea_expand.py` is capped at 2**31 - 1,
  so `tests/test_synthea_expand.py` imports on Windows (C long is 32-bit there).
17 December 2026 (Pradyumna), Part 10 on branch `part-10-eval`: B1 recall 0.425 and B1-P precision 0.615 scored,
both target missed, with the wrong rules grouped by cause; B5 timed (median 0.8 minutes text arm, 0.47 Eligo arm,
indicative only); B6 cost and latency measured (`reports/eval_cost_latency.md`). See the Part 10 rows under "Built".
18 December 2026 (Pranav), Part 9 cloud deployment (branch `part-9-docs`):
- Deploy on merge: `.github/workflows/deploy.yml` with OIDC, no stored AWS keys (#165, rehearsed on 17 December
  with `103f0d0`, #85); the trust policy accepts GitHub's id-form token subject (#166); a paths filter so only
  changes to what the images are built from deploy (#168). 14 Deploy runs on `main`, all green; run 12 (#174) was
  cancelled because a newer merge replaced it while it waited.
- Airflow on AWS (#172): ECS service `eligo-airflow` (1 vCPU, 3 GB, image `eligo-airflow:def0f8e`) behind
  `eligo-alb` port 8080 and CloudFront https://d322e0pu7zufwh.cloudfront.net/ (password in Secrets Manager,
  `eligo/airflow-password`). Two scheduled `eligo_daily` runs on the fixture, both success, 11 tasks success and
  4 skipped each (`reports/airflow_deploy_runs.txt`). It shows the pipeline on a schedule; it does not refresh the
  data the app shows.
- `docs/deployment.md` (#177): what runs on AWS, request flow, CI and deploy, rollback, prices and estimate,
  tear-down. The public address serves only the Streamlit app; the API and the MCP server run in the same Fargate
  task and are reachable only from it.
- Measured AWS cost (`reports/aws_cost_measured.md`): 3.9872 USD of usage from 1 to 17 December before credits,
  all covered by credits; 17 December most likely incomplete.
- Live agent mode (branch `part-9-agent-live`): the deployed API runs the agent live (`ELIGO_AGENT_MODE=record`)
  with `ANTHROPIC_API_KEY` from the Secrets Manager secret `eligo/anthropic-api-key` (workspace "eligo-deploy", $20
  monthly limit as set by Preksha; "Look up any trial" at most 300 LLM calls per UTC day, `api.extract_calls_per_day`)
  until grading ends; local runs and CI stay in replay with no key. A Snowflake login in Secrets Manager is not
  needed: nothing deployed reads Snowflake (#58, #59).

17 December 2026 (Pranav), Part 3 reports refreshed for 189 living patients and lab matching (branch
`part-3-refresh`, reports and the diff script only; matching, the mapping and the patients unchanged):
- `src/eligo/ontology_match_diff.py` passes the same labs as `match.py` to both runs, so its "after" counts equal
  `reports/match_summary.csv` again, and counts unknowns from unmapped terms on condition rules only (a lab rule can
  also say "lab item '...' not mapped").
- 30-trial sample, 189 patients: 945 of 32,508 rule outcomes changed by the ontology, all from unknown; 41 pairs
  possible_needs_info to excluded; unknowns from unmapped condition terms 6,615 to 5,670 (see "Part 3 results").
- `reports/ontology_audit.md` refreshed. `pytest -q --ignore=tests/test_synthea_expand.py` on Windows: 793 passed,
  1 skipped (`tests/test_synthea_expand.py` cannot be imported on Windows: `csv.field_size_limit(sys.maxsize)` in
  `src/eligo/synthea_expand.py` overflows there; it passes on Linux and in CI).

17 December 2026 (Preksha), Part 8 app redesign on branch `part-8-api` (`app/streamlit_app.py`, `app/view.py`,
`app/api_client.py`, `tests/test_app.py`; no API change):
- Six pages with navigation the app can switch: Screen a patient, Patients for a trial, Trial criteria, Look up any
  trial (new), Review queue, How results are checked. "Open in Screen a patient" now opens that patient and trial.
- Plain-language labels and column names; one colour per result; long-text tables wrap instead of cutting text;
  the warning "Synthetic patients only, not for clinical use" on every page.
- Look up any trial: any NCT ID in the snapshot, trial facts with a snapshot notice, criteria lines, and "Extract
  rules (held for review)" through `POST /trials/{nct_id}/extract` (#53); held rules are never used in matching.
- Review queue: "Advance to investigator review" or "Pre-screen exclude" (stored as confirm or reject), a reason
  required to exclude and saved at the start of the note, and a CSV pre-screening log with short patient ids only.
- Screen a patient: Excluded trials collapsed with the first failed criterion; the agent mode shown above "Ask why".

17 December 2026 (Pradyumna), agent re-record (Part 7, Next item 2) on branch `part-5-lab-matching`:
- Recorded once with prompt v4, `claude-haiku-5-5`, the same 18 questions as v3 (`python src/eligo/agent_eval.py
  --record --fixture`, then `--record`). Measured from `reports/agent_eval.md` and `reports/agent_eval_v4_fixture.md`:
  15 LLM calls, no repair, 122,013 input and 7,398 output tokens, $0.0159 at the standard price (real set 10 calls,
  91,303 / 5,118, $0.0117; fixture 5 calls, 30,710 / 2,280, $0.0042). Estimate before recording: $0.0164 without
  repairs. Routes: 14 passed first time, 1 dosing question declined as out of scope, 3 eligibility questions declined
  with no LLM call. Every citation is word for word.
- The recording reads this branch's data: lab matching (#116), the sex and pregnancy fixes (#145), the #142 mapping
  rows (merged as #156 before the re-record) and 189 living Synthea patients (203 records: the 50 original
  unchanged plus 139 condition-targeted, `reports/patient_expansion.json`).
- `tests/test_agent_replay.py`: 12 passed, twice, with no key (`env -u ANTHROPIC_API_KEY`).
- Answers read by hand against match_patient (see "Part 7 results, v4" below): lab and pregnancy statements match
  the per-rule results; one count error (F03) and two vague manual-review sentences (R08, R10). The fixture changes
  (F01, F02, F05) come from the #142 dementia mapping, not from the prompt.
- `src/eligo/ontology_match_diff.py` docstring: its "after" counts match without labs, so they differ from
  `reports/match_summary.csv` on lab_range rules. (Fixed 17 December in the Part 3 refresh: both runs now pass labs.)

16 December 2026 (Pranav), Part 3 wide-sample mapping rows (#142) on branch `part-3-wide-mapping`:
- `mappings/conditions_v2.csv` 19 to 112 rows: 93 rows for 92 wide-sample condition terms, Chroma candidates with
  a code suggested by Claude, each approved by Preksha ("dialysis" dropped); expanded to 293 patient-code rows. New
  guard: history of myocardial infarction 399211009 is never mapped or expanded (as prediabetes 714628002).
- 30-trial sample: no change (`dvc repro -s match` rewrote the three match CSVs byte for byte). Wide sample
  (`dvc repro -s match_wide`): mapped condition terms 15 to 107 of 4,252 (condition rules 415 to 2,172 of 9,214);
  unknown rule outcomes 965,954 to 878,104, of which "term not mapped" 439,950 to 352,100; excluded 85,033 to
  97,019, possible_match 83,838 to 88,724.
- Fixture: NCT00052104 line 3 "dementia" is now mapped (2 fixture pairs move), so the agent replay fixture set
  also needs the scheduled re-record (Next, item 2); `tests/test_pipeline_fixture.py` has the new counts.
- `src/eligo/ontology_match_diff.py` loads rules as `match.py` does (line text, after #145) and reports unknowns
  from unmapped condition terms (30-trial sample: 1,750 to 1,500, now also in `reports/ontology_audit.md`).
- `pytest -q` (16 December 2026, with the DVC data): 703 passed, 1 skipped, 12 errors, all in
  `tests/test_agent_replay.py` before the re-record.

16 December 2026 (Pradyumna), Part 10 segments 1 and 2 on branch `part-10-scoring`: `src/eligo/eval_golden.py`
scores B1, B1-P and B2 as fixed in `docs/evaluation_plan.md` sections 4, 4a and 5. B2 (Cohen's kappa, raw agreement,
rule-level agreement and the 6 x 6 confusion table) runs on the two labellers' files before reconciliation; without
`reports/golden_labels.csv` the report marks B1 as waiting. All of it is built and tested on a constructed fixture
only (`tests/fixtures/golden/`). **No real scoring has run yet**: the label files are not committed, and on the real
repo the script stops with "labels not committed yet". Every number in `tests/fixtures/golden/out/eval_golden.md` is
from the constructed fixture, not measured on real labels.
15 December 2026 (Pradyumna), #145 extended, on branch `part-5-sex-pregnancy-fix` (not merged):
- **Fix 1:** in `src/eligo/match.py`, a sex rule whose whole criteria line matches the subgroup keyword list is
  unknown.
- **Fix 2:** a pregnancy rule passes a male patient when he satisfies it (inclusion absent, exclusion present). The
  two directions that would fail him stay unknown: AI-assisted first pass, spot check by Pradyumna pending (see
  `reports/pregnancy_fail_directions.md`), 58 of the 133 such rules on the wide sample were encoded wrong.
- Both samples were rerun with `dvc repro -s match` and `-s match_wide`; the before and after numbers are below.
- The real agent replay (R06 to R09) needs the scheduled re-record. See the Part 5 row and "Next".

15 December 2026 (Pradyumna), Part 10: `docs/evaluation_plan.md` fixes every evaluation target, sample, owner and
date before anyone labels. The B1 and B1-P labelling sheets are built by `src/eligo/golden_sheet.py`. The two sex
reports are now built by `src/eligo/sex_disagreement.py` (outputs byte-identical to the earlier one-off script). The
matching freeze on Wednesday 16 December at noon is #145 only. See the Part 10 row under "In progress" and "Next".

15 December 2026 (Pradyumna): Part 4 close-out on branch `part-4-closeout`. The `extract` and `extract_wide` DVC
stages now depend on `prompts/extract_v1.md` only (outputs byte-identical); two new wide-sample reports (results
per disease area, and why sex agreement is 0.525) and a hand-check sheet; extraction stays on prompt v1. See "Part 4
wide sample results" and "Wide sample decisions" below.

14 December 2026 (Preksha): the Part 4 wide sample runs end to end. 9,918 trials go through extract,
crosscheck and match as the DVC stages `extract_wide`, `crosscheck_wide` and `match_wide` (PR #132, merged); see
"Part 4 wide sample results" below.

13 December 2026. Part 7 (agent): phases 2, 3 and 4 merged (PR #133, PR #134, PR #135); phase 5 (prompt v2, the
four v1 problems fixed in code or prompt, re-recorded, replay tests, README "Asking the agent") and v3 (the rollup
check and prompt v3, which fix the two v2 errors, re-recorded) on branch `part-7-agent`; some v3 answers still have
smaller errors (see "Part 7 results, v3"). Merged: Part 3 (ontology, PR #99), the wide sample (PR #98),
the batch recording (PR #132) and Part 6 (MCP server, PR #20).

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
| Rule contract (`src/eligo/contract.py`), Part 4 step 1 | PR #7 (merged) | 9 contract tests on real fixture lines |
| Prompt v1 (`prompts/extract_v1.md`) and record/replay client (`src/eligo/llm_client.py`), Part 4 step 2 | PR #7 (merged) | 13 client tests with a fake API, no network; 82 fixture responses recorded (`outputs/cache/`, commit d3d7100); cache writes are atomic (temp file, then a no-overwrite hard link) |
| `extract` stage (`src/eligo/extract.py`), Part 4 steps 3 and 4 | PR #7 (merged) | fixture replay: 150 lines in, 150 accounted for; not_a_criterion 57, rule 11, decline 56 (out_of_catalog 18, ambiguous 18, administrative 11, subjective 8, not_patient_criterion 1), inclusion_disjunction 12, non_patient_population 7, cohort_specific 3, schema_refused:both_rule_and_decline 3, none_declared 1, not_recorded 0; 70 lines reach the LLM; 18 rules written; 282,354 input and 8,798 output tokens across the cache entries used (`tests/fixtures/reports/extract_stats.json`, regenerate with `python src/eligo/extract.py --fixture`); in the fixture pipeline test with not_recorded == 0 and an identical rules.parquet hash across two runs; 37 extract tests |
| `crosscheck` stage (`src/eligo/crosscheck.py`), Part 4 step 5 | PR #7 (merged) | fixture: 7 trials x 3 fields = 21 rows; age_min agree 2, boundary 1, disagree 1, structured_only 3; age_max agree 1, both_unrestricted 3, structured_only 3; sex both_unrestricted 7; agreement rate 3/5 = 0.600 over rows where the LLM produced a rule (`tests/fixtures/reports/agreement.md`, regenerate with `python src/eligo/crosscheck.py --fixture`); 22 crosscheck tests |
| `sample` stage (`src/eligo/sample.py`), disease-area sample | PR #7 (merged) | real snapshot: 720 recruiting trials with MeSH condition term "Diabetes Mellitus, Type 2", 30 selected by md5(nct_id) (`reports/sample.json`); recorded and replayed: see "Part 4 results on the real sample" below; 5 sample tests; 105 tests pass in total (`pytest -q`, run 2 December 2026) |
| Acquire stage frozen; .gitattributes (LF) | Freeze acquire stage; .gitattributes enforces LF line endings | n/a |

| Synthea patients (`data/patients`, DVC) and `match` stage (`src/eligo/match.py`), Part 5 prototype | PR #8 (merged) | Now 203 patient records, 189 living (the 50 original unchanged plus 139 condition-targeted, `reports/patient_expansion.json`; 30 trials x 189 = 5,670 patient-trial rows in `reports/match_summary.csv`, measured 17 December 2026). At PR #8: 64 patient records, 50 living; 30 trials; 1,500 patient-trial rows; 8,600 rule outcomes (`reports/match_summary.csv`, `reports/match_results.csv`); 35 match tests; 142 tests pass in total (`pytest -q`, run 3 December 2026) |
| MCP server (`src/eligo/mcp_server.py`, with `mcp_contracts.py`, `mcp_data.py`, `mcp_ledger.py`, `mcp_tools.py`, `mcp_client_demo.py`), Part 6 | PR #20 (merged) | six read-only tools; five refusal codes plus `error`; one ledger row per call (`outputs/ledger/mcp_ledger.jsonl`, ignored by Git); real data: 30 extracted trials, 274 rules, 64 patient records loaded (`--check`); demo client over stdio and HTTP: 9 of 9 calls found in the ledger; `match_patient` gives the same rollups as `tests/fixtures/reports/match_summary.csv`; 79 new tests, 230 tests pass in total (`pytest -q`, run 10 December 2026) |
| Agent (Part 7): `agent.py` (LangGraph graph, `explain()`, CLI), `agent_contracts.py`, `agent_checks.py`, `agent_tools.py` (MCP clients), `agent_llm.py` (record/replay), `agent_eval.py` (question set, estimate, report), `prompts/agent_v1.md` and `prompts/agent_v2.md` (baselines) and `prompts/agent_v3.md` (current) | phases 2 to 4: PR #133, PR #134, PR #135; phase 5 (v2): PR #136; v3: PR #137; Part 7 closed: PR #138 (all merged) | v1: 15 questions recorded, 16 API calls, $0.016 measured, four problems found; v2: the same questions, 15 API calls, $0.016 measured, 14 of 15 LLM answers passed every check first time, two answers still wrong when read by hand (see "Part 7 results, v2"); v3: the same questions, 16 API calls, $0.019 measured, both v2 errors fixed, smaller errors left (see "Part 7 results, v3"); 47 cache entries in `outputs/cache_agent/` (16 v1, 15 v2, 16 v3); 150 agent tests including 12 replay tests, no API call; 503 tests pass (`pytest -q` with no API key, run 13 December 2026) |
| Wide sample (`src/eligo/sample_wide.py`, stage `sample_wide`), Part 4 scaling | PR #98 (merged) | 9,918 trials: 8,659 from 23 MeSH areas (600 per area by md5(nct_id)) plus 1,259 top-up, one trial per uncovered condition; conditions covered 4,180 of 4,180 (`reports/sample_wide.json`) |
| Batch recording (`src/eligo/batch_record.py`: plan, submit --max-usd, status, collect), Part 4 scaling | PR #132 (merged) | 20 trial requests plus 131,496 round 1 requests, all succeeded, 0 errored, expired or canceled; estimated 0.0015 + 8.0024 USD (`reports/batch_spend.json`); cache `outputs/cache_wide` in DVC, 132,059 files, 160,478,088 bytes (`outputs/cache_wide.dvc`) |
| Part 4 close-out reports: `src/eligo/area_results.py` (`reports/area_results_wide.csv` and `.md`), `src/eligo/sex_disagreement.py` (`reports/sex_disagreement_wide.md`, `reports/sex_disagreement_check.md`) | branch `part-4-closeout` | 24 areas plus a Type 2 diabetes comparison row; every area reconciles with `in_final_sample`; totals equal `reports/agreement_wide.md` and `reports/match_summary_wide.csv`; 327 sex disagreements in 4 causes; 3 area tests and 4 sex tests on constructed input; 578 tests pass (`pytest -q` with no API key, run 15 December 2026). `sex_disagreement.py` keeps an existing check sheet unchanged when any "who is right" or "note" cell is filled (it prints why and still writes `sex_disagreement_wide.md`), so the #146 hand judgments survive a rerun |
| Part 10 sheets: `src/eligo/golden_sheet.py` (`reports/golden_sheet.csv`, `reports/golden_precision_sheet.csv`); plan `docs/evaluation_plan.md` | branch `part-4-closeout` | B1: 120 lines from 106 trials, 40 marked as the B2 overlap, no AI output; B1-P: 60 lines, 78 rule-category AI rules (`reports/golden_precision_sheet.csv`); 5 tests, one checks the plan quotes both queries word for word |
| Part 10 scoring: `src/eligo/eval_golden.py` (B1, B1-P and B2; writes `reports/eval_golden.md` and `reports/golden_equivalence_pending.csv`) | branch `part-10-scoring` | Not run on real labels: no real scoring has run yet, and the fixture report's numbers are constructed, not measured. B2 is built and tested on the fixture only. 66 tests on the constructed fixture `tests/fixtures/golden/` (parsing, every validation error, every equivalence rule, one-to-one pairing, declines both ways, the overlap gold standard, Wilson interval, the missing-label message, B1-P met and missed; B2: kappa on a hand example, perfect agreement, the undefined case, invalid rows left out and counted, B2 text-term decisions, the run before reconciliation) |
| Part 10 Chia comparison: `src/eligo/eval_chia.py` (plan section 6; writes `reports/eval_chia.md`; reads the git-ignored Chia download in `data/external/chia/without_scope`, no LLM call) | branch `part-10-scoring` | Run on the real Chia download with the recorded chia sample (the section 6 fallback; on the wide sample 0 lines aligned): 10,623 aligned lines (measured, `reports/eval_chia.md`). Main result, all aligned lines, pooled over 8 fields: precision 1,901 of 2,115 = 0.899 (95% Wilson 0.885 to 0.911), recall 1,901 of 9,552 = 0.199 (0.191 to 0.207). Plus a breakdown table, no target, on the 2,015 aligned lines Eligo encoded as rules: precision is the same (every Eligo rule is on a rule line), recall 1,901 of 2,375 = 0.800 (0.784 to 0.816). 18 tests on the constructed brat fixture `tests/fixtures/chia/` |
| Part 10 Chia fallback scope: `src/eligo/sample_chia.py` (`reports/sample_chia.json`), `extract.py --scope chia`, `batch_record.py --scope chia` (`outputs/cache_chia`, `outputs/batches_chia`), `eval_chia.py` picks the chia sample once its rules exist | branch `part-10-scoring` | Built and recorded. Batch run (scope chia, `reports/batch_spend.json`, measured): 11,652 entries written, 0 errored, 0 expired, 0 canceled; 0.7045 USD (estimate at `batch.price_per_mtok`; the Anthropic Console bill is the authority). Extraction (`reports/extract_stats_chia.json`, measured): 18,734 lines in, all accounted for; 2,507 in the rule category; 4,992 rules written. `reports/sample_chia.json`: 999 of 1,000 Chia trials in the snapshot, 18,734 criteria lines, 10,623 Chia lines align exactly in 952 trials (measured). `batch_record.py plan --scope chia`, before recording: 11,652 requests to submit, 615 answers copied from existing caches, 2.72 USD with no prompt-cache hits (estimate). The `extract_chia` DVC stage is added with the recorded cache. `extract` and `extract_wide` were replayed after the change: every output md5 in `dvc.lock` is unchanged |
| Part 10 B4, registry-only baseline (#123): `src/eligo/eval_baseline.py` (plan section 9; writes `reports/eval_baseline.md`, `reports/eval_baseline.json` and the hand-check sheet `reports/eval_baseline_check.md`; no LLM call) | branch `part-10-eval` | Counts measured 17 December 2026 on the current `reports/match_summary.csv` (5,670 pairs, 189 living patients x 30 trials; inputs decided 17 December 2026 before judging, the plan named the frozen file; `docs/evaluation_plan.md` section 14, item 5): both exclude 1,454; Eligo-only 1,505 (1,228 after leaving out the two inline-cohort trials); registry-only 417, none with an Eligo rule for the field the registry excludes on; neither 2,294. The plan's original input (`git show 77c2b80:reports/match_summary.csv`, 1,500 pairs, 50 patients): both 352, Eligo-only 330 (256), registry-only 101, reported with no sample. Result: 20 of 20 Eligo-only exclusions correct, 1.000 (95% Wilson interval 0.839 to 1.000), target at least 18 of 20 met (measured, `reports/eval_baseline_check.md`, judged by Pradyumna on 17 December 2026; a pair with several failing rules counts as correct only if every failing rule is right). Limits: 12 of the 20 pairs fail on a condition missing from the record, which counts as a real fail only because Synthea records are complete for the conditions they model; with real health records it would be unknown. The draw held only simple lines (one condition or one threshold) and no OR inside a single line, the error class found on 3 December, so the result covers typical lines; the interval's lower bound shows the remaining uncertainty. 12 tests on the constructed fixture `tests/fixtures/baseline/` |
| Part 10 B1 and B1-P scored (#122): `src/eligo/eval_golden.py` with the equivalence decisions in `reports/golden_equivalence.csv` (writes `reports/eval_golden.md`; no LLM call) | branch `part-10-eval` | **B1 recall:** 17 of 40 gold rules = 0.425 (95% Wilson interval 0.285 to 0.578), target at least 0.70: **target missed**. **B1-P precision:** 48 of 78 AI rules = 0.615 (95% Wilson interval 0.504 to 0.716), target at least 0.90: **target missed** (measured, `reports/eval_golden.md`; B1-P judged by Pranav). Targets unchanged (plan rule 1). README section 9.1 promised field-level precision at least 0.90 (target): this result is a deviation from the proposal. **The 30 wrong B1-P rules, grouped from the judge notes in `reports/golden_precision_sheet.csv` (a breakdown, no target; grouping by Pradyumna):** would cause a wrong exclusion 16: OR inside an inclusion line 7 (P058 to P062, P067, P068), AND conjunction 3 (P034, P077, P078), dropped exception 2 (P051, P064), conditional or stratified line 3 (P001 to P003), polarity inversion 1 (P065). Incomplete or stricter than the labelling guide 13: partly out-of-catalog line not declined whole 7 (P006, P021, P035, P042, P055, P071, P072), BMI 4 (P029, P030, P050, P054; the labelling guide lists BMI as out of catalog, while extraction prompt v1 does not mention it, the AI encoded it as lab_range, and `mappings/labs_v1.csv` maps it to LOINC 39156-5), bundled terms 2 (P041, P076). Other 1: P004 drops "active" and the HCV lab criteria (equivalence decided no). **B1 recall misses:** 19 of the 23 missed gold rules sit on 11 lines the AI declined (14 rules: out_of_catalog 10, ambiguous 4), refused (3, schema_refused both_rule_and_decline) or marked low_confidence (2); the other 4 are on 2 lines where the AI wrote rules (G090, G107). One line, G096 (6 gold rules, declined out_of_catalog), holds 6 of the 23 (measured, `src/eligo/eval_golden.py` scoring, 17 December 2026) |
| Part 10 B5, timed screening (#124): `src/eligo/eval_timing.py` (plan section 11, with section 14 item 6; writes the sheet `reports/eval_timing_sheet.md`, and `reports/eval_timing.md` once every row has minutes and a decision; no LLM call) | branch `part-10-eval` | Sample drawn 17 December 2026 from the current `reports/match_summary.csv` (measured): 5,670 rows, 567 removed with rollup no_rules, pool 5,103. Filters (`md5('b5:' || patient_id || nct_id)` order, not in B3 or B4): the 3 December list removes 20 of 20, the B3 extended draw (the plan's B3 query on the same file, 60 pairs) removes 60, the B4 pairs of `reports/eval_baseline_check.md` remove 20; the three do not overlap. 5,003 eligible, 10 drawn: pairs 1 to 5 text arm (patient age, sex, mapped conditions, recent labs and the trial's full criteria text, no Eligo output), pairs 6 to 10 Eligo arm (the same plus the app's Screen a patient view). One Eligo-arm pair is on the inline-cohort trial NCT07702890, which B5 does not leave out; 2 trials are in both arms. A filled sheet is kept unchanged on rerun. **Result** (measured, `reports/eval_timing.md`, timed by Pradyumna on 17 December 2026): median 0.8 minutes per pair in the text arm (0.75, 0.8, 0.4, 1, 1.03) and 0.47 minutes in the Eligo arm (0.82, 0.88, 0.47, 0.3, 0.27); 3 of 10 decisions differ from Eligo's rollup, all in the text arm (pairs 1, 4 and 5: "needs information" against Eligo "excluded"). No target: indicative only, one reader who knows the system, 10 pairs, different pairs per arm. The reader had seen a dry-run listing of Eligo's rollups for the drawn pairs before timing, and the Eligo-arm times include finding the trial in the app (pair 6: "most of the time went to finding the trial in the list"). 11 tests on the constructed fixture `tests/fixtures/timing/` |
| Part 10 B6, token cost and latency (#125): `src/eligo/eval_cost_latency.py` (plan section 11; writes `reports/eval_cost_latency.md` and `.json`; no LLM call) | branch `part-10-eval` | Run 17 December 2026; no target. **Extraction, interactive cache** (measured, `outputs/cache`, 624 entries; the plan's 625 counted the `.gitkeep`): input tokens median 4,012, 90th percentile 4,060.7; output 106 / 200; latency_ms 793 / 1,215 (max 349,770; 4 entries over 10 s; latency_ms includes SDK retries). **Batch cost per line** (estimate, `reports/batch_spend.json`; the Anthropic Console bill is the authority; batch entries have no latency): wide run 1 (20 lines) $0.000075, wide run 2 (131,496 lines) $0.000061, chia (11,652 lines) $0.000060. **Agent** (`outputs/cache_agent`, 62 calls, 60 answers, 2 repair calls, prompts v1 to v4, real and fixture sets): per call input tokens median 7,084.5, 90th percentile 14,103.8, output 495.5 / 752.8, latency_ms 2,360.5 / 3,118.9 (measured); cost per answer $0.000987 / $0.001822, total $0.0672 (estimate at the standard price, publisher-reported); v4 alone: 15 answers, $0.000959 / $0.001483 per answer. **API** (measured, local, replay, not AWS; uvicorn on 127.0.0.1, 20 requests each, timed at the client; 13th Gen Intel Core i7-1360P, 16 logical CPUs, 7.6 GiB RAM, Ubuntu 26.04.1 LTS on WSL2, Python 3.11.18): POST /screen (one patient, 30 trials) median 13.1 ms, 90th percentile 14.3, max 19.7; GET /screen/{screen_id}/why (recorded question R03) 2,493 / 2,861 / 4,231; GET /trials/NCT07083336/patients (189 patients) 197 / 234 / 284. In replay, /why makes no LLM call: most of its time goes to rebuilding the agent's in-process data layer (`EligoData`, re-reading the lab file) on every request (one-off cProfile). 7 tests on the constructed fixture `tests/fixtures/cost/` (the API part on the pipeline fixture) |
| Part 5 lab matching (#116): `match.py` decides `lab_range` rules from `mappings/labs_v1.csv` (23 hand-made rows: item to LOINC and the unit Synthea records, plus listed spellings of the same unit, never a conversion; HbA1c 4548-4, BMI 39156-5, body weight 29463-7, hemoglobin 718-7, hematocrit 4544-3, triglyceride 2571-8) and `data/patients/csv/observations.csv`; params `patients.lab_mapping` and `patients.lab_max_age_days: 365` (a choice, not tuned). Live paths screen with labs too: `mcp_data.EligoData` loads them once, so the API, MCP server, app and agent match exactly like `match.py`; a typed-in patient has no results, so their lab rules are unknown | branch `part-5-lab-matching` | Measured from `reports/match_results*.csv` and `match_summary*.csv`, before and after. 30-trial sample: lab results 2,650 unknown before; after, pass 984, fail 271, unknown 1,395 (item not mapped 600, no result 384, older than 365 days 261, rule unit differs 150); rollups excluded 682 to 750, possible_match 107 to 126, possible_needs_info 561 to 474, no_rules 150 unchanged (68 pairs needs_info to excluded, 19 needs_info to possible_match, no other move). Wide sample: lab results 313,700 unknown before; after, pass 38,430, fail 5,828, unknown 269,442 (item not mapped 233,500, older than 365 days 20,071, rule unit differs 10,750, no result 5,121); rollups excluded 85,033 to 87,999, possible_match 83,838 to 86,456, possible_needs_info 225,579 to 219,995, no_rules 101,450 unchanged (2,966 needs_info to excluded, 2,618 needs_info to possible_match, no other move). No same-timestamp conflict and no result recorded in another unit occurred. Every non-lab result row is unchanged in both samples. `reports/area_results_wide` regenerated (rollup columns only); `sex_disagreement_wide.md` unchanged. The API and `EligoData` reproduce `reports/match_results.csv` and `match_summary.csv` for all 50 living patients. Known limit: no subgroup check for labs, so a sex-split threshold (for example "weight not less than 50 kg for male and 45 kg for female") applies to everyone; 51 of the wide sample's decided lab rules come from lines that name a sex, most of them "male and female participants". 16 tests (`tests/test_match_labs.py`) |
| API and app (Part 8): `src/eligo/api.py` (FastAPI) and the Streamlit app calling it | PR #144 (merged 15 December 2026) | n/a |
| `--scope wide` in extract, crosscheck and match; stages `extract_wide`, `crosscheck_wide`, `match_wide`, Part 4 scaling | PR #132 (merged) | 218,361 lines, balanced, 46,785 rules (`reports/extract_stats_wide.json`); agreement 8,275/10,069 = 0.822 (`reports/agreement_wide.md`); 1,582,050 rule outcomes, 495,900 rollups (`dvc.lock`, match_wide); diabetes-sample outputs byte-identical after the change; 353 tests pass (`pytest -q`, run 13 December 2026) |
| Ontology (Part 3): `synthea_codes.py`, `ontology.py`, `ancestors.py`, `ontology_audit.py`, `candidates.py`, `mapping_review.py`, `expand_mapping.py`, `ontology_match_diff.py`, `ontology_rdf.py`, `crosswalk_sample.py`; matching through `patients.match_mapping` | PR #99 (merged) | slice 1,670 concepts and 3,090 links; 24,468 ancestor pairs, SPARQL agrees; 56 expanded patient codes (293 after the wide rows, #142); 250 rule outcomes changed, type 2 diabetes terms 0 (see "Part 3 results" below); 349 tests pass (`pytest -q`, run 12 December 2026) |

Part 4 is complete: built, recorded and run on the real 30-trial Type 2 diabetes sample.

Part 4 wide sample results (snapshot 20261201T0531Z, prompt v1, `claude-haiku-5-5`; sample PR #98, the rest PR #132):
- Why: a demo of one disease area does not show the method generalises, so the wide sample covers every top-level
  MeSH disease area. Sample: 23 areas, 600 trials per area by `md5(nct_id)`, plus one trial per condition not yet
  covered: 9,918 trials, conditions covered 4,180 of 4,180 (`reports/sample_wide.json`, areas in
  `reports/sample_wide_areas.csv`).
- Recording (`reports/batch_spend.json`): Message Batches API through `src/eligo/batch_record.py`. Trial run 20
  requests, round 1 131,496 requests, all succeeded. Tokens in round 1: input 33,278,586, output 15,422,014, cache
  read 496,525,120, cache write 3,776 (one prompt cache write, every other request read it). Cost: estimated 0.0015
  + 8.0024 USD at `batch.price_per_mtok`; the Anthropic Console bill had not updated on 13 December 2026, to confirm.
- Cache (`outputs/cache_wide`, DVC): 132,059 files, 160,478,088 bytes. 131,516 batch entries (13 December) and 543
  recorded one at a time (2 December, most likely the diabetes-sample calls reused for shared lines). All use the
  same model, prompt (sha256 ec38426db8a0...) and schema (sha256 5bc22bfd63ce...).
- Coverage (`reports/extract_stats_wide.json`): 218,361 lines in, 218,361 accounted for (balanced), not_recorded 0.
  - not_a_criterion 64,978; rule 23,802; low_confidence 9,287; declines 101,913 (out_of_catalog 41,391,
    subjective 21,256, ambiguous 18,385, administrative 17,329, not_patient_criterion 3,552).
  - schema_refused 7,750 (both_rule_and_decline 6,212, malformed 872, bad_unit 474, span_not_found 192).
  - triaged before the LLM: no_section_heading 4,847, cohort_specific 4,205, inclusion_disjunction 964,
    non_patient_population 602, none_declared 13.
  - 46,785 rules written (`data/rules_wide/20261201T0531Z/rules.parquet`, DVC); 31,641 of them from `rule` lines, in
    7,889 trials.
  - both_rule_and_decline is 6,212 of 218,361 lines (2.8%), against 37 of 795 (4.7%) on the 30-trial sample.
  - Tokens in this file (input 35,469,330, output 15,495,098) count every cache entry used, the 543 earlier ones
    likely included; use `reports/batch_spend.json` for the round 1 cost.
- Crosscheck (`reports/agreement_wide.md`): agreement 8,275/10,069 = 0.822 over rows where the LLM produced a rule
  (age_min 5,463/6,397 = 0.854, age_max 2,450/2,983 = 0.821, sex 362/689 = 0.525); 30-trial sample 32/36 = 0.889.
  - Against the target of at least 0.85 (target, README section 9.1): met on the 30-trial sample (32/36 = 0.889,
    measured, `reports/agreement.md`), missed on the wide sample (8,275/10,069 = 0.822, measured,
    `reports/agreement_wide.md`).
  - Sex (362/689 = 0.525, measured) is the main cause: 246 of the 327 sex disagreements are subgroup lines (measured,
    `reports/sex_disagreement_wide.md`).
  - Age alone (age_min and age_max combined) is 7,913/9,380 = 0.844 (measured, computed from the age_min and age_max
    rows of `reports/agreement_wide.md`), also below the target.
- Matching (`dvc.lock` match_wide; `reports/match_summary_wide.csv` and `match_results_wide.csv` in DVC), after #145
  and the Part 3 wide rows (#142): 50 living patients x 9,918 trials = 495,900 rollups: excluded 97,019,
  possible_needs_info 208,707, possible_match 88,724, no_rules 101,450 (2,029 trials with no matchable rule).
  31,641 rules x 50 = 1,582,050 rule outcomes: pass 588,857, fail 115,089, unknown 878,104.
  - Before #142 (after #145): excluded 85,033, possible_needs_info 225,579, possible_match 83,838; pass 517,303,
    fail 98,793, unknown 965,954.
  - Before #145: excluded 89,630, possible_needs_info 237,467, possible_match 67,353; pass 444,805, fail 104,645,
    unknown 1,032,600.
- Per disease area (`reports/area_results_wide.md`, measured by `src/eligo/area_results.py`): areas overlap (a
  trial can sit in several), and every area's trial count equals `in_final_sample` in `reports/sample_wide_areas.csv`.
  Crosscheck agreement over all fields runs from 613/855 = 0.717 (Congenital, Hereditary, and Neonatal Diseases and
  Abnormalities) to 589/659 = 0.894 (Chemically-Induced Disorders) among the 22 areas with at least 600 trials; sex
  agreement from 2/21 = 0.095 (Otorhinolaryngologic Diseases) to 150/187 = 0.802 (Urogenital Diseases). The 50
  Synthea patients were generated for the diabetes sample, so rollups outside diabetes say little; the comparison
  row "Diabetes Mellitus, Type 2" has 130 trials.
- Sex agreement 0.525 (`reports/sex_disagreement_wide.md`, measured from `reports/agreement_wide.csv`, the wide rules
  and `criteria_lines`): of the 327 sex disagreements, 246 (75.2%) are a registry ALL against a sex rule the LLM
  wrote from a subgroup line (pregnancy, breastfeeding, childbearing potential; 173 of their 252 sex rules on
  exclusion lines), 32 a registry ALL against a line with no subgroup keyword (the candidates for "text stricter
  than registry"), 34 cohort lines (rules implying both sexes after polarity) and 15 other.
  - Matching uses these rules. In the 246 trials, 4,158 of 12,250 patient x trial pairs failed on the sex rule
    alone before #145, and 21 after (`reports/match_results_wide.csv`).
  - The report also counts the cost of the #145 rule. 238 sex rules in 232 trials are now unknown, and 21 of them
    agree with the registry's single sex, so they were probably right (13 "menopausal" inclusion lines, 8
    "pregnant" inclusion lines).
  - 20 of the 327, chosen by md5(nct_id) across the causes, are in
  `reports/sex_disagreement_check.md` for a person to judge.
- Condition terms (read-only query of the wide rules, not a committed report): 4,252 distinct terms in 9,214
  condition rules; the 107 mapped terms (`mappings/conditions_v2.csv`, 15 before #142) cover 2,172 (415 before).
  Per-term counts used by matching:
  `reports/mapping_coverage_wide.csv`.

Wide sample decisions (Part 4 scaling):
- Same code with `--scope wide` (default `sample`) in `extract.py`, `crosscheck.py` and `match.py`, and separate
  `_wide` outputs and DVC stages, so the 30-trial sample, its reports and the agent's recorded answers are untouched.
- Large outputs in DVC (`data/rules_wide`, `reports/coverage_wide.csv`, `agreement_wide.csv`,
  `match_results_wide.csv` 212 MB, `match_summary_wide.csv`); small reports in Git (`extract_stats_wide.json`,
  `agreement_wide.md`, `mapping_coverage_wide.csv`).
- `match.py` `main()` writes one living patient at a time, so 1,582,050 result rows never sit in memory; `match()`,
  `load_mapping()` and `_condition()` are unchanged. `crosscheck.py` builds the in-scope trial set once.
- Recording new wide responses goes through `batch_record.py`; `extract.py --scope wide` refuses `--record` and
  `--fixture`.
- Fixed in PR #132: the first `--scope wide` wrote `reports/coverage.csv` and `reports/extract_stats.json`. After
  the fix, `dvc repro -s extract`, `-s crosscheck` and `-s match` give byte-identical diabetes-sample reports
  (8,600 rule outcomes; excluded 682, possible_needs_info 587, possible_match 81, no_rules 150).
- The wide rules are not in `mcp.rules_paths`, so the agent and the MCP server still use the 30-trial sample.
- DVC dependency (15 December 2026): `extract` and `extract_wide` depended on the whole `prompts/` folder, so adding
  the Part 7 agent prompts marked both as changed. Both now depend on `prompts/extract_v1.md` only, the one prompt
  `llm_client.py` reads (`prompts/extract_{llm.prompt_version}.md`). The lock was refreshed by `dvc repro -s extract`
  and `-s extract_wide` in replay with no API key (not_recorded 0); every output and report was byte-identical by
  md5, and `dvc status` shows extract, extract_wide, crosscheck_wide and match_wide up to date.
- Prompt (decided 15 December 2026): extraction stays on prompt v1 for both samples. The v2 candidates are listed
  (contract v2 candidates under "Part 4 results on the real sample", and the sex finding above), not built before the
  final, because a v2 prompt would invalidate both caches and the agent recording.
- Known limit: 878,104 of 1,582,050 wide rule outcomes are unknown (after #145 and #142), 352,100 of them from
  unmapped condition terms (`reports/match_results_wide.csv`, reason "term ... not mapped"). The 50
  Synthea patients were generated for the diabetes sample, so many wide areas have no patient with the condition.

Part 5 results on the real sample (prototype; snapshot 20261201T0531Z; 50 living Synthea patients; reference date
2026-12-01):
- The numbers in this section are from mapping v1 (3 December 2026). Current values, all measured:
  - With the expanded mapping (Part 3) and #145: excluded 682, possible_needs_info 561, no_rules 150, possible_match
    107 (`reports/match_summary.csv`); pass 2,823, fail 963, unknown 4,814 (`reports/match_results.csv`).
  - Before #145: possible_needs_info 587, possible_match 81; pass 2,537, fail 963, unknown 5,100. See "Part 3
    results".
- Rollups (`reports/match_summary.csv`, 50 patients x 30 trials = 1,500 rows):

  | rollup | patient-trial pairs |
  |---|---|
  | excluded | 677 |
  | possible_needs_info | 592 |
  | no_rules | 150 |
  | possible_match | 81 |

- Rule outcomes (`reports/match_results.csv`, 50 patients x 172 matchable rules = 8,600 rows): pass 2,310, fail
  940, unknown 5,350. So 5,350 of 8,600 outcomes are unknown, mostly fields the prototype does not match:
  - 3,600 are prototype-unmatched fields: lab_range 2,650, pregnancy 600, medication_within 300,
    procedure_within 50;
  - 1,750 are condition terms with no mapping (`term ... not mapped`).
- Mapping coverage (`reports/mapping_coverage.csv`): 11 of the 42 distinct condition terms in matchable rules are
  mapped, covering 21 of the 56 condition rules.
- possible_match comes from 3 trials only: NCT07212075 (43 patients) and NCT02861781 (35), both with age-only
  rules, and NCT07467460 (3, probable Alzheimer's disease). 46 distinct patients have at least one possible_match.
- 3 trials exclude all 50 patients: NCT06572345 (pediatric, aged 12 to 17), NCT07602036 (pregestational type 2
  diabetes in women aged 18 to 45), and NCT05651919 (two cohorts in one inclusion section, see the known limits).
- 3 trials have no matchable rules (`no_rules` for every patient): NCT05164263, NCT07146347, NCT07542834.
- Three real pairs are tested in `tests/test_match.py` (fixture `tests/fixtures/patients`):
  - possible_match: patient 144c2edf x NCT07467460, based on 1 rule (line 12, "found 26929004 (active)"), with
    18 lines in and 8 declined;
  - excluded: patient 08917fa9 x NCT07083336, failed only on line 3 "Patients diagnosed with type 2 diabetes"
    ("not in record");
  - possible_needs_info: patient 75d6a35c x NCT07083336, line 3 passes ("found 44054006 (active)"), age 60
    passes, 3 rules unknown (NAFLD and uncontrolled thyroid dysfunction unmapped, BMI lab_range). Since #145 the
    line 45 pregnancy exclusion passes ("GENDER M, not pregnant"); before, it was a fourth unknown.

Matching decisions (Part 5):
- Matching uses `line_category = 'rule'` only. Every rule gives pass, fail or unknown with a reason, and the
  rollup per patient and trial is: any fail -> excluded; else any unknown -> possible_needs_info; else
  possible_match; a trial with no matchable rules -> no_rules. A coordinator reviews every result.
- "Not in record" counts as absent. Why: Synthea generates the complete record for the conditions it models, so a
  mapped code missing from a synthetic record really is absent. Real EHR data is incomplete, so there a missing
  code would have to be unknown, never absent. This rule is for synthetic data only.
- An unmapped condition term gives unknown, never a guess. medication_within and procedure_within give unknown in
  the prototype. lab_range is decided since #116 (see the Part 5 lab matching row): mapped item, same unit or a
  listed spelling, the latest result on or before the reference date and no older than 365 days, literal polarity;
  anything else is unknown with the reason.
- Sex and pregnancy (#145, 15 December 2026):
  - **Subgroup sex rules.** A sex rule whose whole criteria line (`clean_text`, not the `source_span`) matches the
    subgroup keyword list is unknown. The reason reads "sex rule from a subgroup line (pregnancy, breastfeeding or
    similar); the rule needs review".
    - Keyword stems: pregnan, lactat, breastfeed, nursing, childbearing, contracep, menopaus. `SUBGROUP_RE` in
      `match.py` is the one list, also used by `sex_disagreement.py`.
    - Why: a whole-sex rule from a subgroup line ("Females who are pregnant") excludes every patient of that sex.
    - Cost: a real single-sex line ("Postmenopausal women") is also made unknown. It is measured in
      `reports/sex_disagreement_wide.md`.
  - **Pregnancy for a man.** A pregnancy rule passes a male patient when he satisfies it, because he is not
    pregnant:
    - inclusion absent: pass;
    - exclusion present: pass;
    - inclusion present and exclusion absent (the directions that would fail him): unknown, reason "pregnancy rule
      would exclude a man; not decided, the rule needs review".

    Why: every rule-category pregnancy rule in the two fail directions on the wide sample (15 December 2026) was
    AI-assisted first pass, spot check by Pradyumna on 16 December 2026, 10 of 10 agreed (see `reports/pregnancy_fail_directions.md`), and 58 of 133 were
    encoded wrong. Exclusion absent: 28 of 32 wrong, mostly "must not be pregnant" under an
    exclusion heading, read with literal polarity as "exclude non-pregnant people"; the 4 right ones are in
    pregnancy-only trials ("Not currently pregnant"). Inclusion present: 30 of 101 wrong, all in trials open to all
    sexes, mostly exclusion items listed under an inclusion heading ("Pregnancy or lactation"). A fail would have
    wrongly excluded every man from those trials. GENDER F or missing stays unknown.
  - **Where match reads the line text.** `match.load_rules()` adds each rule's `line_text` from
    `criteria_lines.parquet`, and stops with an error if a rule has no criteria line.
    - `match.py` and the MCP and API data layer (`EligoData`) both load rules through it. On the real data, MCP
      `match_patient` gives the same rollup as `reports/match_summary.csv` for all 1,500 pairs (checked 15 December
      2026).
    - `match` and `match_wide` now depend on `data/flat`.
- Deceased patients (DEATHDATE set) are left out: 203 records, 189 living (`data/patients/csv/patients.csv`, since
  the population expansion; 64 records and 50 living before it).
- Age is in completed units of the rule's unit (whole years, months, weeks or days) at
  `patients.reference_date`. Side and strictness come from `crosscheck.AGE_BOUND`, so exclusion flips exactly as in
  the crosscheck. Age eq gives unknown.
- A reason names only the mapped code a rule asks about, never a patient's other conditions.
- `match_summary.csv` carries the trial's line coverage (lines in, rule, low_confidence, declined, triaged and
  refused lines) for the demo line "based on N rules; M lines need manual review".
- Patients: Synthea CSV export, seed 42, clinician seed 42, population 50, reference date 2026-12-01, ages 18 to
  90, Massachusetts; the exact command and the jar SHA-256 are in `params.yaml` `patients`. Tracked by
  `data/patients.dvc` (21 files, 68,740,638 bytes). Pushed to the DVC remote (`dvc status -c data/patients.dvc` in
  sync, 15 December 2026).
- Mapping sources (`mappings/conditions_v1.csv`, 14 rows, `checked_by` filled for all 14 in PR #9): every
  code comes from `data/patients/csv/conditions.csv` (the code occurs in our records) and/or a named module file
  inside the Synthea jar (`modules/<file>`, jar SHA-256 in `params.yaml`). No code was taken from memory or from
  SNOMED CT files. Prediabetes (714628002) is never mapped to diabetes. match_on is `active` (STOP empty) or
  `ever` (any row), one per term; `ever` is used where every rule for the term says "history of".
- Type 2 diabetes (decided 3 December 2026): the four terms "type 2 diabetes", "type 2 diabetes mellitus", "t2d"
  and "pregestational type 2 diabetes" map to 44054006 "Diabetes mellitus type 2" only. The complication codes
  stay mapped only for the "retinopathy" and "diabetic peripheral neuropathy" terms. 4 living patients have active
  44054006 (measured: distinct patients with "found 44054006" in `reports/match_results.csv`).
- Data-quality finding (measured from `data/patients/csv/conditions.csv`, 3 December 2026): Synthea's kidney
  submodule (`modules/metabolic_syndrome/kidney_conditions.json`) gives "due to type 2 diabetes" codes
  (90781000119102 microalbuminuria, 157141000119108 proteinuria) to 5 living patients with no 44054006 record, 2
  of them with active prediabetes. Mapping those codes to the T2D terms would have counted these 5 as having type
  2 diabetes. "A child code implies its parent" belongs in the ontology hierarchy (after 4 December), not in a
  hand-made mapping.
- Known limit: NCT05651919 has an inclusion "without T2D" (line 17) and an inclusion "diagnosed with T2D"
  (line 27) for two cohorts, so every patient fails one of them. This is the inline-cohort known limit.
- Known limit: match_on is per term, not per rule ("heart failure" is `active`, although 1 of its 4 rules says
  "a history of"; no living patient has the code either way).
- Known limit: "probable Alzheimer's disease" is mapped to the coded diagnosis 26929004; "probable" is diagnostic
  certainty, which Synthea does not record (noted in the mapping's `note` column).
- `match` is a DVC stage (`dvc repro -s match`); its three CSVs are written with LF line endings.
- Hand check: `python src/eligo/spot_check.py` writes `reports/spot_check_matching.md`, 20 of the 578 excluded
  pairs outside NCT05651919 and NCT07702890, chosen by `md5(patient_id || nct_id)` (the query is in the file).
  The `correct?` and `note` columns are filled by a person and kept on rerun. Not a DVC stage, because it reads
  local DVC data (`data/patients`, `data/flat`). Result: 19 of 20 exclusions correct, checked by Pradyumna on 3
  December 2026 (measured, `reports/spot_check_matching.md`); the one error is an OR inside one line (NCT07602036
  line 3).

Part 4 results on the real sample (snapshot 20261201T0531Z, prompt v1, `claude-haiku-5-5`):
- Coverage (`reports/extract_stats.json`): 30 trials, 795 lines in, 795 accounted for (balanced).
  - Before the LLM: not_a_criterion 218, no_section_heading 5.
  - 572 lines reached the LLM: rule 114, low_confidence 60, declines 349 (out_of_catalog 121, ambiguous 86,
    administrative 75, subjective 56, not_patient_criterion 11), schema_refused 49 (both_rule_and_decline 37,
    malformed 9, bad_unit 3).
  - not_recorded 0. 274 rules were written: 172 from `rule` lines and 102 from `low_confidence` lines
    (`data/rules/20261201T0531Z/rules.parquet`).
- Tokens (`reports/extract_stats.json`): 2,181,530 input and 70,811 output over 542 unique calls (542 cache keys;
  `outputs/cache/` holds 624 entries with the fixture's 82).
- Cost: about $0.25. This is an estimate, computed from the tokens above at Anthropic's published Claude Haiku 5.5
  prices ($0.10 input and $0.50 output per million tokens, publisher-reported, for prompts up to 100K tokens):
  $0.218 + $0.035. The user confirmed a similar charge in the Anthropic Console.
- Matchable rules (`line_category = 'rule'`, `data/rules/20261201T0531Z/rules.parquet`): 172 rules in 27 of the
  30 trials.

  | field | rules | trials |
  |---|---|---|
  | lab_range | 53 | 16 |
  | condition_present | 52 | 20 |
  | age | 42 | 20 |
  | pregnancy | 12 | 11 |
  | medication_within | 6 | 4 |
  | condition_absent | 4 | 2 |
  | sex | 2 | 2 |
  | procedure_within | 1 | 1 |

- Crosscheck (`reports/agreement.md`, 30 trials, so a small base): agreement 32/36 = 0.889 over rows where the
  LLM produced a rule (age_min 19/20, age_max 12/14, sex 1/2). structured_only 16 and both_unrestricted 38 are
  separate counts. The 3 disagreements and the 1 boundary, with their causes:
  - NCT07083336 age_max (disagree): line 4 says "Age between 18 and 75 years.", but the registry max is
    unbounded. The registry is less complete than the text.
  - NCT07702890 age_max and sex (disagree): the inclusion section has four parts written as plain-text labels
    (lines 3, 10, 16, 22: "Part 1", "Part 2", "Part 3 (participants with obesity)", "Part 3 (participants with
    T2D)"), aged 18 to 55 in Parts 1 and 2 and 18 to 75 in both Part 3 cohorts, with Part 2 male only (line 13,
    "Male participants"). The tightest-bound rule merged them into "<= 55 years" and "MALE". This is the
    inline-cohort known limit, caught by the crosscheck.
  - NCT07911007 age_min (boundary): line 5 "age at diabetes diagnosis >30years" was encoded as age, which is a
    semantic error, flagged `low_confidence` and so excluded from matching. Line 16 "age >30 years" (`rule`) gives
    the same strict bound against the registry's inclusive 30.
- Contract v2 candidates (after 4 December; evidence from `reports/coverage.csv`):
  - medication or procedure with no time window (7 of the 9 `malformed`). 6 are current or ongoing medication use
    ("currently taking", "current treatment with insulin", "ongoing chemotherapy", "stable dose"; NCT04101669
    line 31, NCT06694155 lines 22 and 23, NCT06907862 line 15, NCT07053293 line 14, NCT07911007 line 28). The 7th
    is a lifetime procedure history (NCT07659574 line 19, "pancreatic surgery").
  - condition recency (2 `malformed`): conditions within a window given by the parent line (NCT07881458 lines
    21 and 23, under line 18 "Have had within 90 days prior to screening:"). `condition_present` takes no window.
  - no unit written (3 `bad_unit`):
    - 2 labs, NCT02861781 line 10 "HOMA-IR criteria ≥ 3" and NCT07053293 line 23 "eGFR < 60";
    - 1 procedure history with no window, NCT07083336 line 24 "History of carotid artery stenting".
  - mixed lines (37 `both_rule_and_decline`): part in the catalog, part outside it.
  - The earlier prompt v2 candidate: bare condition lines declined as `ambiguous` (below).

Rule contract decisions:
- Output per line: `{"rules": [...], "decline": null}` or `{"rules": [], "decline": {...}}`.
- Closed field catalog: `age`, `sex`, `condition_present`, `condition_absent`, `pregnancy`, `lab_range`,
  `medication_within` and `procedure_within`. Operators: `gte lte gt lt eq present absent`, with no
  `between` (a range becomes two rules).
- Five refusal codes: `unknown_field`, `bad_unit`, `span_not_found`, `both_rule_and_decline`, `malformed`.
- `confidence` (0 to 1) is required on every rule; the review threshold is `review.confidence_threshold`
  (starting value 0.7).
- Known limit: `lab_range` requires a unit but does not yet check it against a list.

LLM client decisions:
- Provider Anthropic, model `claude-haiku-5-5`, effort `low`, SDK `anthropic==2.16.0`; settings in `params.yaml`
  `llm`.
- The output is forced with a single tool (`record_line_output`) whose input schema is
  `LineOutput.model_json_schema(mode="validation")`. `strict` is off, because the schema uses `minLength`,
  `minimum` and `maximum`; `validate_output` is the guard.
- One cache file per key in `outputs/cache/` (committed). Key = SHA-256 of prompt version, model, effort,
  `clean_text`, `parent_text`. Replay is the permanent default and needs no key; recording will be a `--record`
  flag on the extraction step.
- A cached entry is refused if the prompt file, tool schema or user message changed without a version bump.
- Known limit: a mixed line (part in the catalog, part outside it) is declined whole, so its in-catalog rules are
  lost. Age and sex are still covered by the structured-field crosscheck.
- Renamed (2 December 2026, before any recording, so `prompt_version` stays v1): `medication_absent_within` and
  `procedure_absent_within` became `medication_within` and `procedure_within`, with ops `present` or `absent`
  (like `pregnancy`). Why: polarity is literal, so an absent-only field could not encode "Received X within N
  days", a common exclusion wording (for example NCT05367635 line 22 in the fixture). Those lines were declined as
  `out_of_catalog`. Now "Received X within N days" is `present` and "No X within N days" is `absent`.

Extraction stage decisions:
- Every line gets one category, in this order (no LLM call before step 7):
  1. blank -> `not_a_criterion`;
  2. qualifier `none_declared` -> `none_declared`;
  3. heading -> `not_a_criterion`;
  4. section `none` -> `no_section_heading`;
  5. a non-patient qualifier -> `non_patient_population`, and any other qualifier outside the patient allowlist ->
     `cohort_specific`;
  6. a nested (depth 1) inclusion line whose parent's clean_text has a disjunction marker ->
     `inclusion_disjunction`;
  7. the LLM line gets `not_recorded`, `schema_refused:<code>`, `decline:<reason>`, `low_confidence` or `rule`.
- `inclusion_disjunction` (added in step 4): items under an inclusion parent such as "at least one of the
  following" are alternatives, so any one of them satisfies the criterion. Matching treats every inclusion rule as
  required, so extracting them one by one would wrongly fail a patient who meets a different item. They are
  triaged until matching supports OR-groups. Under exclusion nothing changes, because each item excludes on its
  own. Markers are `DISJUNCTION_MARKERS` in `extract.py`: at least one of, at least 1 of, any of, any one of, one
  or more of, one of the following, either. Fixture effect: NCT05893030 lines 8 to 19 (12 lines) no longer reach
  the LLM, and their 12 recorded entries stay in the cache, unused.
- `none_declared` is checked before headings: the statement "No exclusion criteria" is itself a heading row
  (NCT06610045 line 13).
- Patient allowlist (`PATIENT_QUALIFIERS` in `extract.py`): null, patient, non-inclusion, key, main, general,
  major, other, clinical, for patients, for all participants, for all patients. Why: "key" alone heads 9,432
  sections and "main" 1,682 (`reports/audit_flatten.json`, `heading_qualifiers_top`); a strict rule would send
  them all to `cohort_specific`.
- Non-patient keywords (`NON_PATIENT_KEYWORDS`): caregiver, carer, donor, healthy, volunteer, control, partner,
  parent, spouse, family, relative, sibling (whole words, checked first).
- `review.confidence_threshold` is 0.7 (starting value, not tuned). Rules from `low_confidence` lines are kept in
  `rules.parquet` with `line_category`; matching uses `line_category = 'rule'` only.
- A replay cache miss is the category `not_recorded`, so the stage still reports honest coverage.
- The real run reads its trials from `reports/sample.json` (the sample stage); `--fixture` runs every fixture
  trial. `extract.nct_ids` was removed from `params.yaml`.
- Stage CSVs (`coverage.csv`, `agreement.csv`, `disease_area_candidates.csv`) are written with LF line endings.
  Git stores LF, so CRLF output made the `dvc.lock` hashes fail on teammates' checkouts. `cleaning_log.csv` still
  uses the csv default CRLF and was committed that way, so it is consistent and left unchanged.
- `rules.parquet` splits `value` into `value_number` and `value_text`, because Parquet needs one type per column.
- `config.py` is unchanged: it is a dependency of every stage, `acquire` included, so `extract.py` resolves its
  own fixture output path.
- Known limit: cohort labels written inline in a line's text are not detected (for example NCT05367635 line 3,
  "Ia&Ib(monotherapy):1) ...", qualifier null), so such lines go to the LLM.
- Known limit: multi-criterion lines. One line holding several criteria (for example NCT05367635 line 3, with 10
  numbered criteria) is declined whole or refused; 3 fixture lines are `schema_refused:both_rule_and_decline`.
- Known limit: disjunctions are detected only through the parent link (depth 1). If the items under "at least one
  of the following:" are written as depth-0 lines (as NCT05893030 lines 25 to 36 are under line 24, which is
  exclusion and therefore safe), they are not caught and would become AND rules. Planned fix after 4 December:
  detect a depth-0 line ending in ":" with a disjunction marker, and route the items after it until the next
  heading or blank line.
- Known limit: "without any of the following" also matches "any of", so those inclusion items (required
  absences) are triaged instead of extracted. This is conservative: coverage is lost, but no wrong match results.
- Prompt v2 candidate (no prompt change before 4 December): bare condition lines are declined as `ambiguous`
  instead of `condition_present`, for example NCT05893030 lines 27 to 29 ("acute respiratory failure or
  pneumonia;", "septic shock;", "acute stroke;"); lines 30 and 31 likewise.
- `dvc.lock` records `sample`, `extract` and `crosscheck` on the real snapshot (2 December 2026, run with
  `dvc repro -s <stage>` one stage at a time). On a machine without `data/raw` pulled, `dvc status` lists acquire,
  reconcile and flatten as changed: that is the missing local raw data, not a change. Do not run a plain
  `dvc repro` there, because it would try to re-run flatten.

Crosscheck decisions:
- Compares rules with `line_category` rule and low_confidence (the category is shown) against `min_age_years`,
  `max_age_years`, `max_age_unbounded` and `sex`, for the trials extract processed.
- Polarity: an inclusion gte or gt is a lower bound, and an inclusion lte or lt an upper bound. Exclusion flips
  both side and strictness: exclusion lt 18 means a lower bound of 18 (inclusive), and exclusion gte 65 means an
  upper bound below 65 (strict). An inclusion eq gives both bounds. An exclusion eq is a hole, not a bound: it is
  listed in agreement.md and not compared.
- Several bounds on one side are ANDed, so the tightest one is compared and every contributing line is listed.
- Registry minimumAge and maximumAge are inclusive.
- Six outcomes:
  - `agree`: the LLM produced a bound, and it matches.
  - `boundary`: strictness differs at the same value, or the values are one unit apart in the equivalent
    direction ("> 17 years" vs 18). Not a conflict.
  - `disagree`: any other difference. Also an unbounded registry max plus an LLM upper bound, and registry sex
    ALL plus any LLM sex rule.
  - `structured_only`: the registry has a limit and the LLM has none. Not a conflict.
  - `llm_only`: the LLM has a bound and the registry has no limit on that side.
  - `both_unrestricted`: the registry has no limit and the LLM has no rule. Not agree.
- The agreement rate is agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced a rule.
  structured_only and both_unrestricted are reported as separate counts.
- The fixture disagreement is real and explainable. NCT00052104's registry minimum of 18 covers its caregivers,
  while the patient criterion (line 5) says 50 or older.

Disease-area decision (2 December 2026): Type 2 diabetes.
- Sample: `sample.mesh_term` "Diabetes Mellitus, Type 2" (MeSH condition term), status RECRUITING, n 30, selected
  by `ORDER BY md5(nct_id) LIMIT n` (deterministic). The query text and its bound parameter values are in
  `reports/sample.json`.
- Measured (`reports/disease_area_candidates.csv`, `reports/sample.json`): 720 recruiting trials carry the term,
  ranking 12th among MeSH condition terms of recruiting trials (Breast Neoplasms is 1st with 1,781). The broader
  "Diabetes Mellitus" ranks 24th with 520, and free-text "type 2 diabetes" 26th with 248. The 30 selected trials
  have 795 criteria lines.
- Why:
  - a large recruiting pool (720, measured);
  - expected: eligibility leans on age, sex and labs (HbA1c, BMI, eGFR) that the catalog can encode with `age`,
    `sex` and `lab_range`. This is to be measured from coverage after recording;
  - Synthea, checked by hand on 2 December 2026: 4 living patients in the seed-42 population have active
    44054006 "Diabetes mellitus type 2", plus complication codes naming type 2 diabetes. Part 5 now reports this
    from `reports/match_results.csv` (see the Part 5 type 2 diabetes decision and data-quality finding).

MCP server decisions (Part 6):
- Read-only on data; the ledger is the only thing the server writes. Local JSONL file (`mcp.ledger_path`); on AWS,
  `docker/entrypoint.sh` copies each row to CloudWatch Logs (Part 9, `reports/deploy_smoke_ledger.txt`).
- The ledger stores the exact `response_chars` of each answer, not tokens: the server calls no LLM. Real tokens are
  joined later from the agent by `call_id`.
- Refusal codes: `invalid_input`, `not_found`, `not_extracted`, `patient_deceased`, `unknown_tool`, all ledgered.
  Server faults are a separate `error` outcome.
- Every call reaches the gate, even a call to an unknown tool or with bad arguments: the server installs its own
  list-tools and call-tool handlers with the library's input check off, and the gate validates.
- `match_patient` accepts an inline patient. Its arguments are stored as received, behind
  `mcp.ledger_store_inline_patient` (default true); real patient data would need false.
- Rules are read from the list `mcp.rules_paths`, so rules for new trials can be added without code changes.
- `get_criteria` returns `clean_text` by default and `raw_text` on request; `search_criteria` searches the extracted
  trials only; page sizes are settings, not measured.
- The manual-review count copies the formula of `demo_data.add_manual_review()`; a test checks both give the same
  number.
- Library: `mcp==1.30.0` (FastMCP). Version 2 renamed FastMCP; the pin changes if the agent's client needs it.
- Known limit: HTTP has no authentication yet. Deployed (Part 9): no security group rule opens port 8765, so the
  MCP server is reachable only from the containers of its own ECS task.

Agent decisions (Part 7):
- The agent explains match_patient results; it never decides eligibility. A question asking for a decision ("is
  this patient eligible?", "should I enrol them?", "yes or no") declines with a fixed message before any tool or
  LLM call. A question asking why or what about a result ("why is this patient ineligible for NCT07083336?")
  passes, even with "eligible" in it.
- Data only through the six MCP tools, over the MCP protocol (in process by default, stdio optional), so every call
  is in the MCP ledger with caller `eligo-agent`.
- Code, not the LLM, fills `outcome_summary` (copied from match_patient) and `missing_information` (the rules
  match_patient left unknown in every trial it returned: what to collect next; a list, the agent never waits for
  input).
- Every quote must be word for word in the cited `get_criteria` line (exact; a failure caused only by trailing
  . , ; : inside the quotes is named in the repair message); the answer must not state a decision in its own words
  ("eligible", "ineligible", "ineligibility"; text in double quotes is skipped); over many trials, a code-written
  `<coverage>` line gives how many trials the LLM sees without per-rule detail, and code checks that the answer
  states that number (`coverage_not_stated`). Code also checks rollup claims against match_patient
  (`rollup_mismatch`, v3): a count before a rollup word ("3 possible_needs_info", "Four are excluded"), a trial
  named with a rollup ("NCT05893030 is possible_needs_info", "excluded for NCT..."), and a list after
  "<rollup>:". The count must equal the count over all trials, over the trials without per-rule detail or over the
  trials in detail; each named trial must have that rollup. It catches claims in these sentence patterns only, not
  every possible misstatement; text in double quotes is skipped, and a number right after "line", "lines" or "age"
  is not read as a count. The repair message names the correct counts. One repair call, then decline.
- Prompt: `prompts/agent_v4.md` (`agent.prompt_version` v4, recorded 17 December 2026; see "Part 7 results, v4").
  v3 was the last recorded prompt; its report is kept as `reports/agent_eval_v3.json` and `.md` (copies of
  `reports/agent_eval.json` and `.md`) and added to `BASELINES` in `agent_eval.py`. v1 and v2 are kept with their
  cache entries and reports as baselines; the v2 code changed the request, so the v1 entries no longer replay. v3 changed only the
  system prompt, so the v2 entries still have their keys.
- LLM: `claude-haiku-5-5`, effort low, one forced tool call (`record_agent_draft`), behind a record/replay cache in
  `outputs/cache_agent/` (key = SHA-256 of prompt version, model and the full request; `call_id` is removed from
  tool outputs so the key is stable). CI and tests only replay; recording needs `--record` and the key in `.env`.
- Agent ledger: one row per LLM call (`outputs/ledger/agent_ledger.jsonl`, ignored by Git) with token usage and the
  `call_id`s of the MCP calls in its context, so tokens join the MCP ledger.
- LangSmith tracing is off by default (`LANGSMITH_TRACING=false` unless set).
- Settings in `params.yaml` `agent` (starting values, not tuned): max_tokens 2048, max_trials_in_detail 10,
  criteria_page_size 500, max_repairs 1.

Part 7 results, v1 (phase 4: prompt v1, `claude-haiku-5-5`, recorded 13 December 2026; measured from the cache
`outputs/cache_agent/` through `reports/agent_eval_v1.md` and `reports/agent_eval_v1_fixture.md`):
- Questions (`src/eligo/agent_eval.py`): 12 on the real data over the three demo pairs (144c2edf x NCT07467460,
  08917fa9 x NCT07083336, 75d6a35c x NCT07083336, one new patient typed in, one cross-trial question, one dosing
  question, two eligibility questions) and 6 on the fixture, 15 of them with an LLM call.
- Routes, real data: 9 passed the checks first time, R09 (dosing) declined as out_of_scope with one LLM call, D01 and
  D02 declined as eligibility questions with no LLM or tool call.
- Routes, fixture: 4 passed first time, F04 declined as citation_failed after one repair, FD1 declined as an
  eligibility question with no LLM or tool call.
- Tokens and cost, measured (the API's usage in the cache; standard price $0.10 / $0.50 per million tokens,
  publisher-reported): real 10 calls, 86,639 input and 5,639 output tokens, $0.0115; fixture 6 calls, 32,647 input
  and 2,468 output tokens, $0.0045; total $0.016. The estimate before recording was at most $0.038 (every question
  repaired); real input tokens were estimated at 88,333.
- Replay: both sets replayed with no API key and gave the same routes and answers as the recording (apart from
  run_id); every final quote is word for word in the cited line; every `mcp_call_id` in the agent ledger is in the
  MCP ledger (94 of 94 real, 58 of 58 fixture).
- No answer contradicted match_patient on a rollup, a count or a pass, fail or unknown result (checked by hand
  against match_patient for every answer).
- Problems found in v1 (evaluation evidence; what v2 changed is under "Part 7 results, v2"):
  1. R05 decision language passed the check: asked "Explain why she is ineligible", the answer says "The screening
     does not give a reason for ineligibility beyond this rule", accepting the decision framing. The check matches
     "eligible" and "ineligible" but not "ineligibility".
  2. F04 trailing full stop: both drafts were correct (the age rule on line 13 failed, age 81, allowed 55 or
     under), but quoted match_patient's reason with the sentence's full stop inside the quotes ("age 81 years,
     allowed <= 55 years."), so the exact check refused them twice. The repair message did not say the full stop
     was the problem.
  3. R08 incomplete cross-trial coverage: only 10 trials get per-rule detail (2 possible_match and 8 of the 17
     possible_needs_info). The unknown rules of the other 9 possible_needs_info trials, including NCT07083336, are
     missing from the answer and from the code-built missing_information, and the answer does not say so.
  4. Pregnancy asked for a male patient (R06, R07): the answers ask the coordinator to collect pregnancy status
     for a 60-year-old man. The agent did not re-judge the rule (R06 adds "where applicable"); match.py leaves
     pregnancy unknown whatever the sex, and the agent reports that faithfully.
- Smaller points: R02 lists 7 of the 8 manual-review lines as if complete; R07 says "around 36" and F05 "about six"
  where the numbers are exact; R04 uses "MASLD", which is not in the input.
- The v1 reports are kept as `reports/agent_eval_v1.md`, `reports/agent_eval_v1_fixture.md` and their `.json` files.

Part 7 results, v2 (phase 5: prompt v2, `claude-haiku-5-5`, recorded 13 December 2026; measured from the cache
through `reports/agent_eval.md` (with the v1 comparison) and `reports/agent_eval_v2_fixture.md`; regenerate with
`python src/eligo/agent_eval.py --fixture`, then `python src/eligo/agent_eval.py`):
- Same 18 questions as v1. Routes, real data: 9 passed every check first time, R09 (dosing) declined as
  out_of_scope, D01 and D02 declined as eligibility questions with no LLM or tool call. Fixture: 5 passed first time
  (F04 included), FD1 declined with no LLM or tool call. No draft failed a check, so no repair call was made.
- Tokens and cost, measured: real 10 calls, 90,560 input and 5,340 output tokens, $0.0117 (v1 $0.0115); fixture 5
  calls, 30,376 input and 2,165 output tokens, $0.0041 (v1 $0.0045, 6 calls); total $0.016. Estimated before
  recording: at most $0.040.
- Replay: both sets replayed with no API key and matched the recording; `tests/test_agent_replay.py` replays both
  sets (the real set is skipped when the data is not pulled): two identical replays, the declines, every quote word
  for word, every answer passing the current checks, and the ledger join.
- v1 problems after v2:
  1. R05 decision language: fixed. The check now flags "ineligibility" (test added) and the v2 answer does not use it.
  2. F04 trailing full stop: fixed. F04 passed first time with sentence punctuation outside the quotes; the repair
     message now names a trailing . , ; or : (tested with a fake model; not needed in the v2 recording).
  3. R08 cross-trial coverage: fixed. The answer says "20 trials are shown without per-rule detail (9
     possible_needs_info, 8 excluded, 3 no_rules)", and missing_information lists 102 unknown rules from all 30 trials
     (v1: 34 from 10 trials).
  4. Pregnancy for a male patient: fixed in the answers (R06, R07, R08 no longer ask to collect it), but the fix
     caused a new error (below). The code-built missing_information still lists the pregnancy rule for a male
     patient, because it copies match_patient (fixed in #145: a pregnancy rule a man satisfies now passes).
- v2 answers still wrong, read by hand (passed every check; not fixed):
  1. F05 contradicts match_patient: "Four are possible_needs_info: NCT00052104, NCT03183115, NCT05367635 and
     NCT05893030 is excluded, so the four are ..." match_patient gives 3 possible_needs_info, and NCT05893030 is
     excluded. v1 gave the count correctly, so this is a regression. No check compares counts or rollups in the
     prose with match_patient.
  2. R05 re-judges the pregnancy rule for a female patient: "Pregnancy is not checked yet, and it is not a question
     for this patient, since the sex is recorded as female", and leaves pregnancy out of what to collect. R03 (same
     patient) also leaves it out. Caused by the v2 pregnancy instruction; v1 asked for it correctly.
- Smaller points in v2: R02 says "The screening does not name those eight lines, so I cannot list them", although
  the criteria lines and their categories are in its input (v1 listed 7 of 8); R03 writes "Thirty-six" in words; F02
  mentions pregnancy for a trial with no pregnancy rule; F03 names 5 of the 6 manual-review lines (the sixth is not
  among the lines get_criteria returned). Fixed small v1 points: no "around 36" or "MASLD"; F02 names all 10
  manual-review lines correctly.
- The v2 reports are kept as `reports/agent_eval_v2.md`, `reports/agent_eval_v2_fixture.md` and their `.json` files.

Part 7 results, v4 (prompt v4, `claude-haiku-5-5`, recorded 17 December 2026 on branch `part-5-lab-matching`;
measured from the cache through `reports/agent_eval.md` (with the v1 / v2 / v3 / v4 comparison) and
`reports/agent_eval_v4_fixture.md`; regenerate with `python src/eligo/agent_eval.py --fixture`, then
`python src/eligo/agent_eval.py`):
- Changes from v3: prompt line 17 (labs decided for the listed tests, the latest result within 365 days in the same
  unit; a pregnancy rule passes a man when not being pregnant satisfies it) and rule 7 (unknown pregnancy rules
  reported like any other unknown rule). The data changed too: lab matching (#116), #145, the #142 rows (#156) and
  189 living patients.
- Routes, real data: 9 passed every check first time (v3: 8 plus R08 after a repair), R09 declined as out_of_scope,
  D01 and D02 declined with no LLM call. Fixture: 5 passed first time, FD1 declined with no LLM call. No check
  failure, no repair. Every citation word for word.
- Tokens and cost, measured: real 10 calls, 91,303 input and 5,118 output tokens, $0.0117; fixture 5 calls, 30,710
  input and 2,280 output tokens, $0.0042; total $0.0159. Estimated before recording: $0.0164 with no repairs, at
  most $0.0402.
- Replay: `tests/test_agent_replay.py` 12 passed, twice, with no API key.
- Lab and pregnancy statements, read against match_patient: correct in every answer. R05 and R06 give the BMI value
  and date the rule used; R10 (typed-in patient) gives "no BMI result on or before 2026-12-01"; R06 and R07 report
  the line 45 pregnancy rule as passed for the male patient ("GENDER M, not pregnant") and no longer ask to collect
  it; R08 says the NCT06694155 hemoglobin is unknown because the latest value is older than 365 days.
- Changed by the data, not the prompt: R03 to R07 have one or two fewer unknown rules (BMI decided; for 75d6a35c
  also pregnancy). F01, F02 and F05 change because the #142 dementia mapping decides NCT00052104 line 3 (fail for
  08917fa9 and 75d6a35c, pass for 144c2edf, so F02 is now possible_match with nothing to collect).
- v4 answers wrong or weak (all passed the checks):
  1. F03 says "the criteria listing shows 6 non-rule lines" and lists 5 (4, 6, 7, 8, 9). get_criteria returned 5
     non-rule lines; the evidence line counts 6. Rule 8 asks to say that fewer lines are present; v3 did, v4 does
     not.
  2. R08 ends "Lines needing manual review were not listed in the criteria, so the evidence-line counts are the
     reference" without giving any count.
  3. R10 says the 36 manual-review lines are "not in the criteria list as rules", which is garbled (they are in
     `<criteria>`, as non-rule lines).
  4. Numbers in words at the start of a sentence, against rule 5 (the numbers are right): R03 "Three rules are
     unknown", R04 "Three rules are unknown", R05 "Three rules passed" and "Three rules are unknown", F05 "Two
     trials are possible_needs_info".
- v3 errors after v4: F01 "Of the 23 lines" is gone (F01 now gives the count of 10 manual-review lines); R08 no longer
  claims per-rule detail for excluded trials (it lists only the needs-information trials).
- The v3 reports are kept as `reports/agent_eval_v3.md`, `reports/agent_eval_v3_fixture.md` and their `.json` files.

Part 7 results, v3 (rollup check and prompt v3, `claude-haiku-5-5`, recorded 13 December 2026; measured from the
cache through `reports/agent_eval_v3.md` (then `reports/agent_eval.md`, with the v1 / v2 / v3 comparison) and
`reports/agent_eval_v3_fixture.md`):
- Changes from v2: the `rollup_mismatch` code check (above); prompt v3 says pregnancy rules are not checked yet and
  stay unknown for every patient, to be reported as unknown without judging whether they apply (the sex-specific
  v2 sentence is removed); manual-review lines are the `<criteria>` lines whose category is not rule, all named if
  asked; numbers in digits; rollup counts and named trials only from `<screening>`.
- Before recording, the rollup check was run over the 27 recorded v1 and v2 answers: it flagged F05 v2 only (both
  of its wrong claims) and no other answer (37 claims read, 35 correct).
- Same 18 questions. Routes, real data: 8 passed every check first time, R08 passed after one repair, R09 (dosing)
  declined as out_of_scope, D01 and D02 declined with no LLM or tool call. Fixture: 5 passed first time, FD1
  declined with no LLM or tool call.
- R08 repair: the first draft said "the 11 possible_needs_info trials" while listing 8 (the trials in detail hold
  8). The rollup check refused it and gave the correct counts; the repaired answer gives 8 and passed. This is the
  only check failure in v3.
- Tokens and cost, measured: real 11 calls, 122,335 input and 6,021 output tokens, $0.0152 (v2 $0.0117; the R08
  repair call alone was 30,395 input tokens); fixture 5 calls, 31,066 input and 2,279 output tokens, $0.0042 (v2
  $0.0041); total $0.019. Estimated before recording: $0.017 with no repairs, at most $0.041.
- Replay: both sets replayed with no API key and matched the recording apart from run_id and from_cache; every LLM
  call came from the cache. `pytest -q` passes with no API key (503 tests, 12 replay tests included).
- v2 errors after v3:
  1. F05 count: fixed. "Screening found 7 trials: 2 excluded, 3 possible_needs_info, 1 possible_match and 1
     no_rules", with the 3 named correctly and NCT05893030 named as excluded.
  2. R05 pregnancy for a female patient: fixed. R05 says the pregnancy rule "is not checked yet and stays unknown"
     with no judgment about the patient; R04 (same patient) says the same.
  3. Pregnancy for the male patient (R06, R07, R08, F05): no answer asks to collect pregnancy status or judges the
     rule; they report it as not checked yet. R07 places it fourth in its "collect next" list, worded as "not
     checked yet and stays unknown". missing_information still listed it then (fixed in #145).
- v3 answers still wrong or weak, read by hand against match_patient and the criteria input (all passed the checks):
  1. F01 says "Of the 23 lines, 2 were checked as rules"; get_criteria returned 12 lines for NCT00052104 (23 is the
     highest line number). New in v3.
  2. F03 names the 5 manual-review lines it has and correctly says one of the 6 counted lines is missing, but also
     says "the criteria data lists six lines in total with manual review needs", which is wrong (6 lines, 5 of
     them not rules).
  3. Numbers in words at the start of a sentence, against the v3 rule: R04 "Four rules are unknown", R10 "Three
     rules passed" and "Four rules are unknown", F02 "Two rules were checked". The numbers themselves are right.
  4. R08 says per-rule detail "is not shown for most of" the 8 excluded trials; it is shown for none of them.
- Fixed smaller v2 points: R02 now names all 8 manual-review lines with their categories, correctly; R03 writes 36
  in digits; F02 no longer mentions pregnancy.

Part 3 results (ontology; PR #99, merged; UMLS 2026AB, SNOMEDCT_US_2026_09_01, MSH2027_2026_09_18; numbers
from `reports/ontology_audit.md` unless another file is named):
- Seeds: the 333 condition codes Synthea can generate (`mappings/synthea_condition_codes.csv`, from 242 module
  files; 153 of them occur in the 50 original living patients), plus the v1 mapping codes. Codes only, so the slice
  does not depend on which trials are loaded. The `living_patients` column of that file still counts the original
  50: it was not regenerated for the 189, because `mappings` is a dependency of the `match` and `match_wide` stages
  and the agent was already re-recorded.
- Slice from UMLS (SNOMED CT "is a" links only, `SUPPRESS = N` rows only): 1,670 concepts, 3,090 links, 430 concepts
  with a MeSH heading. 6 Synthea codes are inactive in this release and match only exactly (listed in the audit).
- Ancestors table: 24,468 rows, longest chain 10 steps, 1,002 codes with more than one parent; 0 Synthea codes have
  44054006 (type 2 diabetes) as an ancestor.
- Independent check (`reports/ontology_rdf_check.json`): the slice written as RDF and queried with SPARQL
  (`rdfs:subClassOf*`, rdflib 7.6.0) gives the same 24,468 pairs, 0 differences; all 293 expanded rows confirmed
  (56 before #142).
- Mapping: `mappings/conditions_v2.csv`, 19 rows: the 14 v1 rows unchanged (`expand = self`) and 5 new rows with
  `expand = children` (heart failure, diabetes, secondary forms of diabetes, malignant disease, heart disease). A
  person approves every row; the Chroma index (`src/eligo/candidates.py`) only suggests candidates. Expanded to 56
  patient codes, each with its shortest "is a" path (`mappings/conditions_v2_expanded.csv`).
- Wide-sample rows (#142): 93 rows for 92 of the 200 most frequent wide-sample condition terms; each code is a
  Chroma candidate from the review sheet (`wide_review.py`, local) suggested by Claude and approved by Preksha
  (`compared_against` names the sheet). "dialysis" was dropped: trial rules mean chronic dialysis and the only
  Synthea code is acute renal failure on dialysis. `conditions_v2.csv` now has 112 rows, expanded to 293. The
  `description` is Synthea's own text for Synthea codes and empty for parent codes Synthea never writes, so no new
  SNOMED CT names are committed. Known limit: five test-result terms (hepatitis B surface antigen, HIV antibody,
  hepatitis C antibody) map to the diagnosis; Synthea has no test results, and a hepatitis C antibody test also
  stays positive after a cleared infection.
- Matching reads `patients.match_mapping` (the expanded file) in `match.py`, the MCP data layer and the app;
  `patients.conditions_mapping` stays `conditions_v1.csv` for condition labels, patient summaries, ontology seeds and
  checks, so no new condition is shown to a user. A match below the rule code names the path, for example
  "found 88805009 (active), a kind of 56265001 (88805009 > 42343007 > 415991003 > 56265001)".
- Effect on matching (`reports/ontology_match_diff.json`, rerun 17 December 2026 on 189 living patients with lab
  matching; same rule loader and labs as `match.py`, so the "after" counts equal `reports/match_summary.csv`):
  mapped condition terms 11 to 15 of 42; 945 of 32,508 rule outcomes changed, all from unknown (pass 13,569 to
  14,326, fail 5,007 to 5,195, unknown 13,932 to 12,987; unknowns from unmapped condition terms 6,615 to 5,670);
  704 more kept their outcome with a new reason; 41 rollups moved from possible_needs_info to excluded (excluded
  2,918 to 2,959), for 38 patients in NCT06180837, NCT07420023 and NCT07911007; type 2 diabetes terms: 0 changes.
  188 rule outcomes in `reports/match_results.csv` are decided through the hierarchy (reason "a kind of"), 107 of
  them in the two inline-cohort trials (NCT05651919 line 48: 75; NCT07911007 line 17: 32). Earlier, on 50 patients
  without labs: 250 of 8,600 changed, unmapped-term unknowns 1,750 to 1,500.
- What limits the effect on the 30-trial sample (`reports/match_results.csv`, 17 December 2026): of 12,987 unknown
  rule outcomes, 5,670 are condition terms with no mapping (27 of 42 terms, 30 rules), 4,650 lab rules, 1,344
  pregnancy, 1,134 medications and 189 procedures; the hierarchy acts only on mapped condition terms. Next steps (not
  done): rows for the 27 terms (each mapping change needs a new agent re-record), and LOINC or RxNorm classes for
  labs and medications.
- Known limit made visible: NCT07911007 line 17 ("no previous diagnosis of any form of diabetes") is the
  healthy-control rule (line 14 "for healthy controls:") applied to every patient: inline cohorts, as in NCT05651919
  and NCT07702890. Recorded in the audit; kept out of the demo.
- MeSH to SNOMED CT crosswalk sample (`reports/crosswalk_precision.json`): 444 pairs in the slice, 20 chosen by md5:
  16 same, 3 broader, 1 narrower, 0 wrong (precision 0.80). Verdicts by Claude (LLM), not reviewed by a person. Not
  used in matching.
- Licence: the UMLS files and everything built from them stay local in `data/vocab/` (ignored by Git and DVC); all
  349 tests pass with that folder renamed (`pytest -q`, run 12 December 2026). Decided exception: the `description`
  of the 5 new `conditions_v2.csv` rows is the SNOMED CT preferred term (5 ordinary disease names), so a reviewer can
  read the row; their `source` column names UMLS.
- Not done: an OWL reasoner and SHACL checks (they would repeat the SPARQL check and the mapping tests).
  `tests/test_match.py` keeps `conditions_v1.csv` on purpose: it tests v1 behaviour.
- Rebuild the slice only when the UMLS release or the Synthea jar changes: `ontology.py`, `ancestors.py`,
  `expand_mapping.py`, `ontology_rdf.py`, `ontology_audit.py`. After new mapping rows: `expand_mapping.py`,
  `ontology_match_diff.py`, `dvc repro -s match`, `dvc repro -s match_wide`, `dvc push`, `ontology_rdf.py`,
  `ontology_audit.py`.

## 3. In progress

| Who | What |
|---|---|
| Pradyumna | Part 5 Synthea patients and matching: merged (PR #8 matching; PR #9 and PR #11 mapping review); `data/patients` pushed (`dvc status -c data/patients.dvc` in sync, 15 December 2026). The freeze (Wednesday 16 December, noon) is #145. It is done on branch `part-5-sex-pregnancy-fix`, not merged: subgroup sex rules are unknown and a pregnancy rule passes a man when he satisfies it, never fails him (see "Matching decisions"). Measured after the rerun: 30-trial sample, 26 pairs moved from possible_needs_info to possible_match, all from the pregnancy fix; wide sample, 21,154 of 495,900 pairs changed rollup (16,521 needs_info to possible_match from the pregnancy fix; 3,675 excluded to needs_info from the sex fix, 922 from both; 36 possible_match to needs_info from the sex fix; none newly excluded), and sex-only exclusions went from 11,451 to 6,854 (from 4,158 to 21 in the 246 subgroup trials of the sex report). `match_wide` outputs need `dvc push`. Lab matching (#116) and TREC are stretch, not part of the freeze |
| Pradyumna (lead), Preksha, Pranav | Part 10 evaluation: `docs/evaluation_plan.md` committed 15 December 2026, before anyone labels. Targets (all target): B1-P precision at least 0.90 (60 lines, 78 AI rules); B1 recall at least 0.70 (120 lines); B2 Cohen's kappa at least 0.70 (40-line overlap); B3 at least 18 of 20 per outcome; B4 at least 18 of 20 Eligo-only exclusions correct. README section 9.1 lists only the precision and crosscheck targets; the recall and kappa targets are new in the plan. Owners and dates: Preksha labels the 120 B1 lines (Wednesday 16 December) and does B3 extended (Thursday 17 December); Pranav labels the 40 overlap lines (Wednesday) and judges B1-P after the overlap is reconciled (Wednesday); Pradyumna builds the sheets, does all scoring and owns B4, B5, B6, Chia, the sex hand check and the agent re-run, and does not label. All results by Thursday 17 December evening |
| **unconfirmed** | Part 11 README proposal, Codelab, video |
| Preksha, Pranav | Wide-sample mapping rows (#142): Preksha approved 93 rows from the top-200 review sheet ("dialysis" dropped); Pranav converted, expanded and checked them and reran `match` and `match_wide` on branch `part-3-wide-mapping`. Merged as #156 before the agent re-record, which recorded against these rows |
| Pradyumna | Part 7 agent: closed (merged; Part 7 closed in PR #138). Prompt v4 (`prompts/agent_v4.md`, `agent.prompt_version` v4) only updates what the agent is told about matching (labs decided since #116, pregnancy partly since #145): line 17 and rule 7 differ from v3, nothing else. It does not fix v3's documented answer errors, which stay accepted. Re-recorded with v4 on 17 December 2026 (Next, item 2): 15 LLM calls, 122,013 input and 7,398 output tokens, $0.0159 (measured, `reports/agent_eval.md` and `reports/agent_eval_v4_fixture.md`); all 12 replay tests pass with no key |

## 4. Next

In order, to Thursday 17 December evening. Dates and owners follow `docs/evaluation_plan.md`; a missed target is
reported as a miss.

1. **#145, Wednesday 16 December at noon: the matching freeze.** Owner: Pradyumna.
   - Done on branch `part-5-sex-pregnancy-fix`, waiting for review and merge.
   - A sex rule whose whole criteria line matches the subgroup keyword list is unknown.
   - The earlier Part 5 follow-up is fixed for the pass directions: a pregnancy rule a man satisfies passes, so it
     no longer appears in his missing_information. A rule that would fail him stays unknown with a "the rule needs
     review" reason.
   - Both samples were rerun, and the measured changes are in the Part 5 row.
   - After the merge: `dvc push` for the `match_wide` outputs.
   - Not in the freeze: lab matching (#116). Built on branch `part-5-lab-matching`, before the agent re-record on
     purpose, so the re-record captures it. After the merge: `dvc push` for the `match_wide` outputs.
2. **Agent re-record: done 17 December 2026 with prompt v4 (see section 1).** Owner: Pradyumna. Anyone whose PR breaks the
   agent replay tests pings him.
   - Recorded prompt v4 with lab matching (#116), #145, #142 (#156) and 189 living patients. README updated;
     `docs/evaluation_plan.md` section 14 is Pradyumna's to update.
   - The agent's cache key includes the full request, which contains match_patient's output and the criteria text.
     Any change to match.py, the condition mapping, the patients, or the MCP rule paths (`mcp.rules_paths`, for
     example adding the wide-sample rules) changes the requests, so the recorded answers stop replaying and
     `tests/test_agent_replay.py` fails. That failure is intended: it means the recorded explanations are stale.
   - Where it fails: CI does not pull the DVC data, so CI runs only the fixture set, which reads the fixture rules
     and fixture patients but the same match.py and condition mapping. A change to match.py or the mapping fails in
     CI; a change to `mcp.rules_paths` or the real patients fails only the real set, which runs locally after
     `dvc pull data/flat data/rules data/patients` (it is skipped in CI).
   - Changes that only write reports (crosscheck_wide, match_wide), the API, the app or deployment do not affect
     the agent.
   - Plan: one final re-record after the matching freeze (#145, Wednesday 16 December 2026), with the same 18
     questions. If lab matching (#116) or a wide-sample MCP wiring change merges later, replay breaks again and needs
     a further re-record.
   - After #145 (measured 15 December 2026): the real set misses the cache for R06, R07, R08 and R09. All are about
     patient 75d6a35c, a man whose NCT07083336 line 45 pregnancy exclusion now passes. The other 8 real questions
     and the whole fixture set still replay, because the fixture rules have no sex or pregnancy rule. So CI stays
     green, and `pytest -q` with the real data pulled errors in the 6 real replay tests until the re-record.
     ```
     python src/eligo/agent_eval.py --record
     python src/eligo/agent_eval.py --record --fixture
     env -u ANTHROPIC_API_KEY pytest -q
     ```
     The last step must run with the real data pulled, so the real set is not skipped. Then re-read the answers
     by hand and update the measured numbers here and in the README. Estimated cost about $0.017 (estimate, from
     the v3 estimate; it rises if answers need repairs).
3. **#146, Wednesday 16 December: the sex hand check.** Owner: Pradyumna.
   - Fill in the two columns of `reports/sex_disagreement_check.md` (who is right, note) for the 20 sex
     disagreements.
   - Add the result to "Part 4 wide sample results".
4. **B1 labelling, Wednesday 16 December.** Preksha labels the 120 lines of `reports/golden_sheet.csv`, and Pranav
   the 40 overlap lines, each on their own; both label files are committed before scoring.
   - Then Pradyumna computes kappa (B2), and Preksha and Pranav reconcile the overlap.
   - Then Pranav judges the 78 rules of `reports/golden_precision_sheet.csv` (B1-P).
5. **#121, Wednesday 16 December: scoring scripts with `--fixture` tests.** Field-level precision and recall, and
   Cohen's kappa. Owner: Pradyumna.
6. **#123, Thursday 17 December: B4, the registry-fields-only baseline.** On the frozen matching output; writes
   `reports/eval_baseline.md`. Owner: Pradyumna.
7. **#122, Wednesday evening to Thursday 17 December morning: score B1, B1-P and B2.** Writes
   `reports/eval_golden.md`, with the item equivalence log `reports/golden_equivalence.csv`. Owner: Pradyumna.
8. **B3 extended, Thursday 17 December.** 20 pairs each for excluded, possible_needs_info and possible_match, on
   the frozen output; writes `reports/eval_matching.md`. Owner: Preksha.
9. **Part 9 deployment: done.** Deploy on merge (#165, #166, #168), Airflow on AWS (#172), `docs/deployment.md`
   (#177), measured cost (#180). Left: live agent mode (key). Owner: Pranav.
10. **#125, Thursday 17 December: B6, token cost and API latency.** Writes `reports/eval_cost_latency.md`. Owner:
    Pradyumna.
11. **#124, Thursday 17 December: B5, timed screening.** Writes `reports/eval_timing.md`. Owner: Pradyumna.
12. **Chia, and the agent evaluation re-run against v3, Thursday 17 December.** Writes `reports/eval_chia.md` and
    `reports/agent_eval.md`. Owner: Pradyumna.
13. **#128, Thursday 17 December: report sections for Parts 4, 5, 7 and 10, and related work.** Owner: Pradyumna.
14. **#129: final video script, recording and edit.** Starts after the results are in, Thursday 17 December
    evening. Owner: Pradyumna.

## 5. Blockers

- None for Part 3: the UMLS files are used locally under Preksha's licence (confirmed 12 December 2026) and never
  committed.

## 6. Open decisions

| Decision | Options | Recommendation | Owner | Due |
|---|---|---|---|---|
| Final delivery date | 18 or 19 December | Plan for 18 | | |
| Spark/EMR | keep out, or add for a slow stage | Keep out: flatten runs in about two minutes on one machine (`reports/flatten_stats.json`) | | |
| Airflow location | MWAA, one EC2 instance, ECS Fargate | Decided 17 December: its own ECS Fargate service `eligo-airflow` behind the existing load balancer (#172) | Pranav | done |
| On-demand rules | provisional or blocked until review | | | |
| Where team notes live | in repo `docs/`, or outside the repo | | | |
| Wide sample round 2 (the remaining recruiting trials) | record it, or stop at 9,918 trials | Stop at 9,918: 23 areas already cover the point, and a new run would land on the code freeze | Team | 15 December |

Decided (15 December 2026, team): Part 10 evaluation as written in `docs/evaluation_plan.md`.
- B1 is 120 random LLM lines (30 from the 30-trial sample, 90 from the wide sample), for recall.
- B1-P is 60 lines with category rule (78 AI rules), for the precision target.
- Pradyumna does not label or judge.
- Lab matching (#116) and TREC are stretch, not part of the Wednesday freeze.
- Targets are fixed before measuring, and a miss is reported as a miss.

Decided: extraction stays on prompt v1 for both samples; v2 candidates listed, not built before the final (it would
invalidate both caches and the agent recording). 15 December 2026, Pradyumna.
Decided: LLM provider Anthropic, model `claude-haiku-5-5` (was: Gemini or Claude, due before Part 4).
Decided: disease area Type 2 diabetes (see the disease-area decision above).

## 7. Not started

None of the planned parts. Cloud deployment (Part 9) is built (#165, #172); see `docs/deployment.md`.
(Rule extraction, crosscheck, and coverage and triage were built in Part 4; prototype patients and matching in
Part 5; the MCP server in Part 6; the ontology in Part 3; the agent in Part 7; the API and app in Part 8, PR #144.)
