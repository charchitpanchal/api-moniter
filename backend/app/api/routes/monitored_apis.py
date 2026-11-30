import csv
import io
from typing import List, Optional
from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.database import get_db
from app.api.dependencies import get_current_user, get_verified_user
from app.models.user import User
from app.models.monitored_api import MonitoredApi
from app.schemas.monitored_api import (
    MonitoredApiCreate,
    MonitoredApiUpdate,
    MonitoredApiOut,
    TestConnectionRequest,
    TestConnectionResponse,
)
from app.schemas.api_check import ApiCheckOut
from app.schemas.metrics import ApiMetrics, ApiStatus
from app.schemas.anomaly import AnomalyDetectionResult, AnomalyCheck
from app.services import api_service, monitoring_service, metrics_service
from app.repositories import check_repository
from app.cache.rate_limiter import check_rate_limit
from app.ml.anomaly_detector import detect_anomalies
from app.monitoring.checker import perform_health_check

router = APIRouter(prefix="/api/monitored-apis", tags=["Monitored APIs"])


class BulkActionRequest(BaseModel):
    api_ids: List[int]


@router.post("", response_model=MonitoredApiOut, status_code=status.HTTP_201_CREATED)
async def create_monitored_api(
    payload: MonitoredApiCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    await check_rate_limit(f"rate_limit:create_api:{current_user.id}", max_requests=20, window_seconds=60)
    return api_service.create_monitored_api(db, current_user, payload)


@router.get("", response_model=list[MonitoredApiOut])
def list_monitored_apis(
    page: int = 1,
    page_size: int = 50,
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return api_service.list_monitored_apis(
        db,
        current_user,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/overview/stats")
def get_overview_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Computes live aggregate dashboard overview statistics across all monitors
    owned by the authenticated user.
    """
    from app.models.incident import Incident, IncidentStatus
    from app.models.api_check import ApiCheck

    apis = api_service.list_monitored_apis(db, current_user)
    api_ids = [a.id for a in apis]

    if not api_ids:
        return {
            "total_monitors": 0,
            "healthy_monitors": 0,
            "down_monitors": 0,
            "degraded_monitors": 0,
            "paused_monitors": 0,
            "pending_monitors": 0,
            "overall_uptime": 100.0,
            "average_response_time": 0.0,
            "active_incidents": 0,
            "total_incidents": 0,
            "recent_activity": [],
            "recent_incidents": [],
            "severity_distribution": {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0},
            "status_code_distribution": {},
        }

    # Count statuses
    healthy = 0
    down = 0
    degraded = 0
    paused = 0
    pending = 0

    response_times = []
    total_checks_count = 0
    total_successful_count = 0
    status_code_counts = {}

    for a in apis:
        if not a.active:
            paused += 1
            continue
        last_check = (
            db.query(ApiCheck)
            .filter(ApiCheck.api_id == a.id)
            .order_by(ApiCheck.checked_at.desc())
            .first()
        )
        if not last_check:
            pending += 1
        elif not last_check.success:
            down += 1
        elif last_check.response_time and last_check.response_time > 1500:
            degraded += 1
        else:
            healthy += 1

    # Checks summary across all user's APIs
    recent_checks = (
        db.query(ApiCheck)
        .filter(ApiCheck.api_id.in_(api_ids))
        .order_by(ApiCheck.checked_at.desc())
        .limit(200)
        .all()
    )

    for c in recent_checks:
        total_checks_count += 1
        if c.success:
            total_successful_count += 1
        if c.response_time is not None:
            response_times.append(c.response_time)
        if c.status_code:
            code_str = str(c.status_code)
            status_code_counts[code_str] = status_code_counts.get(code_str, 0) + 1

    overall_uptime = (
        round((total_successful_count / total_checks_count) * 100, 2)
        if total_checks_count > 0
        else 100.0
    )
    avg_rt = (
        round(sum(response_times) / len(response_times), 2)
        if response_times
        else 0.0
    )

    # Incidents summary
    incidents = (
        db.query(Incident)
        .filter(Incident.api_id.in_(api_ids))
        .order_by(Incident.created_at.desc())
        .all()
    )

    active_incidents = sum(
        1 for inc in incidents if inc.status in (IncidentStatus.OPEN, IncidentStatus.INVESTIGATING)
    )

    severity_dist = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for inc in incidents:
        sev = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
        if sev in severity_dist:
            severity_dist[sev] += 1

    return {
        "total_monitors": len(apis),
        "healthy_monitors": healthy,
        "down_monitors": down,
        "degraded_monitors": degraded,
        "paused_monitors": paused,
        "pending_monitors": pending,
        "overall_uptime": overall_uptime,
        "average_response_time": avg_rt,
        "active_incidents": active_incidents,
        "total_incidents": len(incidents),
        "recent_activity": [
            {
                "id": c.id,
                "api_id": c.api_id,
                "status_code": c.status_code,
                "response_time": c.response_time,
                "success": c.success,
                "checked_at": c.checked_at.isoformat(),
            }
            for c in recent_checks[:10]
        ],
        "recent_incidents": [
            {
                "id": inc.id,
                "api_id": inc.api_id,
                "severity": inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity),
                "status": inc.status.value if hasattr(inc.status, "value") else str(inc.status),
                "started_at": inc.started_at.isoformat() if inc.started_at else None,
                "last_error": inc.last_error,
            }
            for inc in incidents[:5]
        ],
        "severity_distribution": severity_dist,
        "status_code_distribution": status_code_counts,
    }


@router.get("/overview/anomalies")
def get_all_overview_anomalies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit_per_api: int = 50,
):
    """
    Runs Isolation Forest anomaly detection across all user monitors and returns detected anomalies
    with API name and metadata.
    """
    apis = api_service.list_monitored_apis(db, current_user)
    all_anomalies = []

    for api in apis:
        checks = check_repository.list_checks_for_api(db, api.id, limit_per_api)
        results = detect_anomalies(checks)
        for check, is_anomaly in results:
            if is_anomaly:
                all_anomalies.append({
                    "api_id": api.id,
                    "api_name": api.name,
                    "api_url": api.url,
                    "check_id": check.id,
                    "checked_at": check.checked_at.isoformat() if check.checked_at else None,
                    "response_time": check.response_time,
                    "status_code": check.status_code,
                    "success": check.success,
                    "is_anomaly": True,
                })

    all_anomalies.sort(key=lambda x: x["checked_at"] or "", reverse=True)
    return {
        "total_anomalies": len(all_anomalies),
        "anomalies": all_anomalies[:100],
    }


@router.post("/test-connection", response_model=TestConnectionResponse)
async def test_connection(
    payload: TestConnectionRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Safely tests an endpoint connection on-demand before creating or updating a monitor.
    Enforces SSRF and timeout bounds.
    """
    await check_rate_limit(f"rate_limit:test_conn:{current_user.id}", max_requests=15, window_seconds=60)
    temp_api = MonitoredApi(
        name="Test Probe",
        url=str(payload.url),
        method=payload.method,
        expected_status_code=payload.expected_status_code,
        timeout=payload.timeout,
        headers=payload.headers,
        request_body=payload.request_body,
    )
    result = await perform_health_check(temp_api)
    return TestConnectionResponse(
        success=result.success,
        status_code=result.status_code,
        response_time=result.response_time,
        error_message=result.error_message,
        timeout=result.timeout,
    )


@router.get("/{api_id}", response_model=MonitoredApiOut)
def get_monitored_api(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return api_service.get_owned_api_or_404(db, current_user, api_id)


@router.put("/{api_id}", response_model=MonitoredApiOut)
def update_monitored_api(
    api_id: int,
    payload: MonitoredApiUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return api_service.update_monitored_api(db, current_user, api_id, payload)


@router.delete("/{api_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitored_api(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_service.delete_monitored_api(db, current_user, api_id)


@router.patch("/{api_id}/enable", response_model=MonitoredApiOut)
def enable_monitoring(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return api_service.set_monitoring_active(db, current_user, api_id, True)


@router.patch("/{api_id}/disable", response_model=MonitoredApiOut)
def disable_monitoring(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return api_service.set_monitoring_active(db, current_user, api_id, False)


@router.post("/{api_id}/check-now", response_model=ApiCheckOut)
async def check_now(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger a single health check against this API right now (throttled)."""
    await check_rate_limit(f"rate_limit:check_now:{current_user.id}:{api_id}", max_requests=6, window_seconds=60)
    api = api_service.get_owned_api_or_404(db, current_user, api_id)
    return await monitoring_service.run_check_for_api(db, api, is_manual=True)


@router.get("/{api_id}/checks", response_model=list[ApiCheckOut])
def get_checks(
    api_id: int,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """View recent check history for this API."""
    api_service.get_owned_api_or_404(db, current_user, api_id)
    return check_repository.list_checks_for_api(db, api_id, min(max(limit, 1), 500))


@router.get("/{api_id}/metrics", response_model=ApiMetrics)
async def get_metrics(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_service.get_owned_api_or_404(db, current_user, api_id)
    return await metrics_service.calculate_metrics(db, api_id)


@router.get("/{api_id}/status", response_model=ApiStatus)
async def get_status(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api = api_service.get_owned_api_or_404(db, current_user, api_id)
    return await metrics_service.get_current_status(db, api)


@router.get("/{api_id}/anomalies", response_model=AnomalyDetectionResult)
def get_anomalies(
    api_id: int,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Runs anomaly detection on this API's recent response times.
    Flags statistically unusual latency, independent of pass/fail status.
    """
    api_service.get_owned_api_or_404(db, current_user, api_id)
    checks = check_repository.list_checks_for_api(db, api_id, limit)
    results = detect_anomalies(checks)

    anomaly_checks = [
        AnomalyCheck(
            check_id=check.id,
            checked_at=check.checked_at,
            response_time=check.response_time,
            status_code=check.status_code,
            success=check.success,
            is_anomaly=is_anomaly,
        )
        for check, is_anomaly in results
        if is_anomaly
    ]

    return AnomalyDetectionResult(
        api_id=api_id,
        total_checks_analyzed=len(checks),
        anomalies_found=len(anomaly_checks),
        anomalies=anomaly_checks,
    )


@router.get("/{api_id}/export-csv")
def export_checks_csv(
    api_id: int,
    limit: int = 500,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Exports check history for this monitor as a CSV file."""
    api = api_service.get_owned_api_or_404(db, current_user, api_id)
    checks = check_repository.list_checks_for_api(db, api_id, limit)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Check ID", "Timestamp (UTC)", "Status Code", "Response Time (ms)", "Success", "Error Message"])
    for c in checks:
        writer.writerow([c.id, c.checked_at.isoformat(), c.status_code, c.response_time, c.success, c.error_message or ""])

    output.seek(0)
    filename = f"monitor_{api_id}_{api.name.replace(' ', '_')}_checks.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/bulk/pause")
def bulk_pause(
    payload: BulkActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = 0
    for api_id in payload.api_ids:
        try:
            api_service.set_monitoring_active(db, current_user, api_id, False)
            count += 1
        except Exception:
            pass
    return {"message": f"Paused {count} monitors", "count": count}


@router.post("/bulk/resume")
def bulk_resume(
    payload: BulkActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = 0
    for api_id in payload.api_ids:
        try:
            api_service.set_monitoring_active(db, current_user, api_id, True)
            count += 1
        except Exception:
            pass
    return {"message": f"Resumed {count} monitors", "count": count}


@router.post("/bulk/delete")
def bulk_delete(
    payload: BulkActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = 0
    for api_id in payload.api_ids:
        try:
            api_service.delete_monitored_api(db, current_user, api_id)
            count += 1
        except Exception:
            pass
    return {"message": f"Deleted {count} monitors", "count": count}
