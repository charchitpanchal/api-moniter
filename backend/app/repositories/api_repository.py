from sqlalchemy.orm import Session
from app.models.monitored_api import MonitoredApi
from app.core.encryption import encrypt_string, decrypt_string

SENSITIVE_HEADER_KEYS = {
    "authorization",
    "x-api-key",
    "api-key",
    "token",
    "secret",
    "cookie",
    "proxy-authorization",
}


def encrypt_headers(headers: dict | None) -> dict | None:
    if not headers or not isinstance(headers, dict):
        return headers
    result = {}
    for k, v in headers.items():
        if k.lower() in SENSITIVE_HEADER_KEYS and isinstance(v, str) and not v.startswith("gAAAAA"):
            result[k] = encrypt_string(v)
        else:
            result[k] = v
    return result


def decrypt_headers(headers: dict | None) -> dict | None:
    if not headers or not isinstance(headers, dict):
        return headers
    result = {}
    for k, v in headers.items():
        if isinstance(v, str) and v.startswith("gAAAAA"):
            result[k] = decrypt_string(v)
        else:
            result[k] = v
    return result


def create_api(db: Session, user_id: int, data: dict) -> MonitoredApi:
    save_data = data.copy()
    if "headers" in save_data and save_data["headers"]:
        save_data["headers"] = encrypt_headers(save_data["headers"])

    api = MonitoredApi(user_id=user_id, **save_data)
    db.add(api)
    db.commit()
    db.refresh(api)

    if api.headers:
        api.headers = decrypt_headers(api.headers)
    return api


def get_api_by_id(db: Session, api_id: int) -> MonitoredApi | None:
    api = db.query(MonitoredApi).filter(MonitoredApi.id == api_id).first()
    if api and api.headers:
        api.headers = decrypt_headers(api.headers)
    return api


def list_apis_for_user(db: Session, user_id: int) -> list[MonitoredApi]:
    apis = db.query(MonitoredApi).filter(MonitoredApi.user_id == user_id).all()
    for api in apis:
        if api.headers:
            api.headers = decrypt_headers(api.headers)
    return apis


def update_api(db: Session, api: MonitoredApi, data: dict) -> MonitoredApi:
    save_data = data.copy()
    if "headers" in save_data and save_data["headers"]:
        save_data["headers"] = encrypt_headers(save_data["headers"])

    for key, value in save_data.items():
        setattr(api, key, value)
    db.commit()
    db.refresh(api)

    if api.headers:
        api.headers = decrypt_headers(api.headers)
    return api


def delete_api(db: Session, api: MonitoredApi) -> None:
    db.delete(api)
    db.commit()
