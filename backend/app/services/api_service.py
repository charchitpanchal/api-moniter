from typing import Optional
from sqlalchemy.orm import Session
from app.models.monitored_api import MonitoredApi
from app.models.user import User, UserRole
from app.repositories import api_repository
from app.exceptions.custom import NotFoundException, ForbiddenException
from app.schemas.monitored_api import MonitoredApiCreate, MonitoredApiUpdate
from app.repositories.api_repository import decrypt_headers


def _to_db_dict(payload: MonitoredApiCreate | MonitoredApiUpdate) -> dict:
    """Convert Pydantic model to a plain dict, casting HttpUrl to str, dropping unset fields."""
    data = payload.model_dump(exclude_unset=True)
    if "url" in data and data["url"] is not None:
        data["url"] = str(data["url"])
    return data


def create_monitored_api(db: Session, user: User, payload: MonitoredApiCreate) -> MonitoredApi:
    data = _to_db_dict(payload)
    return api_repository.create_api(db, user.id, data)


def get_owned_api_or_404(db: Session, user: User, api_id: int) -> MonitoredApi:
    api = api_repository.get_api_by_id(db, api_id)
    if api is None:
        raise NotFoundException(detail="Monitored API not found")
    if api.user_id != user.id and getattr(user, "role", None) != UserRole.ADMIN:
        raise ForbiddenException(detail="You do not own this monitored API")
    return api


def list_monitored_apis(
    db: Session,
    user: User,
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 50,
) -> list[MonitoredApi]:
    query = db.query(MonitoredApi)
    if getattr(user, "role", None) != UserRole.ADMIN:
        query = query.filter(MonitoredApi.user_id == user.id)

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            (MonitoredApi.name.ilike(search_filter)) | (MonitoredApi.url.ilike(search_filter))
        )

    sort_col = getattr(MonitoredApi, sort_by, MonitoredApi.created_at)
    if sort_order.lower() == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    offset = max(page - 1, 0) * min(page_size, 100)
    apis = query.offset(offset).limit(min(page_size, 100)).all()
    for api in apis:
        if api.headers:
            api.headers = decrypt_headers(api.headers)
    return apis


def update_monitored_api(
    db: Session, user: User, api_id: int, payload: MonitoredApiUpdate
) -> MonitoredApi:
    api = get_owned_api_or_404(db, user, api_id)
    data = _to_db_dict(payload)
    return api_repository.update_api(db, api, data)


def delete_monitored_api(db: Session, user: User, api_id: int) -> None:
    api = get_owned_api_or_404(db, user, api_id)
    api_repository.delete_api(db, api)


def set_monitoring_active(db: Session, user: User, api_id: int, active: bool) -> MonitoredApi:
    api = get_owned_api_or_404(db, user, api_id)
    return api_repository.update_api(db, api, {"active": active})
