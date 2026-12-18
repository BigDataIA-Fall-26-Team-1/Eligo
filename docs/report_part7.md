# Part 7: The explaining agent

Labels used: **measured** (with its file), **estimate**, **publisher-reported**, **target**. Status labels:
**built**, **planned**, **stretch**.

## In one sentence

A coordinator who sees "excluded" or "needs information" wants to know why and what to collect next, so the agent
explains the matching results in plain words with exact quotes from the criteria. It never decides eligibility.

## Status

| Component | Status | Where |
|---|---|---|
| LangGraph agent, record and replay, plain-code checks | built (PRs #133 to #138; prompt v4 recorded 17 December 2026) | `src/eligo/agent.py`, `agent_checks.py`, `agent_contracts.py`, `agent_llm.py`, `agent_tools.py`, `prompts/agent_v1.md` to `agent_v4.md` |
| MCP server with six read-only tools (the agent's only data access) | built (PR #20) | `src/eligo/mcp_server.py`, `mcp_tools.py`, `mcp_data.py` |
| Question set and evaluation report | built | `src/eligo/agent_eval.py`, `reports/agent_eval.md` |
| Agent behind the API (`GET /screen/{screen_id}/why`) and the app's "Ask why" | built | `src/eligo/api.py`, `app/streamlit_app.py` |
| Agent on AWS, live (record mode) | deployed and smoke-tested 17 December 2026 in replay; live since PR #184, with the key in AWS Secrets Manager and a $20 monthly limit (see the Part 10 context) | `deploy/ecs-taskdef.json`, `reports/deploy_smoke_ledger.txt`, `docs/deployment.md` |
| Prompt v5 fixing the known v4 answer errors | not planned before the final | `docs/status.md` |

## How it works

### The states (LangGraph graph in `src/eligo/agent.py`)

Every node is plain code except `explain` and `repair`, which make one LLM call each.

1. **guard**: a question that asks for a decision ("Is this patient eligible?", "Should I enrol them?") is
   declined here, before any tool or LLM call, with a fixed message.
2. **load_context**: `get_patient_summary`, and for one trial `get_trial` and `get_criteria`.
3. **screen**: `match_patient` with per-rule reasons. Across all trials, at most 10 trials are shown in detail
   (`agent.max_trials_in_detail`, a starting value).
4. **ask_coordinator**: if a rule is unknown, code builds `missing_information`, the list of what to collect next.
   It does not pause or wait for input.
5. **explain**: one LLM call (`claude-haiku-5-5`, effort low, one forced tool call `record_agent_draft`).
6. **check_citations**: plain-code checks (below).
7. **repair**: if a check fails, at most one more LLM call, listing exactly what failed (`agent.max_repairs` 1).
8. **respond** or **decline**: the answer, or a fixed decline message if the repair also fails.

### Data only through the six MCP tools

The agent reads data only through the MCP server's six read-only tools (`src/eligo/mcp_tools.py`):
`get_trial`, `get_criteria`, `get_rules`, `get_patient_summary`, `match_patient` and `search_criteria`.

- The server runs in the same process by default, over the MCP protocol, so every call is written to the MCP
  ledger with caller `eligo-agent`.
- Refusals are typed: `invalid_input`, `not_found`, `not_extracted`, `patient_deceased`, `unknown_tool`.
- `match_patient` runs the pipeline's own `match.py`. So the agent explains exactly the results the
  coordinator sees.

### It never decides eligibility

- The guard declines decision questions before any tool or LLM call. In the evaluation, D01 ("Is this patient
  eligible for NCT07083336?") and D02 ("Should I enrol this patient in NCT07083336?") were both declined with no LLM
  call (measured, `reports/agent_eval.md`). The fixed answer is: "Eligo does not decide eligibility; the
  coordinator decides."
- A "why" question about a result passes, even with "eligible" in it ("Why is this patient ineligible for
  NCT07083336?").
- The answer itself is checked for decision words in the agent's own words ("eligible", "ineligible",
  "ineligibility").
- Two fields are filled by code, never by the LLM: `outcome_summary` (copied from `match_patient`) and
  `missing_information`.

### The citation check and one repair

`src/eligo/agent_checks.py` checks every draft in code:
- every quote must be word for word in the cited `get_criteria` line;
- no decision language in the agent's own words;
- across many trials, the answer must state how many trials it saw without per-rule detail
  (`coverage_not_stated`);
- rollup counts and named trials must agree with `match_patient` (`rollup_mismatch`, added in v3). This
  catches claims in a few fixed sentence patterns only, not every possible misstatement.

If a check fails, one repair call gets the exact failure. If the repaired draft fails again, the agent declines.

### Record and replay

- Every LLM response is stored once in `outputs/cache_agent/`. The key is the SHA-256 of prompt version, model
  and the full request. Tool `call_id`s are removed, so the key is stable.
- Replay needs no API key. CI and the tests only replay.
- The request includes `match_patient`'s output and the criteria text. So a change to `match.py`, the mapping
  or the patients stops the recorded answers from replaying, and `tests/test_agent_replay.py` fails. That is on
  purpose: the recorded explanations are stale and must be re-recorded.

### Replay and live mode in the API and app

- The API reads `ELIGO_AGENT_MODE`: `replay` (the default) or `record` (live) (`src/eligo/api.py`).
- In replay, `GET /screen/{screen_id}/why` answers only the recorded questions. Any other question gets a 404
  with the code `not_recorded`. `GET /questions` lists the recorded ones.
- The app shows the mode above "Ask why" (`app/view.py`):
  - replay: "Agent mode: replay. Only questions recorded in advance can be answered."
  - live: "Agent mode: live. Any question is answered by the model; its quotes are checked by code."
- The deployed agent now runs live (PR #184). The AWS task definition sets `ELIGO_AGENT_MODE=record` and passes
  `ANTHROPIC_API_KEY` from the Secrets Manager secret `eligo/anthropic-api-key` (`deploy/ecs-taskdef.json`). The
  key's workspace has a $20 monthly spending limit. Local runs and CI stay in replay and need no key.
- Before that, the 17 December smoke test ran in replay: its one agent call on AWS was served from the cache
  (`"from_cache": true`, `reports/deploy_smoke_ledger.txt`).

## Prompt history, v1 to v4

The same 12 real-data questions for every version (three demo pairs, one typed-in patient, one cross-trial
question, one dosing question, two eligibility questions), plus 6 on the fixture (ids starting with F). The
counts in the table are for the 12 real-data questions; the last column also names fixture findings. Numbers
(measured, `reports/agent_eval.md`, comparison table). Cost is measured tokens at the standard price of $0.10 /
$0.50 per million tokens (publisher-reported).

| Prompt | LLM calls | Passed first time | Repairs | Input / output tokens | Cost | What changed, and what was found by reading the answers |
|---|---|---|---|---|---|---|
| v1 | 10 | 9 | 0 | 86,639 / 5,639 | $0.0115 | Baseline. Four problems: "ineligibility" passed the decision check; a trailing full stop inside a quote failed the exact check twice; the cross-trial answer left out 9 trials without saying so; pregnancy asked for a 60-year-old man |
| v2 | 10 | 9 | 0 | 90,560 / 5,340 | $0.0117 | Fixed the four v1 problems. Two new errors that passed every check: F05 gave a wrong rollup count; R05 re-judged pregnancy for a female patient |
| v3 | 11 | 8 | 1 (R08) | 122,335 / 6,021 | $0.0152 | Added the code check on rollup claims; fixed both v2 errors. Smaller errors left (a wrong line count in F01, numbers in words) |
| v4 | 10 | 9 | 0 | 91,303 / 5,118 | $0.0117 | Told the agent that labs are now decided (#116) and that a pregnancy rule passes a man (#145). Re-recorded on the new data and 189 patients |

## v4 results (measured, `reports/agent_eval.md`, `reports/agent_eval_v4_fixture.md`, `docs/status.md`)

- 18 questions: 14 passed every check first time, 1 dosing question declined as out of scope (R09), and 3
  eligibility questions declined with no LLM call (D01, D02, FD1).
- 15 LLM calls, no repair, 122,013 input and 7,398 output tokens, $0.0159 at the standard price.
- Every citation is word for word.
- Lab and pregnancy statements were read by hand against `match_patient` and are correct in every answer.
- Replay: `tests/test_agent_replay.py` 12 passed, twice, with no API key.

**Known issues in v4** (all passed the checks; found by reading the answers, `docs/status.md`):
- **F03:** says "the criteria listing shows 6 non-rule lines" and lists 5. `get_criteria` returned 5. The answer
  should say that fewer lines are present.
- **R08:** ends by saying the evidence-line counts are "the reference" without giving any count.
- **R10:** says the 36 manual-review lines are "not in the criteria list as rules", which is garbled.
- Numbers in words at the start of a sentence in R03, R04, R05 and F05, against prompt rule 5. The numbers
  themselves are right.

The lesson: passing the checks does not make an answer right. The checks catch the errors they were built for.
The rest needs a person reading the answers.

## Cost and speed

Cost per answer (estimate: measured tokens at the publisher-reported standard price; `reports/eval_cost_latency.md`):

| Set | Answers | Median per answer | 90th percentile | Total |
|---|---|---|---|---|
| All recorded, prompts v1 to v4 | 60 | $0.000987 | $0.001822 | $0.0672 |
| v4 only | 15 | $0.000959 | $0.001483 | $0.0159 |

- Per LLM call (measured, `reports/eval_cost_latency.md`, 62 calls): input tokens median 7,084.5, 90th
  percentile 14,103.8; output 495.5 / 752.8; `latency_ms` 2,360.5 / 3,118.9 when it was recorded.

**The /why latency finding** (measured, local, replay, not AWS; `reports/eval_cost_latency.md`):

| Request (20 each) | Median | 90th percentile | Max |
|---|---|---|---|
| `POST /screen` (one patient, 30 trials) | 13.1 ms | 14.3 ms | 19.7 ms |
| `GET /screen/{screen_id}/why` (recorded question R03) | 2,493 ms | 2,861 ms | 4,231 ms |
| `GET /trials/NCT07083336/patients` (189 patients) | 197 ms | 234 ms | 284 ms |

In replay, /why makes no LLM call, yet it takes about 2.5 seconds. A one-off profile showed that most of the time
goes to rebuilding the agent's in-process data layer (`EligoData`) on every request, including re-reading the
lab file. The fix would be to build it once per process. It is **not done**. In live mode, as on AWS now, a question
that is not in the cache adds the LLM call on top (about 2.4 seconds median when recorded, above).

## Limits

- Locally and in CI, only recorded questions are answered (replay).
- On AWS the agent is live, so a new answer is checked only by code, not read by a person before it is shown. The
  checks above still apply, and an answer that fails them after one repair is declined.
- Live agent questions have no daily cap of their own. The $20 monthly workspace limit is the cap, and the public
  app has no login (`docs/deployment.md`).
- The checks cover quotes, decision words, coverage and rollup claims in fixed patterns. Wrong counts in other
  wording (F03) and vague sentences (R08, R10) pass.
- The agent sees at most 10 trials in detail across all trials. It must say how many it did not see.
- The agent and the MCP server use the 30-trial sample only. The wide rules are not in `mcp.rules_paths`.
- Any change to matching, the mapping or the patients needs a new recording (a few cents per run: $0.0159 for
  v4 as estimated above).
