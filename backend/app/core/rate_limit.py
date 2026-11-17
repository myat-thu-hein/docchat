"""Fixed-window rate limiting backed by Redis.

Each (scope, client) pair gets a counter that expires after the window. Redis is
shared by every API instance, so the limit holds even with several replicas.
If Redis is down, requests are allowed (fail open) rather than locking everyone out.
"""

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis import get_redis

logger = logging.getLogger(__name__)


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


_memory_counts: dict[str, int] = {}


def _hit_in_memory(redis_key: str) -> int:
    """Single-process fallback (inline mode has exactly one API process, no Redis)."""
    if len(_memory_counts) > 10_000:
        _memory_counts.clear()
    _memory_counts[redis_key] = _memory_counts.get(redis_key, 0) + 1
    return _memory_counts[redis_key]


async def hit(key: str, limit: int, window_seconds: int) -> int | None:
    """Count one request. Returns seconds to wait if over the limit, else None."""
    window = int(time.time() // window_seconds)
    redis_key = f"ratelimit:{key}:{window}"
    if get_settings().background_mode == "inline":
        count = _hit_in_memory(redis_key)
        if count > limit:
            return window_seconds - int(time.time()) % window_seconds
        return None
    try:
        redis = get_redis()
        count = await redis.incr(redis_key)
        if count == 1:
            await redis.expire(redis_key, window_seconds)
    except Exception:
        logger.warning("Rate limiter unavailable; allowing request", exc_info=True)
        return None
    if count > limit:
        return window_seconds - int(time.time()) % window_seconds
    return None


def rate_limit(
    scope: str, limit: Callable[[], int], window_seconds: int = 60
) -> Callable[[Request], Awaitable[None]]:
    """FastAPI dependency limiting requests per client IP for one scope (e.g. "auth")."""

    async def dependency(request: Request) -> None:
        retry_after = await hit(f"{scope}:{client_ip(request)}", limit(), window_seconds)
        if retry_after is not None:
            raise RateLimitedError(
                f"Too many requests. Please wait {retry_after} seconds and try again.",
                details={"retry_after": retry_after},
            )

    return dependency
