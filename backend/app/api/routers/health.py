import logging
import time
from typing import Literal

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.storage import check_bucket
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "error", "skipped"]


class HealthResponse(BaseModel):
    status: CheckStatus
    database: CheckStatus
    pgvector: CheckStatus
    redis: CheckStatus
    storage: CheckStatus


async def _check_database(db: AsyncSession) -> tuple[CheckStatus, CheckStatus]:
    try:
        await db.execute(text("SELECT 1"))
        has_vector = await db.scalar(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
        )
        return "ok", "ok" if has_vector else "error"
    except Exception:
        logger.exception("Database health check failed")
        return "error", "error"


async def _check_redis() -> CheckStatus:
    if get_settings().background_mode == "inline":
        return "skipped"  # inline mode doesn't use Redis
    client = aioredis.from_url(get_settings().redis_url, socket_connect_timeout=2)
    try:
        await client.ping()
        return "ok"
    except Exception:
        logger.exception("Redis health check failed")
        return "error"
    finally:
        await client.aclose()


# Checking the bucket is a paid-per-call API request on most S3 providers (Backblaze B2
# allows 2,500 free per day). Hosting platforms and uptime monitors call /health very
# often, so the storage result is reused for a while instead of asking every time.
STORAGE_OK_TTL = 15 * 60
STORAGE_ERROR_TTL = 2 * 60
_storage_cache: dict[str, float | bool] = {}


async def _check_storage() -> CheckStatus:
    now = time.monotonic()
    checked_at = _storage_cache.get("at")
    if checked_at is not None:
        ok = bool(_storage_cache["ok"])
        if now - float(checked_at) < (STORAGE_OK_TTL if ok else STORAGE_ERROR_TTL):
            return "ok" if ok else "error"
    ok = await run_in_threadpool(check_bucket)  # boto3 is synchronous
    _storage_cache.update(at=now, ok=ok)
    return "ok" if ok else "error"


@router.get("/health/live", summary="Liveness check (no database or storage calls)")
async def live() -> dict[str, str]:
    """Cheap check for the hosting platform and uptime monitors: the process is up."""
    return {"status": "ok"}


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health(response: Response, db: AsyncSession = Depends(get_db)) -> HealthResponse:
    database, pgvector = await _check_database(db)
    redis_status = await _check_redis()
    storage = await _check_storage()
    healthy = database == pgvector == storage == "ok" and redis_status != "error"
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if healthy else "error",
        database=database,
        pgvector=pgvector,
        redis=redis_status,
        storage=storage,
    )
