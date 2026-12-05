import asyncio
import logging
from datetime import datetime, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.core.config import settings
from app.db.database import SessionLocal
from app.models.monitored_api import MonitoredApi
from app.models.api_check import ApiCheck
from app.services.monitoring_service import run_check_for_api
from app.cache.client import redis_client

logger = logging.getLogger("monitoring.scheduler")

scheduler = AsyncIOScheduler()

TICK_INTERVAL_SECONDS = 10
MAX_CONCURRENT_CHECKS = 10


def _get_last_checked_at(db, api_id: int) -> datetime | None:
    last_check = (
        db.query(ApiCheck)
        .filter(ApiCheck.api_id == api_id)
        .order_by(ApiCheck.checked_at.desc())
        .first()
    )
    if not last_check or not last_check.checked_at:
        return None
    checked_at = last_check.checked_at
    if checked_at.tzinfo is None:
        checked_at = checked_at.replace(tzinfo=timezone.utc)
    return checked_at


def _is_due(api: MonitoredApi, last_checked_at: datetime | None) -> bool:
    if last_checked_at is None:
        return True

    now = datetime.now(timezone.utc)
    elapsed = (now - last_checked_at).total_seconds()
    return elapsed >= api.monitoring_interval


async def _safe_run_check(semaphore: asyncio.Semaphore, api_id: int):
    async with semaphore:
        db = SessionLocal()
        try:
            api = db.query(MonitoredApi).filter(MonitoredApi.id == api_id, MonitoredApi.active == True).first()  # noqa: E712
            if api:
                await run_check_for_api(db, api)
        except Exception as e:
            logger.error(f"Scheduled check failed for API id={api_id}: {e}")
        finally:
            db.close()


async def run_due_checks():
    """
    Runs every TICK_INTERVAL_SECONDS. Uses Redis distributed lock
    to prevent duplicate checks across multi-worker deployments.
    Executes due checks concurrently bounded by a semaphore.
    """
    # 1. Distributed lock attempt
    try:
        acquired = await redis_client.set("scheduler:master_lock", "locked", nx=True, ex=8)
        if not acquired:
            return  # Another worker is already executing this tick
    except Exception as exc:
        if getattr(settings, "environment", "development") == "production":
            logger.error(
                f"Redis unavailable for scheduler master lock in production ({type(exc).__name__}); "
                "skipping tick to prevent duplicate multi-instance monitoring jobs."
            )
            return
        logger.warning(f"Redis unavailable for scheduler master lock ({type(exc).__name__}); running locally in non-production mode.")

    db = SessionLocal()
    due_api_ids = []
    try:
        active_apis = db.query(MonitoredApi).filter(MonitoredApi.active == True).all()  # noqa: E712
        for api in active_apis:
            last_checked = _get_last_checked_at(db, api.id)
            if _is_due(api, last_checked):
                due_api_ids.append(api.id)
    finally:
        db.close()

    if not due_api_ids:
        return

    logger.info(f"Running concurrent checks for {len(due_api_ids)} due APIs: {due_api_ids}")
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_CHECKS)
    tasks = [_safe_run_check(semaphore, api_id) for api_id in due_api_ids]
    await asyncio.gather(*tasks, return_exceptions=True)


def start_scheduler():
    scheduler.add_job(
        run_due_checks,
        trigger="interval",
        seconds=TICK_INTERVAL_SECONDS,
        id="monitoring_tick",
        replace_existing=True,
    )
    if not scheduler.running:
        scheduler.start()
        logger.info("Monitoring scheduler started.")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Monitoring scheduler stopped.")
