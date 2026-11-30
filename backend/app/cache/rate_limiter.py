import logging
import time
from collections import defaultdict
from fastapi import HTTPException, status
from app.cache.client import redis_client

logger = logging.getLogger("redis.rate_limiter")

# In-memory sliding-window fallback when Redis is temporarily offline
_local_rate_limits: dict[str, list[float]] = defaultdict(list)


def _check_local_fallback(key: str, max_requests: int, window_seconds: int) -> None:
    now = time.time()
    cutoff = now - window_seconds
    timestamps = [t for t in _local_rate_limits[key] if t > cutoff]
    if len(timestamps) >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Try again in {window_seconds} seconds.",
        )
    timestamps.append(now)
    _local_rate_limits[key] = timestamps


async def check_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    """
    Sliding-window rate limiter using Redis INCR + EXPIRE.
    Raises HTTP 429 if the limit is exceeded.
    If Redis is unavailable, falls back to in-memory rate limiting so sensitive endpoints
    (e.g., login, password reset) cannot be brute-forced during Redis outages.
    """
    try:
        current = await redis_client.incr(key)
        if current == 1:
            await redis_client.expire(key, window_seconds)

        if current > max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Try again in {window_seconds} seconds.",
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Redis rate limiter unavailable ({e}); falling back to local memory rate limiting.")
        _check_local_fallback(key, max_requests, window_seconds)
