import enum
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Text,
    Enum,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base


class ScanStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class DiscoveryMethod(str, enum.Enum):
    OPENAPI = "OPENAPI"
    STATIC_ANALYSIS = "STATIC_ANALYSIS"
    AI_ASSISTED = "AI_ASSISTED"
    MANUAL = "MANUAL"


class ConfidenceLevel(str, enum.Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class EndpointChangeType(str, enum.Enum):
    ADDED = "ADDED"
    MODIFIED = "MODIFIED"
    REMOVED = "REMOVED"
    UNCHANGED = "UNCHANGED"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


class GitHubInstallation(Base):
    __tablename__ = "github_installations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    installation_id: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)
    account_login: Mapped[str] = mapped_column(String(150), nullable=False)
    account_type: Mapped[str] = mapped_column(String(50), default="User", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)  # ACTIVE, SUSPENDED, REMOVED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    repositories: Mapped[list["ConnectedRepository"]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )


class ConnectedRepository(Base):
    __tablename__ = "connected_repositories"
    __table_args__ = (
        UniqueConstraint("user_id", "owner", "name", name="uq_user_repo_owner_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    installation_id: Mapped[int | None] = mapped_column(
        ForeignKey("github_installations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    github_repo_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    owner: Mapped[str] = mapped_column(String(150), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    full_name: Mapped[str] = mapped_column(String(300), nullable=False)
    html_url: Mapped[str] = mapped_column(String(500), nullable=False)
    visibility: Mapped[str] = mapped_column(String(30), default="public", nullable=False)  # public, private
    default_branch: Mapped[str] = mapped_column(String(150), default="main", nullable=False)
    selected_branch: Mapped[str] = mapped_column(String(150), default="main", nullable=False)
    backend_directory: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    language: Mapped[str | None] = mapped_column(String(60), nullable=True)
    detected_framework: Mapped[str | None] = mapped_column(String(80), nullable=True)

    sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sync_status: Mapped[str] = mapped_column(String(40), default="IDLE", nullable=False)
    auto_monitor_policy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    notification_prefs: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    latest_source_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_scanned_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_scan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    installation: Mapped["GitHubInstallation | None"] = relationship(back_populates="repositories")
    environments: Mapped[list["DeploymentEnvironment"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    scans: Mapped[list["RepositoryScan"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan", order_by="RepositoryScan.started_at.desc()"
    )
    endpoints: Mapped[list["DiscoveredEndpoint"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class DeploymentEnvironment(Base):
    __tablename__ = "deployment_environments"
    __table_args__ = (
        UniqueConstraint("repository_id", "name", name="uq_repo_env_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("connected_repositories.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(40), default="production", nullable=False)  # development, staging, production
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    confirmed_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Auth configuration encrypted at rest via Fernet
    auth_type: Mapped[str] = mapped_column(String(40), default="none", nullable=False)  # none, bearer, api_key, basic, custom
    encrypted_auth_config: Mapped[str | None] = mapped_column(Text, nullable=True)
    monitoring_preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    repository: Mapped["ConnectedRepository"] = relationship(back_populates="environments")
    monitor_links: Mapped[list["EndpointMonitorLink"]] = relationship(
        back_populates="environment", cascade="all, delete-orphan"
    )


class RepositoryScan(Base):
    __tablename__ = "repository_scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("connected_repositories.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch: Mapped[str] = mapped_column(String(150), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[ScanStatus] = mapped_column(Enum(ScanStatus), default=ScanStatus.QUEUED, nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(30), default="MANUAL", nullable=False)  # MANUAL, WEBHOOK, SCHEDULED

    detected_framework: Mapped[str | None] = mapped_column(String(80), nullable=True)
    files_inspected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    endpoints_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    modified_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    removed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    warnings: Mapped[list | None] = mapped_column(JSON, nullable=True)
    suggested_urls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    repository: Mapped["ConnectedRepository"] = relationship(back_populates="scans")
    versions: Mapped[list["EndpointVersion"]] = relationship(back_populates="scan", cascade="all, delete-orphan")


class DiscoveredEndpoint(Base):
    __tablename__ = "discovered_endpoints"
    __table_args__ = (
        UniqueConstraint("repository_id", "stable_id", name="uq_repo_stable_endpoint"),
        Index("ix_discovered_endpoints_repo_method_path", "repository_id", "http_method", "path"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("connected_repositories.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stable_id: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 of normalized method + path + dir
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)

    http_method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    framework: Mapped[str] = mapped_column(String(80), nullable=False)
    operation_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)

    source_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_line: Mapped[int | None] = mapped_column(Integer, nullable=True)

    required_parameters: Mapped[list | None] = mapped_column(JSON, nullable=True)
    auth_requirements: Mapped[list | None] = mapped_column(JSON, nullable=True)
    request_body_schema: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response_schemas: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    expected_status_codes: Mapped[list | None] = mapped_column(JSON, nullable=True)

    discovery_method: Mapped[DiscoveryMethod] = mapped_column(Enum(DiscoveryMethod), nullable=False)
    confidence: Mapped[ConfidenceLevel] = mapped_column(Enum(ConfidenceLevel), default=ConfidenceLevel.HIGH, nullable=False)
    confidence_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    monitoring_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_configuration: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latest_source_status: Mapped[EndpointChangeType] = mapped_column(
        Enum(EndpointChangeType), default=EndpointChangeType.ADDED, nullable=False
    )

    # User-supplied parameter values, headers, expected status, safe body
    custom_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    repository: Mapped["ConnectedRepository"] = relationship(back_populates="endpoints")
    versions: Mapped[list["EndpointVersion"]] = relationship(
        back_populates="endpoint", cascade="all, delete-orphan", order_by="EndpointVersion.changed_at.desc()"
    )
    monitor_links: Mapped[list["EndpointMonitorLink"]] = relationship(
        back_populates="endpoint", cascade="all, delete-orphan"
    )


class EndpointVersion(Base):
    __tablename__ = "endpoint_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    discovered_endpoint_id: Mapped[int] = mapped_column(
        ForeignKey("discovered_endpoints.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scan_id: Mapped[int] = mapped_column(
        ForeignKey("repository_scans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    change_type: Mapped[EndpointChangeType] = mapped_column(Enum(EndpointChangeType), nullable=False)
    previous_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    current_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    endpoint: Mapped["DiscoveredEndpoint"] = relationship(back_populates="versions")
    scan: Mapped["RepositoryScan"] = relationship(back_populates="versions")


class EndpointMonitorLink(Base):
    __tablename__ = "endpoint_monitor_links"
    __table_args__ = (
        UniqueConstraint("discovered_endpoint_id", "deployment_environment_id", name="uq_endpoint_env_monitor"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    discovered_endpoint_id: Mapped[int] = mapped_column(
        ForeignKey("discovered_endpoints.id", ondelete="CASCADE"), index=True, nullable=False
    )
    deployment_environment_id: Mapped[int] = mapped_column(
        ForeignKey("deployment_environments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    monitored_api_id: Mapped[int] = mapped_column(
        ForeignKey("monitored_apis.id", ondelete="CASCADE"), index=True, nullable=False
    )
    activation_status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)  # ACTIVE, PAUSED, PENDING_DEPLOY
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    endpoint: Mapped["DiscoveredEndpoint"] = relationship(back_populates="monitor_links")
    environment: Mapped["DeploymentEnvironment"] = relationship(back_populates="monitor_links")


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id: Mapped[int] = mapped_column(primary_key=True)
    delivery_id: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    installation_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    processing_status: Mapped[str] = mapped_column(String(30), default="RECEIVED", nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
