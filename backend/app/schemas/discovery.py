from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class PublicRepoImportRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=500, examples=["https://github.com/tiangolo/fastapi"])
    branch: str | None = Field(default=None, max_length=150)
    backend_directory: str = Field(default="", max_length=300)
    auto_scan: bool = True


class PrivateRepoConnectRequest(BaseModel):
    installation_id: int
    github_repo_id: int
    owner: str
    name: str
    branch: str | None = None
    backend_directory: str = ""
    auto_scan: bool = True


class RepositoryUpdateRequest(BaseModel):
    selected_branch: str | None = Field(default=None, max_length=150)
    backend_directory: str | None = Field(default=None, max_length=300)
    sync_enabled: bool | None = None
    auto_monitor_policy: dict[str, Any] | None = None
    notification_prefs: dict[str, Any] | None = None


class EnvironmentCreateRequest(BaseModel):
    name: Literal["development", "staging", "production"] = "production"
    base_url: str = Field(..., min_length=8, max_length=500)
    auth_type: Literal["none", "bearer", "api_key", "basic", "custom"] = "none"
    auth_config: dict[str, str] | None = None
    is_confirmed: bool = True
    confirmed_commit: str | None = None
    monitoring_preferences: dict[str, Any] | None = None


class EnvironmentOut(BaseModel):
    id: int
    repository_id: int
    name: str
    base_url: str
    confirmed_commit: str | None = None
    is_confirmed: bool
    auth_type: str
    has_auth_config: bool = False
    monitoring_preferences: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepositoryOut(BaseModel):
    id: int
    user_id: int
    installation_id: int | None = None
    github_repo_id: int | None = None
    owner: str
    name: str
    full_name: str
    html_url: str
    visibility: str
    default_branch: str
    selected_branch: str
    backend_directory: str
    language: str | None = None
    detected_framework: str | None = None
    sync_enabled: bool
    sync_status: str
    auto_monitor_policy: dict[str, Any] | None = None
    notification_prefs: dict[str, Any] | None = None
    latest_source_commit: str | None = None
    last_scanned_commit: str | None = None
    last_scan_at: datetime | None = None
    discovered_count: int = 0
    monitored_count: int = 0
    pending_review_count: int = 0
    latest_scan_status: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScanTriggerRequest(BaseModel):
    branch: str | None = None
    backend_directory: str | None = None
    use_ai_fallback: bool = False
    ai_opt_in_confirmed: bool = False
    deployed_openapi_url: str | None = None


class RepositoryScanOut(BaseModel):
    id: int
    repository_id: int
    branch: str
    commit_sha: str | None = None
    status: str
    trigger_type: str
    detected_framework: str | None = None
    files_inspected: int
    endpoints_discovered: int
    new_count: int
    modified_count: int
    removed_count: int
    warnings: list[Any] | None = None
    suggested_urls: list[Any] | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EndpointConfigurationRequest(BaseModel):
    path_params: dict[str, str] | None = None
    query_params: dict[str, str] | None = None
    headers: dict[str, str] | None = None
    request_body: dict[str, Any] | None = None
    expected_status_code: int | None = Field(default=None, ge=100, le=599)
    monitoring_interval: int | None = Field(default=None, ge=10, le=86400)
    timeout: int | None = Field(default=None, ge=1, le=60)
    failure_threshold: int | None = Field(default=None, ge=1, le=20)
    latency_threshold_ms: int | None = Field(default=None, ge=50, le=60000)
    authorize_unsafe_method: bool = False


class EndpointTestRequest(BaseModel):
    environment_id: int | None = None
    base_url: str | None = None
    path_params: dict[str, str] | None = None
    query_params: dict[str, str] | None = None
    headers: dict[str, str] | None = None
    request_body: dict[str, Any] | None = None
    expected_status_code: int | None = None
    authorize_unsafe_method: bool = False


class EndpointMonitorCreateRequest(BaseModel):
    environment_id: int
    monitoring_interval: int = Field(default=60, ge=10, le=86400)
    timeout: int = Field(default=5, ge=1, le=60)
    expected_status_code: int = Field(default=200, ge=100, le=599)
    failure_threshold: int = Field(default=3, ge=1, le=20)
    latency_threshold_ms: int = Field(default=2000, ge=50, le=60000)
    authorize_unsafe_method: bool = False


class BulkMonitorRequest(BaseModel):
    environment_id: int
    endpoint_ids: list[int] = Field(..., min_length=1, max_length=200)
    monitoring_interval: int = Field(default=60, ge=10, le=86400)
    timeout: int = Field(default=5, ge=1, le=60)
    failure_threshold: int = Field(default=3, ge=1, le=20)
    latency_threshold_ms: int = Field(default=2000, ge=50, le=60000)
    authorize_unsafe_method: bool = False


class DiscoveredEndpointOut(BaseModel):
    id: int
    repository_id: int
    repository_name: str | None = None
    repository_url: str | None = None
    branch: str | None = None
    stable_id: str
    commit_sha: str | None = None
    http_method: str
    path: str
    framework: str
    operation_name: str | None = None
    summary: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    source_file: str | None = None
    source_line: int | None = None
    required_parameters: list[dict[str, Any]] | None = None
    auth_requirements: list[Any] | None = None
    request_body_schema: dict[str, Any] | None = None
    response_schemas: dict[str, Any] | None = None
    expected_status_codes: list[int] | None = None
    discovery_method: str
    confidence: str
    confidence_reason: str | None = None
    is_sensitive: bool
    monitoring_eligible: bool
    requires_configuration: bool
    latest_source_status: str
    custom_config: dict[str, Any] | None = None
    is_monitored: bool = False
    monitored_api_id: int | None = None
    discovered_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EndpointVersionOut(BaseModel):
    id: int
    discovered_endpoint_id: int
    scan_id: int
    commit_sha: str | None = None
    change_type: str
    previous_config: dict[str, Any] | None = None
    current_config: dict[str, Any] | None = None
    changed_at: datetime

    model_config = ConfigDict(from_attributes=True)
