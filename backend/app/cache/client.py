import sys
import asyncio
import redis.asyncio as redis
from app.core.config import settings

if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

redis_client = redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


async def get_redis() -> redis.Redis:
    """FastAPI dependency for injecting the Redis client into routes if needed directly."""
    return redis_client
