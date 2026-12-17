# Part 9: the MCP server container (six read-only tools over HTTP; private on AWS, no public address).
# Build from the repo root:   docker build -f docker/mcp.Dockerfile --target full -t eligo-mcp:dev .
# What the build may see is limited by .dockerignore (no data/vocab, no .env, no wide-sample outputs).

# ---- deps: Python and only the packages this container imports ----
FROM python:3.11-slim AS deps
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt docker/requirements-mcp.in /tmp/req/
# The .in file names the packages; requirements.txt (as constraints, -c) gives every version.
RUN pip install -r /tmp/req/requirements-mcp.in -c /tmp/req/requirements.txt \
 && useradd --create-home --uid 10001 eligo

# ---- ci: code without data; GitHub builds this on every pull request to catch a missing package ----
FROM deps AS ci
COPY params.yaml ./
COPY src/ src/
RUN PYTHONPATH=src python -c "import eligo.mcp_server, eligo.mcp_client_demo; print('imports ok')"

# ---- full: the image that runs on ECS ----
FROM deps AS full
# Data first: it changes rarely, so a code-only change rebuilds only the small layers after it.
COPY data/flat/20261201T0531Z/ data/flat/20261201T0531Z/
COPY data/rules/20261201T0531Z/ data/rules/20261201T0531Z/
COPY data/patients/csv/ data/patients/csv/
COPY reports/manifest.json reports/coverage.csv reports/
COPY mappings/ mappings/
COPY params.yaml ./
COPY src/ src/
COPY docker/entrypoint.sh docker/
# Only the ledger folder is writable: the server reads everything else.
RUN mkdir -p outputs/ledger \
 && chown -R eligo:eligo outputs/ledger
USER eligo
EXPOSE 8765
# The start script copies ledger rows to the container output (CloudWatch), then runs CMD.
ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
# HTTP on every address inside the container (--host 0.0.0.0); port 8765 from params.yaml mcp.http_port.
CMD ["python", "src/eligo/mcp_server.py", "--transport", "http", "--host", "0.0.0.0"]
