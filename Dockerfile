FROM ghcr.io/astral-sh/uv:0.14.0-python3.13-trixie-slim AS builder
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-install-project
COPY README.md LICENSE ./
COPY src src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-editable
COPY data/raw data/raw
COPY data/changes.json data/changes.json
RUN .venv/bin/mewgenics-ingest build

# The virtual environment points to the interpreter of the builder, so both stages must match.
FROM python:3.13-slim-trixie
RUN useradd --system --uid 999 --no-create-home app
WORKDIR /app
COPY --from=builder /app/.venv .venv
COPY --from=builder /app/data/mewgenics.sqlite data/mewgenics.sqlite
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8000
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s CMD ["python", "-c", \
    "import os, urllib.request as r; r.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"]
CMD ["sh", "-c", "exec uvicorn --no-access-log --factory mewgenics_api.app:create_app --host 0.0.0.0 --port $PORT"]
