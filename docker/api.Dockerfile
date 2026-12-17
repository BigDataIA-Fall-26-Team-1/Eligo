# Part 9: the API container (FastAPI, the LangGraph agent, and the MCP server inside the same process).
# Build from the repo root:   docker build -f docker/api.Dockerfile --target full -t eligo-api:dev .
# What the build may see is limited by .dockerignore (no data/vocab, no .env, no wide-sample outputs).

# ---- deps: Python and only the packages this container imports ----
FROM python:3.11-slim AS deps
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt docker/requirements-api.in /tmp/req/
# The .in file names the packages; requirements.txt (as constraints, -c) gives every version.
RUN pip install -r /tmp/req/requirements-api.in -c /tmp/req/requirements.txt \
 && useradd --create-home --uid 10001 eligo

# ---- ci: code without data; GitHub builds this on every pull request to catch a missing package ----
FROM deps AS ci
COPY params.yaml ./
COPY src/ src/
RUN PYTHONPATH=src python -c "import eligo.agent, eligo.mcp_server; print('imports ok')"

# ---- full: the image that runs on ECS ----
FROM deps AS full
# Data first: it changes rarely, so a code-only change rebuilds only the small layers after it.
COPY data/flat/20261201T0531Z/ data/flat/20261201T0531Z/
COPY data/rules/20261201T0531Z/ data/rules/20261201T0531Z/
COPY data/patients/csv/ data/patients/csv/
COPY reports/manifest.json reports/coverage.csv reports/
# GET /evidence (Part 8) reads these five
COPY reports/reconcile.json reports/audit_flatten.json reports/extract_stats.json reports/extract_stats_wide.json reports/agreement.csv reports/
COPY mappings/ mappings/
# Every prompt file: the agent's (params.yaml agent.prompt_version, v4 after PR #158) and the
# extraction prompt (llm.prompt_version) read by POST /trials/{nct_id}/extract.
COPY prompts/ prompts/
COPY outputs/cache_agent/ outputs/cache_agent/
COPY params.yaml ./
COPY src/ src/
COPY docker/entrypoint.sh docker/
# Only two folders are writable: the agent cache (live mode adds answers) and outputs/ledger (ledgers, decisions).
RUN mkdir -p outputs/ledger \
 && chown -R eligo:eligo outputs/cache_agent outputs/ledger
USER eligo
EXPOSE 8000
# The start script copies ledger rows to the container output (CloudWatch), then runs CMD.
ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
# Agreed with Part 8: src/eligo/api.py, FastAPI object "app", port 8000, GET /health.
# Live mode on ECS: ELIGO_AGENT_MODE=record and ANTHROPIC_API_KEY (from Secrets Manager); without them: replay.
CMD ["uvicorn", "eligo.api:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
