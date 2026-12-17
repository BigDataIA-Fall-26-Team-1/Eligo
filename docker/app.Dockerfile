# Part 9: the app container (Streamlit). It holds no data: every number comes from the API over HTTP (issue #54).
# Build from the repo root:   docker build -f docker/app.Dockerfile --target full -t eligo-app:dev .
# What the build may see is limited by .dockerignore; this image copies only app/.

# ---- deps: Python and only the packages this container imports ----
FROM python:3.11-slim AS deps
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt docker/requirements-app.in /tmp/req/
# The .in file names the packages; requirements.txt (as constraints, -c) gives every version.
RUN pip install -r /tmp/req/requirements-app.in -c /tmp/req/requirements.txt \
 && useradd --create-home --uid 10001 eligo

# ---- ci: the app code; GitHub builds this on every pull request to catch a missing package ----
FROM deps AS ci
COPY app/ app/
RUN python -c "import sys; sys.path.insert(0, 'app'); import streamlit, httpx, view, api_client; print('imports ok')"

# ---- full: the image that runs on ECS ----
FROM deps AS full
COPY app/ app/
USER eligo
EXPOSE 8501
# The API address comes from ELIGO_API_URL: http://api:8000 in Compose. On ECS the API runs in the same task, so
# the default in app/api_client.py (http://localhost:8000) is right there.
# Health check for Compose and the load balancer: Streamlit's own page /_stcore/health (answers "ok").
# The app writes no ledger, so it needs no start script and no writable folder.
CMD ["streamlit", "run", "app/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
