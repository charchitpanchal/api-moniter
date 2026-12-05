import asyncio
import logging
from collections import defaultdict
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.monitored_api import MonitoredApi
from app.monitoring.retry import check_with_retries
from app.repositories import check_repository
from app.services import incident_service
from app.cache import cache
from app.cache.client import redis_client

logger = logging.getLogger("monitoring.service")

# In-memory per-API locks to prevent concurrent checks within the same process
_api_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


async def run_check_for_api(db: Session, api: MonitoredApi, is_manual: bool = False):
    """
    Executes a health check for the given API, preventing overlapping checks
    between concurrent scheduler ticks and manual user triggers.
    """
    lock = _api_locks[api.id]

    if lock.locked():
        if not is_manual:
            logger.info(f"Skipping scheduled check for API {api.id}; check already running.")
            return None
        try:
            await asyncio.wait_for(lock.acquire(), timeout=10.0)
            lock.release()
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A check is already in progress for this monitor. Please wait a moment.",
            )

    async with lock:
        redis_lock_key = f"lock:api_check:{api.id}"
        has_redis_lock = False
        try:
            has_redis_lock = bool(await redis_client.set(redis_lock_key, "1", nx=True, ex=30))
            if not has_redis_lock:
                if not is_manual:
                    logger.info(f"Skipping check for API {api.id}; cross-worker lock held.")
                    return None
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A check is already in progress for this monitor. Please wait a moment.",
                )
        except HTTPException:
            raise
        except Exception as exc:
            if not is_manual and getattr(settings, "environment", "development") == "production":
                logger.error(f"Redis lock unavailable for API {api.id} in production ({type(exc).__name__}); skipping scheduled check.")
                return None  # Fail closed in production to prevent duplicate checks across instances

        try:
            result, attempts = await check_with_retries(api)
            check = check_repository.create_check(db, api.id, result)

            if result.success:
                await incident_service.handle_successful_check(db, api)
            else:
                await incident_service.handle_failed_check(db, api, result.error_message, result.response_time)

            await cache.invalidate_status(api.id)
            return check
        finally:
            if has_redis_lock:
                try:
                    await redis_client.delete(redis_lock_key)
                except Exception:
                    pass
