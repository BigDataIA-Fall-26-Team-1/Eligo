# B6: token cost and latency (Part 10, #125)

Measured 2026-12-17 by `src/eligo/eval_cost_latency.py`, as fixed in `docs/evaluation_plan.md` section 11 (B6). No LLM calls. No target.

Labels: **measured** (read from the named file, or timed here) or **estimate** (tokens times a listed price; the Anthropic Console bill is the authority). 90th percentile: statistics.quantiles(values, n=10, method="inclusive")[8], linear interpolation.

## Extraction: interactive cache

624 entries (measured, `outputs/cache`; files that are not entries, not counted: .gitkeep; recorded 2026-12-02 to 2026-12-02; claude-haiku-5-5 / prompt v1 / effort low: 624).

| per entry | median | 90th percentile | max | label |
|---|---|---|---|---|
| input tokens | 4,012 | 4,060.7 | 4,650 | measured, `outputs/cache` |
| output tokens | 106 | 200 | 735 | measured, `outputs/cache` |
| input + output tokens | 4,127 | 4,244.7 | 5,385 | measured, `outputs/cache` |
| latency_ms | 793 | 1,215 | 349,770 | measured, `outputs/cache` |

Entries without latency_ms: 0. latency_ms is the time of one `messages.create` call when the entry was recorded, including any SDK retries with backoff (`llm.max_retries` in `params.yaml`); 4 of 624 entries took over 10,000 ms (measured), which sets the max.

## Extraction: batch cost per line

From `reports/batch_spend.json`. A batch entry is one line's response. **Estimate:** `estimated_usd` is tokens times `batch.price_per_mtok` in `params.yaml`; the Anthropic Console bill is the authority. **Batch entries have no latency:** the Message Batches API returns results asynchronously, so no per-line time exists.

| run | scope | collected | lines (entries written) | succeeded / errored | estimated USD | USD per line (estimate) | input / output / cache-read tokens per line (measured) |
|---|---|---|---|---|---|---|---|
| 1 | wide (no scope in the file: the default, wide) | 2026-12-13 | 20 | 20 / 0 | 0.0015 | $0.000075 | 261 / 108 / 3,587 |
| 2 | wide (no scope in the file: the default, wide) | 2026-12-13 | 131,496 | 131,496 / 0 | 8.0024 | $0.000061 | 253 / 117 / 3,776 |
| 3 | chia | 2026-12-16 | 11,652 | 11,652 / 0 | 0.7045 | $0.000060 | 245 / 117 / 3,776 |

| scope | lines | estimated USD | USD per line (estimate) |
|---|---|---|---|
| wide | 131,516 | 8.0039 | $0.000061 |
| chia | 11,652 | 0.7045 | $0.000060 |

## Agent: per call and per answer

From `outputs/cache_agent`: 62 calls (measured; models: claude-haiku-5-5 62). The cache holds every recorded prompt version, and each version's real and fixture question sets. An answer is a first call plus its repair calls. Questions the guard declines make no call and cost nothing; they are not in the cache. **Cost is an estimate:** measured tokens times `agent.price_per_mtok` (standard price, $0.10 input and $0.50 output per million tokens, publisher-reported).

| prompt | calls | answers | repair calls | input tokens median / p90 | output tokens median / p90 | latency_ms median / p90 / max | USD per call median / p90 (estimate) | USD per answer median / p90 (estimate) | USD total (estimate) |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 16 | 15 | 1 | 7,013 / 10,417 | 542 / 783 | 2,587.5 / 3,169 / 3,579 | $0.000881 / $0.001433 | $0.001000 / $0.001515 | 0.0160 |
| v2 | 15 | 15 | 0 | 7,407 / 11,459.8 | 536 / 665 | 2,323 / 2,966.4 / 3,293 | $0.001026 / $0.001523 | $0.001026 / $0.001523 | 0.0158 |
| v3 | 16 | 15 | 1 | 7,545.5 / 21,839.5 | 538.5 / 731.5 | 2,549.5 / 3,114.5 / 3,816 | $0.001007 / $0.002593 | $0.000963 / $0.001569 | 0.0195 |
| v4 | 15 | 15 | 0 | 7,499 / 11,379 | 472 / 690.2 | 2,293 / 3,024 / 4,258 | $0.000959 / $0.001483 | $0.000959 / $0.001483 | 0.0159 |
| all | 62 | 60 | 2 | 7,084.5 / 14,103.8 | 495.5 / 752.8 | 2,360.5 / 3,118.9 / 4,258 | $0.000975 / $0.001828 | $0.000987 / $0.001822 | 0.0672 |

Tokens and latency are measured (`outputs/cache_agent`, `response.usage` and `latency_ms`). Prompt-cache tokens in these calls: 0.

## API: local, replay, not AWS

**Local, replay, not AWS.** `src/eligo/api.py` served by uvicorn on 127.0.0.1 in a child process, with `ELIGO_AGENT_MODE=replay` and no `ANTHROPIC_API_KEY` (the agent answers only recorded questions and makes no LLM call). Each time is measured at the client (httpx, one kept-alive connection) from sending the request to the last byte of the response. 20 requests each, one after another, in the order below; none is dropped as a warm-up.

**Machine:** 13th Gen Intel(R) Core(TM) i7-1360P, 16 logical CPUs, 7.6 GiB RAM, Ubuntu 26.04.1 LTS (Linux 6.18.58.1-microsoft-standard-WSL2) (WSL2), Python CPython 3.11.18.

Loaded (from GET /health): snapshot 20261201T0531Z, 30 extracted trials, 274 rules, 189 living patients. The server answered /health 2.6 s after start (data loaded once at start; measured).

| request | n | median ms | 90th percentile ms | max ms | first request ms | what each response held |
|---|---|---|---|---|---|---|
| `POST /screen {"patient_id": "08917fa9-c6ca-7569-27d5-b655cb688998"} (every extracted trial)` | 20 | 13.1 | 14.3 | 19.7 | 19.7 | 30 trials in each response |
| `GET /screen/{screen_id}/why?question=...&nct_id=NCT07083336` | 20 | 2,493 | 2,861 | 4,231 | 4,231 | recorded question R03 (why_excluded): "Why was this patient excluded from NCT07083336?"; one screen_id from an untimed POST /screen for 08917fa9 and NCT07083336; declined: False |
| `GET /trials/NCT07083336/patients` | 20 | 197 | 234 | 284 | 283 | 189 living patients in each response |

In replay no LLM call is made. A one-off profile (cProfile, not part of this script) showed that most of a GET /why request is spent building the agent's in-process MCP data layer again for each request (`EligoData`, which re-reads the patient lab file); POST /screen reuses the data loaded at start. In record mode each LLM call would add its own latency (see the agent table).

All times measured here. On AWS (planned, Part 9) network, container size and cold starts would change them.

## Provenance

Git HEAD when measured: 6eb66bb. `reports/batch_spend.json` last commit: 95bbcd9 (clean). The two caches are committed to Git (one JSON file per entry).
