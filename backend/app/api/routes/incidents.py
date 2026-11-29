from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status as http_status
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.incident import Incident, IncidentStatus
from app.models.monitored_api import MonitoredApi
from app.schemas.incident import IncidentOut, IncidentUpdate
from app.schemas.ai_analysis import AiAnalysisOut
from app.repositories import incident_repository
from app.services import ai_analysis_service
from app.exceptions.custom import NotFoundException, ForbiddenException
from app.ai.context_builder import build_incident_context
from app.ai.service import summarize_incident

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def _get_owned_incident_or_404(db: Session, current_user: User, incident_id: int) -> Incident:
    incident = incident_repository.get_incident_by_id(db, incident_id)
    if incident is None:
        raise NotFoundException(detail="Incident not found")
    if incident.api.user_id != current_user.id and getattr(current_user, "role", None) != UserRole.ADMIN:
        raise ForbiddenException(detail="You do not own this incident")
    return incident


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    status: Optional[str] = None,
    api_id: Optional[int] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Incident).join(MonitoredApi, Incident.api_id == MonitoredApi.id)
    if getattr(current_user, "role", None) != UserRole.ADMIN:
        query = query.filter(MonitoredApi.user_id == current_user.id)

    if api_id:
        query = query.filter(Incident.api_id == api_id)

    if status:
        status_upper = status.upper()
        if status_upper in ["OPEN", "INVESTIGATING", "RESOLVED"]:
            query = query.filter(Incident.status == status_upper)

    return query.order_by(Incident.created_at.desc()).limit(min(limit, 500)).all()


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _get_owned_incident_or_404(db, current_user, incident_id)


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = _get_owned_incident_or_404(db, current_user, incident_id)

    if payload.status is not None:
        incident.status = payload.status
        if payload.status == IncidentStatus.RESOLVED and not incident.resolved_at:
            resolved = datetime.now(timezone.utc)
            incident.resolved_at = resolved
            started = incident.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            incident.resolution_time = max((resolved - started).total_seconds(), 0)
        db.commit()
        db.refresh(incident)

    return incident


@router.post("/{incident_id}/acknowledge", response_model=IncidentOut)
def acknowledge_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = _get_owned_incident_or_404(db, current_user, incident_id)
    incident.status = IncidentStatus.INVESTIGATING
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/{incident_id}/resolve", response_model=IncidentOut)
def resolve_incident_endpoint(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = _get_owned_incident_or_404(db, current_user, incident_id)
    return incident_repository.resolve_incident(db, incident)


@router.post("/{incident_id}/analyze", response_model=AiAnalysisOut)
async def analyze_incident_endpoint(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Triggers AI root-cause analysis for this incident and stores the result."""
    incident = _get_owned_incident_or_404(db, current_user, incident_id)
    return await ai_analysis_service.run_analysis_for_incident(db, incident)


@router.get("/{incident_id}/analysis", response_model=AiAnalysisOut)
def get_analysis(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves the most recent AI analysis for this incident, if one exists."""
    _get_owned_incident_or_404(db, current_user, incident_id)
    return ai_analysis_service.get_latest_analysis_or_404(db, incident_id)


@router.get("/{incident_id}/summary")
async def get_incident_summary(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates a short plain-English summary of this incident on demand."""
    incident = _get_owned_incident_or_404(db, current_user, incident_id)
    context = build_incident_context(db, incident)
    result = await summarize_incident(context)

    if result is None:
        raise HTTPException(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI summary is currently unavailable. Please try again later.",
        )

    return {"incident_id": incident_id, "summary": result.summary}
