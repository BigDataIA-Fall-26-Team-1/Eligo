# Part 6: MCP server (draft for the team to rewrite)

Draft written from the repository on 18 December 2026, from `main` at commit `784817b`. Every number is labelled:
- measured, with the file or run it comes from;
- estimate;
- setting, a value in `params.yaml` or another repo file.

The how-to is in the README section "Running the MCP server"; the AWS details are in `docs/deployment.md`.

## 1. What Part 6 had to deliver

From the proposal (`docs/project_context.md`, Part 6):
- an MCP server with exactly six read-only tools: `get_trial`, `get_criteria`, `get_rules`, `get_patient_summary`,
  `match_patient`, `search_criteria`;
- a Pydantic output model for each tool;
- a ledger row for every call and every refusal;
- the only door from any agent to the data. It never writes data and never decides eligibility; only FastAPI
  (Part 8) writes;
- `match_patient` reuses the deterministic code in `src/eligo/match.py`, not new logic and not an LLM.

Status: built and merged (PR #20, 10 December 2026). Deployed on AWS as a container in the app task (Part 9).

| Component | Status | Where |
|---|---|---|
| Tool contracts (inputs, outputs, refusal, error, ledger row) | built | `src/eligo/mcp_contracts.py` |
| Read-only data layer | built | `src/eligo/mcp_data.py` |
| The gate and the six tools | built | `src/eligo/mcp_tools.py` |
| Ledger | built | `src/eligo/mcp_ledger.py` |
| Server (stdio and HTTP, `--fixture`, `--check`, `--host`) | built | `src/eligo/mcp_server.py` |
| Demo client | built | `src/eligo/mcp_client_demo.py` |
| Container image | built (Part 9) | `docker/mcp.Dockerfile`, `docker/requirements-mcp.in` |

## 2. The six read-only tools and their Pydantic output models

Every model forbids unknown keys (`extra="forbid"`). Every successful output also carries `snapshot_id` and `call_id`.

| Tool | Input | Output model | Reads |
|---|---|---|---|
| `get_trial` | `nct_id` | `GetTrialOutput`: title, status, phases, sex, age limits, `max_age_unbounded`, conditions, MeSH conditions, `n_sites`, `extraction_status` | `trials`, `conditions`, `mesh`, `sites` Parquet tables |
| `get_criteria` | `nct_id`, optional `section`, `include_non_criteria`, `include_raw`, `limit`, `offset` | `GetCriteriaOutput`: coverage counts and one entry per line (text, section, depth, what extraction did with it) | `criteria_lines` table, `reports/coverage.csv` |
| `get_rules` | `nct_id`, `line_category` (`rule`, `low_confidence`, `all`) | `GetRulesOutput`: one `RuleRow` per rule, with its verbatim quote (`source_span`) | every file in `mcp.rules_paths` |
| `get_patient_summary` | `patient_id` | `GetPatientSummaryOutput`: short id, age, sex, mapped conditions only | `data/patients/csv`, `mappings/conditions_v1.csv` |
| `match_patient` | `patient_id` or an inline patient, optional `nct_id`, `include_reasons` | `MatchPatientOutput`: per trial a rollup, pass, fail and unknown counts, coverage, and per rule an outcome with a reason and the quote | `match.match()` with rules, patients, lab results and mappings |
| `search_criteria` | `query`, `scope` (`extracted` only), optional `section`, `nct_ids`, `limit` | `SearchCriteriaOutput`: hits with trial, line, text | criteria lines of the extracted trials |

What the tools serve (measured): 30 extracted trials, 274 rules and 189 living patients, as `GET /health` reported
(`reports/eval_cost_latency.md`). `get_trial` and `get_criteria` work for any trial in the snapshot, extracted or not;
the snapshot has 613,955 studies (measured, `reports/manifest.json`).

`get_patient_summary` never returns a name, address, birth date or any condition outside the mapping, and the data
layer does not keep the other conditions in memory. `match_patient` carries a fixed notice: "possible_match is not
eligibility: a coordinator reviews every result."

Page sizes and limits (setting, `params.yaml` `mcp`; starting values, not measured): `criteria_page_size` 200,
`criteria_page_max` 500, `search_limit` 20, `search_limit_max` 50.

Since the merge, the data layer followed the matching code in three changes, so the tools never disagree with the
pipeline:
- lab matching (#116): `match_patient` passes lab results to `match.match()` as `match.py` does (commit `8325fcd`);
- the Part 3 expanded mapping: matching reads `patients.match_mapping` (setting,
  `mappings/conditions_v2_expanded.csv`) (commit `993f9f5`);
- rules carry their line text (#145): the data layer loads rules through `match.load_rules()`, the loader
  `match.py` uses.

## 3. The ledger

**One row for every call, refusal and error.** The ledger is a JSON Lines file, `outputs/ledger/mcp_ledger.jsonl`
(setting, `mcp.ledger_path`), ignored by Git (`.gitignore` line `/outputs/ledger/`). With `--fixture` it is written
under `tests/fixtures/out/ledger/`. It is append-only: a row is added at the end and earlier rows never change.

Each row (`LedgerRow` in `src/eligo/mcp_contracts.py`) holds: `call_id`, time, tool name (as called, even if it is
not one of the six), `caller` (the client's name from the MCP handshake), the arguments, `outcome` (`ok`, `refused`,
`error`), the refusal code or error type, `n_items`, `response_chars`, `latency_ms`, `snapshot_id`, server name and
version.

**No tokens in this ledger.** The server calls no LLM, so it stores the exact length of each answer
(`response_chars`). The agent's own ledger (`outputs/ledger/agent_ledger.jsonl`) holds the token counts and the
`call_id`s of the MCP calls each LLM call used, so the two ledgers join on `call_id`. Measured join: every
`mcp_call_id` in the agent ledger is in the MCP ledger, 94 of 94 on the real data and 58 of 58 on the fixture
(`docs/status.md`, Part 7 results, prompt v1).

**Inline patients.** A typed-in patient is stored as given unless `mcp.ledger_store_inline_patient` is false
(setting: true). True is acceptable only because every patient is synthetic; real patient data would need false.

**The refusal codes.** A refused call returns a `Refusal` with one of five codes. A server fault returns a
`ToolError` instead, so a crash is never reported as a refusal. Both are written to the ledger.

| Code | When |
|---|---|
| `invalid_input` | arguments fail the input model; a limit above the `params.yaml` maximum; an inline condition not in the mapping (the message lists the allowed labels) |
| `not_found` | trial not in the snapshot, or patient not in the patient files |
| `not_extracted` | the trial exists but has no rules or coverage, so there is nothing to show or match |
| `patient_deceased` | the patient has a death date; `match.py` leaves these patients out |
| `unknown_tool` | the tool name is not one of the six |

## 4. Design choices and why

**A read-only gate.** Every call goes through one function, `EligoTools.call()` in `src/eligo/mcp_tools.py`, which
always does the same steps in the same order: make a `call_id`, check the tool name, check the arguments against the
input model, run the tool, turn a crash into an error, and write exactly one ledger row. Why: one place to check, one
place to record, and no way for a tool to skip the ledger. The ledger is the only thing the server writes.

**A closed tool catalog, enforced by our code.** The `mcp` library normally checks arguments and rejects unknown tool
names itself, before our code runs; those calls would never reach the ledger. So the server does not use the
library's usual tool registration. It installs its own list-tools and call-tool handlers, with the library's input
check off (`validate_input=False`), and the gate does the checking. Why: a refused call is evidence, and the
proposal asks for a row for every refusal. Each tool is also marked read-only and not destructive in what the server
tells the client.

**`match_patient` runs `src/eligo/match.py`.** The tool calls `eligo.match.match()` unchanged, with the same rules,
mappings and lab results as the pipeline. Why: the agent must explain exactly the results the coordinator sees.
Measured: on the real data, `match_patient` gives the same rollup as `reports/match_summary.csv` for all 1,500
patient and trial pairs (`docs/status.md`, checked 15 December 2026).

**No LLM in the server.** The server makes no LLM call and needs no API key. Why: the LLM never decides eligibility,
the server can run in CI on the fixture, and its answers are the same every time for the same data.

**Library version.** `mcp==1.30.0` (setting, `requirements.txt`). Version 2 of the library renamed `FastMCP` to
`MCPServer` (seen in the import error of version 2.3.0), so we stayed on version 1. The pin changes only if the
agent's client needs it.

## 5. How the agent uses it, and what the tests check

**In process.** The agent (Part 7) reads data only through the six tools, through `InProcessMCP` in
`src/eligo/agent_tools.py`. It builds the real server (`mcp_server.build_server`) in the same Python process and talks
to it over the MCP protocol through in-memory streams. So every agent call passes the gate and writes a ledger row,
with caller `eligo-agent`. A second client, `StdioMCP`, starts the server as a separate program over stdio, the way an
outside MCP client connects.

The API (Part 8) screens patients by calling the same data layer (`mcp_data.EligoData`) directly, not the tools, so
screening alone writes no MCP rows (`docs/deployment.md`, section 6). The agent's "Why?" answers go through the tools.

**Tests** (measured: 82 tests in the seven `tests/test_mcp_*.py` files, collected and passed at commit `784817b`
while writing this draft; at the merge of PR #20 there were 79, with 230 tests in total, `docs/status.md`):

| File | Tests | What it checks |
|---|---|---|
| `test_mcp_contracts.py` | 16 | exactly six tools; unknown keys refused; the NCT id pattern; exactly one patient; `RuleRow` has the columns `extract.py` writes; `RuleResult` and the rollups match `match.py`; five refusal codes; no token field in the ledger |
| `test_mcp_data.py` | 14 | fixture paths only; rules from every file, duplicates refused; rules carry their line text; criteria paging; the three helpers copied from `demo_data.py` give the same answers; `match` rollups equal `match.py`'s; data files never change |
| `test_mcp_ledger.py` | 10 | one row per call; earlier rows never change; exact `response_chars`; unique `call_id`; inline patient left out when the setting is off; 20 simultaneous calls give 20 whole rows; Git ignores both ledger paths |
| `test_mcp_tools.py` | 29 | every tool works; every refusal code; a crash is an `error`; one ledger row per call with the same `call_id`; the tools never write data files |
| `test_mcp_server.py` | 10 | a real MCP client lists exactly six read-only tools and calls each; an unknown tool and bad arguments still reach the gate and the ledger; the caller is recorded; `--check` prints nothing to stdout |
| `test_mcp_server_host.py` | 2 | `--host` is listed; the HTTP server on all addresses answers a request carrying another container's host name |
| `test_mcp_client_demo.py` | 1 | the demo client starts the real server over stdio: 9 of 9 calls found in the ledger by `call_id` |

All of them run on the committed fixture with no AWS, no network and no API key, in CI on every pull request. Two
Part 9 tests also cover the container: `tests/test_entrypoint.py` (ledger rows reach the container output) and
`tests/test_docker_requirements.py` (every package in the image list is pinned).

## 6. On AWS

**Where it runs.** The `mcp` container is one of three containers in the ECS Fargate task of service `eligo`, with
`app` and `api` (setting, `deploy/ecs-taskdef.json`: 1 vCPU, 4 GB for the task). It runs the Part 6 server over HTTP
on port 8765 (setting) with `--host 0.0.0.0`, so it answers inside the task. No security group rule opens port 8765,
so only the containers of its own task can reach it (`docs/deployment.md`, section 3). It is not essential: if it
stops, the task keeps running. Its health check is a TCP connect to port 8765.

**What is inside the image** (`docker/mcp.Dockerfile`): only the packages the server imports, the 30-trial snapshot
tables and rules, the patient files, `reports/manifest.json`, `reports/coverage.csv`, `mappings/`, `params.yaml` and
`src/`. It runs as a non-root user, and only `outputs/ledger/` is writable. Never inside: licensed vocabulary files,
`.env` or any key. Measured size in ECR: 1,308,975,653 bytes (tag `103f0d0`); measured memory in the local Compose run:
946.5 MiB (`docs/deployment.md`, section 4).

**Ledger rows in CloudWatch Logs.** A Fargate container loses its disk when it stops. `docker/entrypoint.sh`, the
start script of the API and MCP images, follows `mcp_ledger.jsonl`, `agent_ledger.jsonl` and `decisions.jsonl` and
copies each new row to the container output with the ledger's name in front (`[mcp_ledger] {...}`). ECS sends that
output to CloudWatch Logs, kept 7 days (setting). The Python code is unchanged.

**Evidence** (measured, `reports/deploy_smoke_ledger.txt`, read from log group `/ecs/eligo-api` on 17 December 2026,
images `bba60fc`): one "Ask why" in the deployed app for patient `75d6a35c` and NCT07083336 gave 4 `[mcp_ledger]`
rows (`get_patient_summary`, `get_trial`, `get_criteria`, `match_patient`, all `ok`, caller `eligo-agent`) and
1 `[agent_ledger]` row whose `mcp_call_ids` are exactly those 4 `call_id`s. The rows are in the API's log group
because the agent runs its tools in process inside the API container.

## 7. Problems met and fixes

| Problem | Fix | Where |
|---|---|---|
| The library rejected unknown tools and bad arguments before our code ran, so those calls were never ledgered | own list-tools and call-tool handlers, library input check off; the gate validates | `mcp_server.py`; `test_mcp_server.py` |
| `mcp` version 2 renamed `FastMCP`, and the newest install gave an import error | pinned `mcp==1.30.0` | `requirements.txt` |
| The library printed one log line for every request, mixed into client output | server log level set to `WARNING` | `mcp_server.py` |
| Stopping the HTTP server with Ctrl+C printed a long traceback | Ctrl+C prints one line, "Eligo MCP server stopped" | `mcp_server.py` |
| In a container the server listened on 127.0.0.1 only, so other containers could not reach it | `--host` flag; the image runs with `--host 0.0.0.0`; `params.yaml` keeps 127.0.0.1 for laptops | commit `8fde745`; `test_mcp_server_host.py` |
| Matching changed after the merge (lab results, expanded mapping, rule line text), so the tools could drift from `match.py` | the data layer loads rules, mappings and lab results the way `match.py` does | commits `8325fcd`, `993f9f5`; #145 |
| Ledger files are lost when a Fargate container stops | rows copied to CloudWatch Logs by `docker/entrypoint.sh` | Part 9; `test_entrypoint.py` |

## 8. Limits

- **HTTP has no authentication.** On a laptop it listens on 127.0.0.1 only; on AWS only its own task can reach it.
- **On AWS the `mcp` container is not on the app's normal path.** The agent runs the same server code in process
  inside the API container, so the deployed rows come from there. Nothing in the deployed app calls port 8765.
- **The API reads the data layer directly** for screening, so `POST /screen` writes no MCP rows. Only the agent's
  calls are in the MCP ledger.
- **The 30-trial sample only.** The wide-sample rules are not in `mcp.rules_paths`, so the tools and the agent do not
  see them (`docs/status.md`). `search_criteria` searches the extracted trials only, by keyword, not by meaning.
- **"Extracted" means "in `reports/coverage.csv`".** Rules held by `POST /trials/{nct_id}/extract` are not read, so a
  newly looked-up trial is still `not_extracted` for `get_rules` and `match_patient`.
- **Ledger retention.** The copies in CloudWatch Logs are kept 7 days; the file inside the container is lost when the
  task stops.
- **Speed.** Measured locally in replay: `GET /screen/{id}/why` median 2,493 ms over 20 requests; a one-off profile
  showed most of that time is spent rebuilding the agent's in-process MCP data layer for each request
  (`reports/eval_cost_latency.md`). Loading it once at start is not done yet.
- **Page sizes, limits and the port are starting values**, not measured.
- **A private attribute.** The server reaches the library's low-level server through `FastMCP._mcp_server`. The pin
  and `tests/test_mcp_server.py` would catch a library change that breaks it.
