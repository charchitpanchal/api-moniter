from datetime import datetime
from typing import Optional
from pydantic import BaseModel, HttpUrl, Field, field_validator, ConfigDict
from app.core.ssrf import validate_url_safe
from app.core.encryption import mask_headers_for_display

VALID_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}


class MonitoredApiCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    url: HttpUrl
    method: str = "GET"
    expected_status_code: int = Field(default=200, ge=100, le=599)
    monitoring_interval: int = Field(default=60, ge=10, le=86400, description="Seconds between checks (10s to 24h)")
    timeout: int = Field(default=5, ge=1, le=30, description="Seconds before timing out (1s to 30s)")
    failure_threshold: int = Field(default=3, ge=1, le=10, description="Consecutive failures before outage alert")
    latency_threshold_ms: int = Field(default=2000, ge=100, le=30000, description="Latency limit in ms before degraded state")
    headers: Optional[dict] = None
    request_body: Optional[dict] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "Payment Service",
                "url": "https://api.example.com/payment/health",
                "method": "GET",
                "expected_status_code": 200,
                "monitoring_interval": 60,
                "timeout": 5,
                "failure_threshold": 3,
                "latency_threshold_ms": 2000,
            }
        }
    }

    @field_validator("method")
    @classmethod
    def validate_method(cls, v: str) -> str:
        v = v.upper()
        if v not in VALID_METHODS:
            raise ValueError(f"method must be one of {VALID_METHODS}")
        return v

    @field_validator("url")
    @classmethod
    def validate_safe_url(cls, v: HttpUrl) -> HttpUrl:
        validate_url_safe(str(v))
        return v


class MonitoredApiUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    url: Optional[HttpUrl] = None
    method: Optional[str] = None
    expected_status_code: Optional[int] = Field(default=None, ge=100, le=599)
    monitoring_interval: Optional[int] = Field(default=None, ge=10, le=86400)
    timeout: Optional[int] = Field(default=None, ge=1, le=30)
    failure_threshold: Optional[int] = Field(default=None, ge=1, le=10)
    latency_threshold_ms: Optional[int] = Field(default=None, ge=100, le=30000)
    active: Optional[bool] = None
    headers: Optional[dict] = None
    request_body: Optional[dict] = None

    @field_validator("method")
    @classmethod
    def validate_method(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.upper()
        if v not in VALID_METHODS:
            raise ValueError(f"method must be one of {VALID_METHODS}")
        return v

    @field_validator("url")
    @classmethod
    def validate_safe_url(cls, v: Optional[HttpUrl]) -> Optional[HttpUrl]:
        if v is not None:
            validate_url_safe(str(v))
        return v


class MonitoredApiOut(BaseModel):
    id: int
    user_id: int
    name: str
    url: str
    method: str
    expected_status_code: int
    monitoring_interval: int
    timeout: int
    failure_threshold: int = 3
    latency_threshold_ms: int = 2000
    active: bool
    headers: Optional[dict] = None
    request_body: Optional[dict] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TestConnectionRequest(BaseModel):
    url: HttpUrl
    method: str = "GET"
    expected_status_code: int = 200
    timeout: int = Field(default=5, ge=1, le=30)
    headers: Optional[dict] = None
    request_body: Optional[dict] = None

    @field_validator("method")
    @classmethod
    def validate_method(cls, v: str) -> str:
        v = v.upper()
        if v not in VALID_METHODS:
            raise ValueError(f"method must be one of {VALID_METHODS}")
        return v

    @field_validator("url")
    @classmethod
    def validate_safe_url(cls, v: HttpUrl) -> HttpUrl:
        validate_url_safe(str(v))
        return v


class TestConnectionResponse(BaseModel):
    success: bool
    status_code: Optional[int]
    response_time: Optional[float]
    error_message: Optional[str]
    timeout: bool
