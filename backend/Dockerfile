# syntax=docker/dockerfile:1.7
# One image runs the API, the Celery worker and the bootstrap job; only the command differs.

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

WORKDIR /app

# 1. Dependencies (cached layer), from the lockfile, without dev tools.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project

# 2. AI models (~150 MB), baked into the image so no container downloads them at runtime.
#    Cached layer: only re-runs if the model names change.
ARG EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
ARG RERANKER_MODEL=Xenova/ms-marco-MiniLM-L-6-v2
ENV MODEL_CACHE_DIR=/opt/models \
    EMBEDDING_MODEL=$EMBEDDING_MODEL \
    RERANKER_MODEL=$RERANKER_MODEL
COPY scripts/download_models.py /tmp/download_models.py
RUN python /tmp/download_models.py "$MODEL_CACHE_DIR" "$EMBEDDING_MODEL" "$RERANKER_MODEL" \
    && chmod -R a+rX "$MODEL_CACHE_DIR"

# 3. Application code.
COPY . .

RUN useradd --create-home --uid 1000 app && chown -R app:app /app
USER app

EXPOSE 8000
# $PORT is set by Railway/Render; defaults to 8000 locally.
# Set RUN_BOOTSTRAP_ON_START=true where the host has no pre-deploy command (Render free).
CMD ["sh", "scripts/start.sh"]
