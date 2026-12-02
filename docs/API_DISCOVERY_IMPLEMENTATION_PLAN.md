# Automatic API Discovery & GitHub Integration — Implementation Plan

## 1. Overview & Objectives
Extend the AI-Powered API Monitoring SaaS Platform with **Automatic API Discovery** so users can connect public or authorized private GitHub repositories, automatically detect backend frameworks and API endpoints (via OpenAPI/Swagger specifications first, then static AST/syntax analysis, with optional privacy-preserving AI fallback), configure deployment base URLs and parameters, safely create monitors in bulk, and continuously track API contract changes via GitHub webhooks.

---

## 2. System Architecture

### Backend Components (`backend/app/`)
- **Models (`app/models/discovery.py`)**:
  - `GitHubInstallation`: Stores GitHub App installation metadata per user (`installation_id`, `account_login`, `account_type`, `status`).
  - `ConnectedRepository`: User-owned repository link (`user_id`, `github_repo_id`, `installation_id`, `owner`, `name`, `full_name`, `html_url`, `visibility`, `default_branch`, `selected_branch`, `backend_directory`, `language`, `detected_framework`, `sync_enabled`, `auto_monitor_policy`, `last_scanned_commit`, `last_scan_at`).
  - `DeploymentEnvironment`: Environment-specific target URLs & encrypted auth configs (`repository_id`, `name`, `base_url`, `confirmed_commit`, `auth_type`, `encrypted_auth_config`, `is_confirmed`).
  - `RepositoryScan`: Persistent scan job tracking (`repository_id`, `branch`, `commit_sha`, `status`, `files_inspected`, `endpoints_discovered`, `new_count`, `modified_count`, `removed_count`, `warnings`, `error_message`, `started_at`, `completed_at`).
  - `DiscoveredEndpoint`: Normalized endpoint inventory (`repository_id`, `stable_id`, `http_method`, `path`, `framework`, `source_file`, `source_line`, `operation_id`, `summary`, `description`, `parameters`, `auth_requirements`, `request_schema`, `response_schemas`, `expected_status_codes`, `discovery_method`, `confidence`, `confidence_reason`, `is_sensitive`, `monitoring_eligible`, `latest_source_status`, `custom_config`).
  - `EndpointVersion`: Historical diff snapshots per scan (`discovered_endpoint_id`, `scan_id`, `commit_sha`, `change_type`, `previous_config`, `current_config`).
  - `EndpointMonitorLink`: Links `DiscoveredEndpoint` + `DeploymentEnvironment` to existing `MonitoredApi` (`monitored_api_id`, `activation_status`).
  - `WebhookDelivery`: Idempotent webhook deduplication (`delivery_id`, `event_type`, `installation_id`, `status`, `received_at`, `processed_at`).

- **GitHub Client & Integration (`app/services/github_client.py`, `app/services/github_app_service.py`)**:
  - Public repository REST API client via `httpx.AsyncClient` with Redis response caching, rate-limit header awareness, size/file-count caps, and path traversal protection.
  - Private repository GitHub App JWT + short-lived installation token manager (no broad PATs).

