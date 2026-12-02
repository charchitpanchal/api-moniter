from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_verified_user
from app.cache.rate_limiter import check_rate_limit
from app.db.database import get_db
from app.models.discovery import (
    ConnectedRepository,
    DeploymentEnvironment,
    DiscoveredEndpoint,
    EndpointVersion,
    GitHubInstallation,
    RepositoryScan,
)
from app.models.user import User, UserRole
from app.schemas.discovery import (
    EnvironmentCreateRequest,
    EnvironmentOut,
    PrivateRepoConnectRequest,
    PublicRepoImportRequest,
    RepositoryOut,
    RepositoryScanOut,
    RepositoryUpdateRequest,
    ScanTriggerRequest,
)
from app.services import discovery_service, repository_service
from app.services.github_client import GitHubClient

router = APIRouter(prefix="/api/repositories", tags=["Repositories"])


@router.post("/import", response_model=RepositoryOut, status_code=status.HTTP_201_CREATED)
async def import_public_repository(
    payload: PublicRepoImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    """Connects a public GitHub repository by URL and optionally queues an initial API discovery scan."""
    await check_rate_limit(f"rate_limit:repo_import:{current_user.id}", max_requests=15, window_seconds=60)
    repo = await repository_service.import_public_repository(
        db=db,
        user=current_user,
        url=payload.url,
        branch=payload.branch,
        backend_directory=payload.backend_directory,
    )
    if payload.auto_scan:
        scan = repository_service.create_scan_record(db, repo, branch=repo.selected_branch, trigger_type="MANUAL")
        repository_service.schedule_background_scan(scan.id)
    return repository_service._serialize_repository(db, repo)


@router.post("/connect-private", response_model=RepositoryOut, status_code=status.HTTP_201_CREATED)
async def connect_private_repository(
    payload: PrivateRepoConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    """Connects an authorized private GitHub repository via a validated GitHub App installation."""
    inst = (
        db.query(GitHubInstallation)
        .filter(
            GitHubInstallation.installation_id == payload.installation_id,
            GitHubInstallation.user_id == current_user.id,
            GitHubInstallation.status == "ACTIVE",
        )
        .first()
    )
    if not inst:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="GitHub App installation not found or not owned by your account.",
        )

    gh = GitHubClient(installation_id=inst.installation_id)
    meta = await gh.get_repository(payload.owner, payload.name)
    default_branch = meta.get("default_branch") or "main"

    repo = ConnectedRepository(
        user_id=current_user.id,
        installation_id=inst.id,
        github_repo_id=meta.get("id") or payload.github_repo_id,
        owner=payload.owner,
        name=payload.name,
        full_name=meta.get("full_name") or f"{payload.owner}/{payload.name}",
        html_url=meta.get("html_url") or f"https://github.com/{payload.owner}/{payload.name}",
        visibility="private" if meta.get("private") else "public",
        default_branch=default_branch,
        selected_branch=payload.branch or default_branch,
        backend_directory=payload.backend_directory.strip("/"),
        language=meta.get("language"),
        sync_enabled=True,
        sync_status="CONNECTED",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    if payload.auto_scan:
        scan = repository_service.create_scan_record(db, repo, branch=repo.selected_branch, trigger_type="MANUAL")
        repository_service.schedule_background_scan(scan.id)

    return repository_service._serialize_repository(db, repo)


@router.get("", response_model=list[RepositoryOut])
def list_repositories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ConnectedRepository)
    if getattr(current_user, "role", None) != UserRole.ADMIN:
        query = query.filter(ConnectedRepository.user_id == current_user.id)
    repos = query.order_by(ConnectedRepository.created_at.desc()).all()
    return [repository_service._serialize_repository(db, r) for r in repos]


@router.get("/{repo_id}", response_model=RepositoryOut)
def get_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    return repository_service._serialize_repository(db, repo)


@router.patch("/{repo_id}", response_model=RepositoryOut)
def update_repository(
    repo_id: int,
    payload: RepositoryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    if payload.selected_branch is not None:
        repo.selected_branch = payload.selected_branch.strip()
    if payload.backend_directory is not None:
        repo.backend_directory = payload.backend_directory.strip("/")
    if payload.sync_enabled is not None:
        repo.sync_enabled = payload.sync_enabled
    if payload.auto_monitor_policy is not None:
        repo.auto_monitor_policy = payload.auto_monitor_policy
    if payload.notification_prefs is not None:
        repo.notification_prefs = payload.notification_prefs
    db.commit()
    db.refresh(repo)
    return repository_service._serialize_repository(db, repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    db.delete(repo)
    db.commit()
    return None


@router.get("/{repo_id}/branches")
async def list_repository_branches(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    gh_inst_id = None
    if repo.installation_id:
        inst = db.query(GitHubInstallation).filter(GitHubInstallation.id == repo.installation_id).first()
        if inst and inst.status == "ACTIVE":
            gh_inst_id = inst.installation_id
    gh = GitHubClient(installation_id=gh_inst_id)
    branches = await gh.list_branches(repo.owner, repo.name)
    return [{"name": b["name"], "sha": (b.get("commit") or {}).get("sha")} for b in branches]


@router.post("/{repo_id}/scan", response_model=RepositoryScanOut, status_code=status.HTTP_202_ACCEPTED)
async def trigger_repository_scan(
    repo_id: int,
    payload: ScanTriggerRequest = ScanTriggerRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    await check_rate_limit(f"rate_limit:repo_scan:{current_user.id}:{repo_id}", max_requests=10, window_seconds=60)
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)

    if payload.use_ai_fallback and not payload.ai_opt_in_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit opt-in (ai_opt_in_confirmed=true) is required before sending repository snippets to an AI provider.",
        )

    scan = repository_service.create_scan_record(
        db, repo, branch=payload.branch or repo.selected_branch, trigger_type="MANUAL"
    )
    repository_service.schedule_background_scan(
        scan.id,
        backend_directory_override=payload.backend_directory,
        use_ai_fallback=payload.use_ai_fallback,
        deployed_openapi_url=payload.deployed_openapi_url,
    )
    return scan


@router.get("/{repo_id}/scans", response_model=list[RepositoryScanOut])
def list_repository_scans(
    repo_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    return (
        db.query(RepositoryScan)
        .filter(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.started_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/{repo_id}/endpoints")
def list_repository_endpoints(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    eps = (
        db.query(DiscoveredEndpoint)
        .filter(DiscoveredEndpoint.repository_id == repo.id)
        .order_by(DiscoveredEndpoint.path.asc(), DiscoveredEndpoint.http_method.asc())
        .all()
    )
    return [discovery_service.serialize_endpoint(db, e, repo) for e in eps]


@router.get("/{repo_id}/changes")
def list_repository_changes(
    repo_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    versions = (
        db.query(EndpointVersion, DiscoveredEndpoint)
        .join(DiscoveredEndpoint, EndpointVersion.discovered_endpoint_id == DiscoveredEndpoint.id)
        .filter(DiscoveredEndpoint.repository_id == repo.id)
        .order_by(EndpointVersion.changed_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": v.id,
            "discovered_endpoint_id": v.discovered_endpoint_id,
            "http_method": ep.http_method,
            "path": ep.path,
            "scan_id": v.scan_id,
            "commit_sha": v.commit_sha,
            "change_type": v.change_type.value if hasattr(v.change_type, "value") else str(v.change_type),
            "previous_config": v.previous_config,
            "current_config": v.current_config,
            "changed_at": v.changed_at,
        }
        for v, ep in versions
    ]


@router.get("/{repo_id}/environments", response_model=list[EnvironmentOut])
def list_environments(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    envs = db.query(DeploymentEnvironment).filter(DeploymentEnvironment.repository_id == repo.id).all()
    return [
        {
            "id": e.id,
            "repository_id": e.repository_id,
            "name": e.name,
            "base_url": e.base_url,
            "confirmed_commit": e.confirmed_commit,
            "is_confirmed": e.is_confirmed,
            "auth_type": e.auth_type,
            "has_auth_config": bool(e.encrypted_auth_config),
            "monitoring_preferences": e.monitoring_preferences,
            "created_at": e.created_at,
            "updated_at": e.updated_at,
        }
        for e in envs
    ]


@router.post("/{repo_id}/environments", response_model=EnvironmentOut)
def upsert_environment(
    repo_id: int,
    payload: EnvironmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    repo = repository_service.get_owned_repository_or_404(db, current_user, repo_id)
    env = repository_service.create_or_update_environment(
        db=db,
        repo=repo,
        name=payload.name,
        base_url=payload.base_url,
        auth_type=payload.auth_type,
        auth_config=payload.auth_config,
        is_confirmed=payload.is_confirmed,
        confirmed_commit=payload.confirmed_commit,
        monitoring_preferences=payload.monitoring_preferences,
    )
    return {
        "id": env.id,
        "repository_id": env.repository_id,
        "name": env.name,
        "base_url": env.base_url,
        "confirmed_commit": env.confirmed_commit,
        "is_confirmed": env.is_confirmed,
        "auth_type": env.auth_type,
        "has_auth_config": bool(env.encrypted_auth_config),
        "monitoring_preferences": env.monitoring_preferences,
        "created_at": env.created_at,
        "updated_at": env.updated_at,
    }
