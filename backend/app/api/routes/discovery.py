from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_verified_user
from app.cache.rate_limiter import check_rate_limit
from app.db.database import get_db
from app.models.discovery import (
    ConfidenceLevel,
    ConnectedRepository,
    DeploymentEnvironment,
    DiscoveredEndpoint,
    EndpointMonitorLink,
    EndpointVersion,
    RepositoryScan,
    ScanStatus,
)
from app.models.user import User, UserRole
from app.schemas.discovery import (
    BulkMonitorRequest,
    DiscoveredEndpointOut,
    EndpointConfigurationRequest,
    EndpointMonitorCreateRequest,
    EndpointTestRequest,
    EndpointVersionOut,
    RepositoryScanOut,
)
from app.services import discovery_service, repository_service

router = APIRouter(prefix="/api/discovery", tags=["API Discovery"])


@router.get("/stats")
def get_discovery_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns real discovery and monitoring coverage statistics for the Dashboard."""
    repo_query = db.query(ConnectedRepository)
    if getattr(current_user, "role", None) != UserRole.ADMIN:
        repo_query = repo_query.filter(ConnectedRepository.user_id == current_user.id)
    repos = repo_query.all()
    repo_ids = [r.id for r in repos]

    if not repo_ids:
        return {
            "total_repositories": 0,
            "total_discovered_endpoints": 0,
            "total_monitored_endpoints": 0,
            "monitoring_coverage_percent": 0.0,
            "requires_configuration_count": 0,
            "pending_review_count": 0,
            "latest_sync_at": None,
            "recent_endpoints": [],
            "recent_changes": [],
        }

    endpoints = (
        db.query(DiscoveredEndpoint)
        .filter(DiscoveredEndpoint.repository_id.in_(repo_ids))
        .order_by(DiscoveredEndpoint.discovered_at.desc())
        .all()
    )
    ep_ids = [e.id for e in endpoints]
    monitored_ep_ids = set()
    if ep_ids:
        links = db.query(EndpointMonitorLink.discovered_endpoint_id).filter(
            EndpointMonitorLink.discovered_endpoint_id.in_(ep_ids)
        ).all()
        monitored_ep_ids = {row[0] for row in links}

    total_eps = len(endpoints)
    total_monitored = len(monitored_ep_ids)
    coverage = round((total_monitored / total_eps) * 100, 1) if total_eps > 0 else 0.0
    requires_cfg = sum(1 for e in endpoints if e.requires_configuration and e.id not in monitored_ep_ids)
    pending_review = sum(1 for e in endpoints if e.confidence == ConfidenceLevel.LOW or not e.monitoring_eligible)

    latest_sync = max((r.last_scan_at for r in repos if r.last_scan_at), default=None)
    repo_map = {r.id: r for r in repos}

    recent_changes_rows = []
    if ep_ids:
        rows = (
            db.query(EndpointVersion, DiscoveredEndpoint)
            .join(DiscoveredEndpoint, EndpointVersion.discovered_endpoint_id == DiscoveredEndpoint.id)
            .filter(DiscoveredEndpoint.repository_id.in_(repo_ids))
            .order_by(EndpointVersion.changed_at.desc())
            .limit(8)
            .all()
        )
        for v, ep in rows:
            recent_changes_rows.append({
                "id": v.id,
                "endpoint_id": ep.id,
                "repository_name": repo_map[ep.repository_id].full_name,
                "http_method": ep.http_method,
                "path": ep.path,
                "change_type": v.change_type.value if hasattr(v.change_type, "value") else str(v.change_type),
                "commit_sha": v.commit_sha,
                "changed_at": v.changed_at,
            })

    return {
        "total_repositories": len(repos),
        "total_discovered_endpoints": total_eps,
        "total_monitored_endpoints": total_monitored,
        "monitoring_coverage_percent": coverage,
        "requires_configuration_count": requires_cfg,
        "pending_review_count": pending_review,
        "latest_sync_at": latest_sync,
        "recent_endpoints": [
            discovery_service.serialize_endpoint(db, ep, repo_map[ep.repository_id])
            for ep in endpoints[:6]
        ],
        "recent_changes": recent_changes_rows,
    }


@router.get("/endpoints")
def list_discovered_endpoints(
    repository_id: int | None = None,
    framework: str | None = None,
    http_method: str | None = None,
    confidence: str | None = None,
    monitoring_status: str | None = None,  # MONITORED | UNMONITORED | ELIGIBLE
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo_query = db.query(ConnectedRepository)
    if getattr(current_user, "role", None) != UserRole.ADMIN:
        repo_query = repo_query.filter(ConnectedRepository.user_id == current_user.id)
    repos = repo_query.all()
    repo_map = {r.id: r for r in repos}
    repo_ids = list(repo_map.keys())

    if not repo_ids:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    q = db.query(DiscoveredEndpoint).filter(DiscoveredEndpoint.repository_id.in_(repo_ids))
    if repository_id is not None:
        if repository_id not in repo_map:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to repository.")
        q = q.filter(DiscoveredEndpoint.repository_id == repository_id)
    if framework:
        q = q.filter(DiscoveredEndpoint.framework.ilike(f"%{framework}%"))
    if http_method:
        q = q.filter(DiscoveredEndpoint.http_method == http_method.upper())
    if confidence:
        try:
            q = q.filter(DiscoveredEndpoint.confidence == ConfidenceLevel(confidence.upper()))
        except ValueError:
            pass
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (DiscoveredEndpoint.path.ilike(term))
            | (DiscoveredEndpoint.operation_name.ilike(term))
            | (DiscoveredEndpoint.summary.ilike(term))
        )

    all_matching = q.order_by(DiscoveredEndpoint.discovered_at.desc()).all()
    serialized = [discovery_service.serialize_endpoint(db, ep, repo_map[ep.repository_id]) for ep in all_matching]

    if monitoring_status == "MONITORED":
        serialized = [s for s in serialized if s["is_monitored"]]
    elif monitoring_status == "UNMONITORED":
        serialized = [s for s in serialized if not s["is_monitored"]]
    elif monitoring_status == "ELIGIBLE":
        serialized = [s for s in serialized if s["monitoring_eligible"] and not s["is_monitored"]]

    total = len(serialized)
    start = (page - 1) * page_size
    end = start + page_size
    return {"items": serialized[start:end], "total": total, "page": page, "page_size": page_size}


@router.get("/endpoints/{endpoint_id}", response_model=DiscoveredEndpointOut)
def get_discovered_endpoint(
    endpoint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ep, repo = discovery_service.get_owned_endpoint_or_404(db, current_user, endpoint_id)
    return discovery_service.serialize_endpoint(db, ep, repo)


@router.get("/endpoints/{endpoint_id}/history", response_model=list[EndpointVersionOut])
def get_endpoint_history(
    endpoint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ep, _ = discovery_service.get_owned_endpoint_or_404(db, current_user, endpoint_id)
    return (
        db.query(EndpointVersion)
        .filter(EndpointVersion.discovered_endpoint_id == ep.id)
        .order_by(EndpointVersion.changed_at.desc())
        .all()
    )


@router.patch("/endpoints/{endpoint_id}/configuration", response_model=DiscoveredEndpointOut)
def update_endpoint_configuration(
    endpoint_id: int,
    payload: EndpointConfigurationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    ep, repo = discovery_service.get_owned_endpoint_or_404(db, current_user, endpoint_id)
    cfg = dict(ep.custom_config or {})
    updates = payload.model_dump(exclude_unset=True)
    cfg.update(updates)
    ep.custom_config = cfg
    db.commit()
    db.refresh(ep)
    return discovery_service.serialize_endpoint(db, ep, repo)


@router.post("/endpoints/{endpoint_id}/test")
async def test_endpoint_connection(
    endpoint_id: int,
    payload: EndpointTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    await check_rate_limit(f"rate_limit:ep_test:{current_user.id}:{endpoint_id}", max_requests=10, window_seconds=60)
    ep, repo = discovery_service.get_owned_endpoint_or_404(db, current_user, endpoint_id)

    env = None
    if payload.environment_id is not None:
        env = (
            db.query(DeploymentEnvironment)
            .filter(DeploymentEnvironment.id == payload.environment_id, DeploymentEnvironment.repository_id == repo.id)
            .first()
        )
        if not env:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment environment not found.")

    return await discovery_service.test_discovered_endpoint(
        db=db,
        ep=ep,
        repo=repo,
        env=env,
        base_url_override=payload.base_url,
        path_params=payload.path_params,
        query_params=payload.query_params,
        extra_headers=payload.headers,
        request_body=payload.request_body,
        expected_status_code=payload.expected_status_code,
        authorize_unsafe_method=payload.authorize_unsafe_method,
    )


@router.post("/endpoints/{endpoint_id}/monitor")
def create_monitor_for_endpoint(
    endpoint_id: int,
    payload: EndpointMonitorCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    ep, repo = discovery_service.get_owned_endpoint_or_404(db, current_user, endpoint_id)
    env = (
        db.query(DeploymentEnvironment)
        .filter(DeploymentEnvironment.id == payload.environment_id, DeploymentEnvironment.repository_id == repo.id)
        .first()
    )
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment environment not found.")

    api, created = discovery_service.create_monitor_from_endpoint(
        db=db,
        user=current_user,
        ep=ep,
        repo=repo,
        env=env,
        monitoring_interval=payload.monitoring_interval,
        timeout=payload.timeout,
        expected_status_code=payload.expected_status_code,
        failure_threshold=payload.failure_threshold,
        latency_threshold_ms=payload.latency_threshold_ms,
        authorize_unsafe_method=payload.authorize_unsafe_method,
    )
    return {"monitored_api_id": api.id, "created": created, "name": api.name, "url": api.url}


@router.post("/bulk-monitor")
def bulk_create_monitors(
    payload: BulkMonitorRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    """Idempotently creates monitors for multiple discovered endpoints, reporting partial failures clearly."""
    env = db.query(DeploymentEnvironment).filter(DeploymentEnvironment.id == payload.environment_id).first()
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment environment not found.")

    repo = repository_service.get_owned_repository_or_404(db, current_user, env.repository_id)

    created_items = []
    existing_items = []
    failed_items = []

    for ep_id in payload.endpoint_ids:
        try:
            ep, ep_repo = discovery_service.get_owned_endpoint_or_404(db, current_user, ep_id)
            if ep_repo.id != repo.id:
                failed_items.append({"endpoint_id": ep_id, "error": "Endpoint belongs to a different repository."})
                continue
            api, created = discovery_service.create_monitor_from_endpoint(
                db=db,
                user=current_user,
                ep=ep,
                repo=repo,
                env=env,
                monitoring_interval=payload.monitoring_interval,
                timeout=payload.timeout,
                failure_threshold=payload.failure_threshold,
                latency_threshold_ms=payload.latency_threshold_ms,
                authorize_unsafe_method=payload.authorize_unsafe_method,
            )
            entry = {"endpoint_id": ep_id, "monitored_api_id": api.id, "name": api.name, "url": api.url}
            if created:
                created_items.append(entry)
            else:
                existing_items.append(entry)
        except HTTPException as exc:
            failed_items.append({"endpoint_id": ep_id, "error": exc.detail})
        except Exception as exc:
            failed_items.append({"endpoint_id": ep_id, "error": str(exc)})

    return {
        "created_count": len(created_items),
        "already_monitored_count": len(existing_items),
        "failed_count": len(failed_items),
        "created": created_items,
        "already_monitored": existing_items,
        "failed": failed_items,
    }


@router.get("/scans/{scan_id}", response_model=RepositoryScanOut)
def get_scan_status(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scan = db.query(RepositoryScan).filter(RepositoryScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found.")
    repository_service.get_owned_repository_or_404(db, current_user, scan.repository_id)
    return scan


@router.post("/scans/{scan_id}/cancel", response_model=RepositoryScanOut)
def cancel_scan(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    scan = db.query(RepositoryScan).filter(RepositoryScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found.")
    repository_service.get_owned_repository_or_404(db, current_user, scan.repository_id)

    if scan.status in (ScanStatus.QUEUED, ScanStatus.RUNNING):
        scan.status = ScanStatus.CANCELLED
        scan.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(scan)
        task = repository_service._active_scan_tasks.get(scan_id)
        if task and not task.done():
            task.cancel()
    return scan
