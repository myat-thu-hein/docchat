#!/bin/sh
# Container entrypoint for single-service hosting (e.g. Render's free plan, which has no
# pre-deploy step): optionally bootstrap (migrate, bucket, demo seed), then serve.
set -e
if [ "${RUN_BOOTSTRAP_ON_START:-false}" = "true" ]; then
  python -m scripts.bootstrap
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 \
  --proxy-headers --forwarded-allow-ips='*'
