import numpy as np
from sqlalchemy.orm import Session
from app.models.api_check import ApiCheck
from app.schemas.metrics import ApiMetrics, ApiStatus
from app.models.monitored_api import MonitoredApi
from app.cache import cache


def _calculate_metrics_from_db(db: Session, api_id: int) -> ApiMetrics:
    checks = db.query(ApiCheck).filter(ApiCheck.api_id == api_id).all()

    total = len(checks)
    if total == 0:
        return ApiMetrics(
            api_id=api_id,
            total_checks=0,
            successful_checks=0,
            failed_checks=0,
            uptime_percentage=0.0,
            error_rate=0.0,
            average_response_time=None,
            min_response_time=None,
            max_response_time=None,
            p50_response_time=None,
            p95_response_time=None,
            p99_response_time=None,
        )

    successful = sum(1 for c in checks if c.success)
    failed = total - successful

    response_times = [c.response_time for c in checks if c.response_time is not None]
    avg_rt = round(float(np.mean(response_times)), 2) if response_times else None
    min_rt = round(float(np.min(response_times)), 2) if response_times else None
    max_rt = round(float(np.max(response_times)), 2) if response_times else None
    p50_rt = round(float(np.percentile(response_times, 50)), 2) if response_times else None
    p95_rt = round(float(np.percentile(response_times, 95)), 2) if response_times else None
    p99_rt = round(float(np.percentile(response_times, 99)), 2) if response_times else None

    uptime_pct = round((successful / total) * 100, 2)
    error_rate = round((failed / total) * 100, 2)

    return ApiMetrics(
        api_id=api_id,
        total_checks=total,
        successful_checks=successful,
        failed_checks=failed,
        uptime_percentage=uptime_pct,
        error_rate=error_rate,
        average_response_time=avg_rt,
        min_response_time=min_rt,
        max_response_time=max_rt,
        p50_response_time=p50_rt,
        p95_response_time=p95_rt,
        p99_response_time=p99_rt,
    )


async def calculate_metrics(db: Session, api_id: int) -> ApiMetrics:
    cached = await cache.get_cached_metrics(api_id)
    if cached is not None:
        return ApiMetrics(**cached)

    metrics = _calculate_metrics_from_db(db, api_id)
    await cache.set_cached_metrics(api_id, metrics.model_dump())
    return metrics


def _get_current_status_from_db(db: Session, api: MonitoredApi) -> ApiStatus:
    if not api.active:
        current_status = "PAUSED"
    else:
        last_check = (
            db.query(ApiCheck)
            .filter(ApiCheck.api_id == api.id)
            .order_by(ApiCheck.checked_at.desc())
            .first()
        )

        if last_check is None:
            current_status = "PENDING"
        elif not last_check.success:
            current_status = "DOWN"
        elif last_check.response_time and last_check.response_time > 1500:
            current_status = "DEGRADED"
        else:
            current_status = "HEALTHY"

    last_check_rec = (
        db.query(ApiCheck)
        .filter(ApiCheck.api_id == api.id)
        .order_by(ApiCheck.checked_at.desc())
        .first()
    )

    return ApiStatus(
        api_id=api.id,
        active=api.active,
        last_check_success=last_check_rec.success if last_check_rec else None,
        last_checked_at=last_check_rec.checked_at.isoformat() if last_check_rec else None,
        current_status=current_status,
    )


async def get_current_status(db: Session, api: MonitoredApi) -> ApiStatus:
    cached = await cache.get_cached_status(api.id)
    if cached is not None:
        return ApiStatus(**cached)

    status_obj = _get_current_status_from_db(db, api)
    await cache.set_cached_status(api.id, status_obj.model_dump())
    return status_obj
