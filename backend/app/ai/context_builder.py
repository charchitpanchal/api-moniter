import re
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.incident import Incident
from app.models.api_check import ApiCheck
from app.ai.schemas import IncidentContext

RECENT_ERRORS_LIMIT = 5

SENSITIVE_PATTERNS = [
    re.compile(r"(bearer\s+)[a-zA-Z0-9_\-\.]+", re.IGNORECASE),
    re.compile(r"(api[_-]?key\s*[:=]\s*)[a-zA-Z0-9_\-]+", re.IGNORECASE),
    re.compile(r"(password\s*[:=]\s*)[^\s,;]+", re.IGNORECASE),
    re.compile(r"(secret\s*[:=]\s*)[^\s,;]+", re.IGNORECASE),
]


def sanitize_untrusted_text(text: str) -> str:
    if not text:
        return ""
    cleaned = text
    for pattern in SENSITIVE_PATTERNS:
        cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
    # Neutralize prompt injection attempts
    cleaned = (
        cleaned.replace("```", "")
        .replace("<system>", "")
        .replace("</system>", "")
        .replace("<assistant>", "")
        .replace("ignore previous instructions", "[neutralized]")
    )
    return cleaned[:400]


def build_incident_context(db: Session, incident: Incident) -> IncidentContext:
    """
    Gathers everything the AI needs from the database and packages it
    into a sanitized, structured IncidentContext. Redacts secrets and protects
    against prompt injection.
    """
    api = incident.api

    recent_checks = (
        db.query(ApiCheck)
        .filter(ApiCheck.api_id == api.id, ApiCheck.success == False)  # noqa: E712
        .order_by(ApiCheck.checked_at.desc())
        .limit(RECENT_ERRORS_LIMIT)
        .all()
    )

    recent_errors = [
        sanitize_untrusted_text(check.error_message)
        for check in recent_checks
        if check.error_message
    ]

    last_check = (
        db.query(ApiCheck)
        .filter(ApiCheck.api_id == api.id)
        .order_by(ApiCheck.checked_at.desc())
        .first()
    )

    end_time = incident.resolved_at or datetime.now(timezone.utc)
    started = incident.started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=timezone.utc)

    duration_seconds = max((end_time - started).total_seconds(), 0)

    return IncidentContext(
        api_name=api.name,
        api_url=api.url,
        expected_status_code=api.expected_status_code,
        actual_status_code=last_check.status_code if last_check else None,
        response_time_ms=last_check.response_time if last_check else None,
        failure_count=incident.failure_count,
        recent_errors=recent_errors,
        incident_duration_seconds=round(duration_seconds, 2),
    )