- **Discovery Engine (`app/discovery/`)**:
  - `base.py`: Normalized `NormalizedEndpoint` dataclass, `ScanResult`, `ConfidenceLevel`, `DiscoveryMethod`, `FrameworkParser` ABC.
  - `framework_detector.py`: Inspects `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, `build.gradle`, and imports to detect FastAPI, Flask, Django REST, Express, NestJS, Next.js, Spring Boot, etc.
  - `openapi_parser.py`: Primary parser for OpenAPI 3.x & Swagger 2.0 (JSON & YAML via `yaml.safe_load`), local `$ref` resolution with cycle/depth limits, no external `$ref` fetching.
  - `parsers/python_ast_parser.py`: Zero-execution Python `ast` analyzer for FastAPI (`@app.*`, `@router.*`, `APIRouter(prefix=...)`, `include_router(..., prefix=...)`) and Flask (`@app.route`, `@bp.route`, `Blueprint(..., url_prefix=...)`).
  - `parsers/js_ts_parser.py`: Static analyzer for Express.js (`app.get/post/...`, `router.*`, `app.use(prefix, ...)`), NestJS (`@Controller`, `@Get/@Post/...`), and Next.js (`pages/api/**`, `app/**/route.ts|js`).
  - `parsers/spring_boot_parser.py`: Static analyzer for Spring Boot (`@RestController`, `@RequestMapping`, `@GetMapping`, etc.).
  - `deployment_detector.py`: Suggests deployment URLs from OpenAPI `servers`, `README.md`, `render.yaml`, `railway.json`, `vercel.json` (suggestions only; user confirmation required).
  - `ai_discovery.py`: Opt-in privacy-guarded LLM fallback using existing `app.ai.provider` with secret redaction and prompt-injection framing.

- **Services & Routes**:
  - `app/services/repository_service.py`, `app/services/discovery_service.py`, `app/services/webhook_service.py`
  - `app/api/routes/repositories.py` (`/api/repositories/*`)
  - `app/api/routes/discovery.py` (`/api/discovery/*`)
  - `app/api/routes/github_integrations.py` (`/api/integrations/github/*`)

### Frontend Components (`frontend/src/`)
- **Navigation**: Update `Sidebar.tsx` and `App.tsx` with `Repositories`, `API Discovery`, and `EndpointDetail`.
- **API Clients**: `frontend/src/api/repositories.ts`, `frontend/src/api/discovery.ts`.
- **Pages**:
  - `Repositories.tsx`: GitHub integration dashboard, repository cards, environment/branch selectors, scan history modal/drawer.
  - `RepositoryWizard.tsx` (or modal/page): 7-step connection & discovery wizard.
  - `ApiDiscovery.tsx`: Advanced endpoint inventory table with HTTP method badges, search, multi-facet filters, pagination, and bulk monitor creation.
  - `EndpointDetail.tsx`: Full endpoint contract, parameters, auth config, test connection, monitor toggle, and version diff history.
  - `Dashboard.tsx`: Enhanced with repository coverage, discovered endpoints, and recent endpoint change widgets.

---

## 3. Security & Safety Guardrails
1. **No Code Execution**: Never run `npm install`, `pip install`, builds, or repository scripts. Parse source files as data only.
2. **SSRF Protection**: All deployment base URLs, live OpenAPI URLs, and endpoint connection tests pass through `validate_url_safe()` and `verify_connection_level_ip()`.
3. **Credential Encryption**: Deployment auth headers/tokens are encrypted at rest with Fernet (`app/core/encryption.py`), masked in responses, and never sent to AI providers.
4. **Safe Method Classification**: `POST`, `PUT`, `PATCH`, `DELETE`, and sensitive paths (`/payment`, `/delete`, `/reset`, `/admin`, `/logout`) are disabled by default and require explicit user authorization.
5. **Webhook Authenticity**: Raw body HMAC-SHA256 verification (`X-Hub-Signature-256`), payload size limits, and `X-GitHub-Delivery` deduplication.
6. **Tenant Isolation**: Every repository, scan, environment, and endpoint route enforces `user_id == current_user.id` (or `ADMIN`).

---

## 4. Phased Delivery Sequence
1. **Phase 1 & 2**: Database models & Alembic migration, GitHub REST API client, Repository CRUD, Public repository import, OpenAPI/Swagger parser, Endpoint normalization.
2. **Phase 3**: Static source analysis (FastAPI, Flask, Express, NestJS, Next.js, Spring Boot) + Confidence scoring.
3. **Phase 4**: Discovery endpoints, Deployment URL detection, Dynamic parameters & auth config, Safe bulk monitor creation.
4. **Phase 5 & 6**: GitHub App private repo support, Webhook endpoint, Continuous rescanning, API change detection & Deployment tracking.
5. **Phase 7**: Notifications integration & AI-assisted discovery / incident correlation.
6. **Phase 8**: Frontend UI (Sidebar, Repositories, 7-Step Wizard, API Discovery table, Endpoint Detail, Scan History, Dashboard widgets).
7. **Phase 9 & 10**: Comprehensive backend unit/integration tests, Playwright E2E tests, live browser verification, and final documentation.
