# PulseAPI — Complete Repository Repair, Optimization & Production Readiness Plan

## 1. Executive Summary & Diagnostic Findings

This repair plan addresses critical build failures, UI/theming bugs, notification deliverability issues, security gaps, and CI/CD workflow breakdowns identified during the repository audit against commit `f69405a7d84c1a531bc6c6daa4770b9033c8d6b5` and the current working tree.

---

## 2. Identified Problems, Root Causes & Affected Files

| Issue ID | Area | Problem Statement | Root Cause | Affected Files | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BUG-01** | CI / Build | GitHub Actions frontend build fails with `TS2307: Cannot find module '../lib/utils'`. | Root `.gitignore` contains `lib/` and `lib64/` (intended for Python virtualenvs), which inadvertently ignored `frontend/src/lib/utils.ts` in Git. | `.gitignore`, `frontend/src/lib/utils.ts` | **P0** |
| **BUG-02** | Theming | Dark and light mode not working correctly; website background remains dark. | Tailwind CSS v4 does not recognize class-based dark mode without `@custom-variant dark (&:where(.dark, .dark *));`. In addition, public pages (Landing, Privacy, Terms) have hardcoded `bg-slate-950 text-slate-100`. | `frontend/src/index.css`, `frontend/src/context/ThemeContext.tsx`, `Landing.tsx`, `PrivacyPolicy.tsx`, `TermsOfService.tsx` | **P0** |
| **BUG-03** | App Loading | Webpages not loading smoothly; lack of route-level code splitting and error boundaries. | `App.tsx` bundles all routes synchronously without `React.lazy` or `Suspense`. No global Error Boundary exists. Axios lacks fine-tuned operation timeouts. | `frontend/src/App.tsx`, `frontend/src/api/client.ts`, `frontend/src/components/ErrorBoundary.tsx` | **P0** |
| **BUG-04** | Email / SMTP | Gmail notifications not received; fake success reported on console mode; undefined configuration fields. | 1. Provider returns `True` when SMTP not configured.<br>2. Synchronous `smtplib.SMTP` blocks FastAPI's event loop.<br>3. `settings.notify_email_to` was undefined in `config.py`.<br>4. Verification URLs default to localhost without `APP_BASE_URL`.<br>5. Google rejected expired/invalid Gmail App Password (`535 BadCredentials`). | `backend/app/core/config.py`, `backend/app/notifications/provider.py`, `backend/app/notifications/service.py`, `backend/app/services/auth_service.py` | **P0** |
| **BUG-05** | Auth / Security | Newly registered accounts default to `is_verified=True` in production. | `User` model and `create_user()` did not enforce `is_verified=False` for newly created accounts. | `backend/app/models/user.py`, `backend/app/services/auth_service.py`, `backend/app/api/dependencies.py` | **P0** |
| **BUG-06** | CI / Tests | Backend CI test failures: 429 Too Many Requests in tests and Redis event-loop connection errors. | Module-level `redis.Redis` object binds connection pool to the first test event loop. Repetitive test fixture logins with identical email trigger production rate limits. APScheduler background jobs start during `TestClient` context. | `backend/tests/conftest.py`, `backend/app/cache/client.py`, `backend/app/cache/rate_limiter.py` | **P0** |
| **BUG-07** | CI / ECR | GitHub Actions AWS ECR publish workflow fails because ECR repository `api-monitor-backend` does not exist. | CI and AWS deployment were coupled together in `.github/workflows/backend-ci.yml` without checking if AWS ECR publishing is enabled. | `.github/workflows/backend-ci.yml`, `.github/workflows/ci.yml` | **P0** |
| **BUG-08** | Security | Outbound SSRF vulnerable to DNS rebinding; sensitive headers and webhook URLs stored in plaintext. | `validate_url_safe` only checks DNS resolution before connection; the HTTP client re-resolves the IP. Stored headers and webhook URLs are unencrypted JSON in PostgreSQL. | `backend/app/core/ssrf.py`, `backend/app/core/encryption.py`, `backend/app/models/monitored_api.py`, `backend/app/models/notification.py` | **P1** |
| **BUG-09** | Notifications | Single `incident.notified` boolean loses multi-channel state; Slack/Discord setup unclear. | No per-channel delivery history or outbox tracking. Webhook URLs returned unmasked in API responses. | `backend/app/models/notification.py`, `backend/app/notifications/service.py`, `frontend/src/pages/NotificationCenter.tsx` | **P1** |
| **BUG-10** | Metrics | Dashboard overview returns 100% uptime when 0 checks exist. | Aggregation logic defaults to 100.0% when `total_checks == 0` instead of `null` / `N/A`. | `backend/app/api/routes/monitored_apis.py`, `frontend/src/pages/Dashboard.tsx` | **P2** |
| **BUG-11** | Incident Mgmt | Incident opens immediately on first failed check without honoring consecutive failure threshold. | `incident_service.py` created incidents on 1st failed probe regardless of `failure_threshold`. | `backend/app/services/incident_service.py` | **P2** |
| **BUG-12** | AI / Anomaly | Anomaly detector rolling window cache inactive because routes did not pass `api_id`. AI requests lack timeout and dedup. | `detect_anomalies(checks)` was called without `api_id` parameter, bypassing the cache. Incidents page fired parallel analysis and summary calls. | `backend/app/api/routes/monitored_apis.py`, `backend/app/services/ai_analysis_service.py`, `frontend/src/pages/Incidents.tsx` | **P2** |

---

## 3. Step-by-Step Implementation Strategy

### Priority 0: Critical Build, Loading & Theming Fixes
1. **Fix Git Ignore & Track Utility Files**:
   - Update `.gitignore` so Python `lib/` rule does not match `frontend/src/lib/`.
   - Ensure `frontend/src/lib/utils.ts` is explicitly tracked and committed.
2. **Tailwind CSS v4 & Theme System**:
   - Add `@custom-variant dark (&:where(.dark, .dark *));` to `frontend/src/index.css`.
   - Configure `:root { color-scheme: light; } :root.dark { color-scheme: dark; }`.
   - Set default theme to `"light"` for first-time visitors in `ThemeContext.tsx`.
   - Add tab synchronization via `window.addEventListener('storage', ...)`.
   - Refactor `Landing.tsx`, `PrivacyPolicy.tsx`, and `TermsOfService.tsx` to remove hardcoded dark classes (`bg-slate-950`).
   - Add 3-way Theme Switcher (Light / Dark / System) on Landing navbar, AppLayout header, and Settings Appearance tab.
3. **App Architecture, Error Boundary & Route Splitting**:
   - Create `frontend/src/components/ErrorBoundary.tsx`.
   - Refactor `App.tsx` with `React.lazy()` and `Suspense` with skeleton loaders.
   - Configure Axios timeouts in `client.ts`: 10s default, 30s for AI / probe operations.
   - Configure React Query in `main.tsx` with smart retry rules (no retries on 401, 403, 404, 422).
4. **Backend Test Suite & Redis Isolation**:
   - Update `backend/tests/conftest.py` to prevent rate-limit exhaustion during test runs.
   - Fix Redis client lifecycle in `app/cache/client.py` to bind to the active running asyncio loop or provide safe fallback.
   - Disable background APScheduler scheduler during integration test sessions.
5. **Decouple CI from AWS ECR**:
   - Update `.github/workflows/backend-ci.yml` to make ECR publish strictly conditional on `vars.ENABLE_ECR_PUBLISH == 'true'`.
   - Unify and verify `.github/workflows/ci.yml` so mandatory frontend build, backend pytest, and linting pass with zero dependencies on AWS.

### Priority 1: Email, Notifications & Security
6. **Robust Gmail SMTP & Test Email**:
   - Expand `backend/app/core/config.py` with `app_base_url`, `smtp_from`, and `encryption_key`.
   - Run SMTP operations asynchronously via `asyncio.to_thread` to prevent blocking the event loop.
   - Implement explicit delivery statuses: `ACCEPTED`, `FAILED`, `NOT_CONFIGURED`.
   - Add `POST /api/notifications/test-email` endpoint and UI card in Notification Center.
   - Create responsive HTML & text email templates in `backend/app/notifications/templates.py`.
7. **Email Verification & Session Hardening**:
   - Set `is_verified=False` for newly registered accounts.
   - Restrict unverified accounts from creating monitors; display verification banner with 60s cooldown resend.
   - Invalidate refresh token family on token reuse detection.
8. **Outbound SSRF Pinning & Credential Encryption**:
   - Prevent DNS rebinding by pinning IP address or using custom HTTP transport in `backend/app/core/ssrf.py`.
   - Implement Fernet authenticated encryption in `backend/app/core/encryption.py` for sensitive headers and webhook URLs.

### Priority 2: Monitoring Engine, Analytics & Incidents
9. **Scheduler & Consecutive Failure Threshold**:
   - Enforce consecutive failure threshold (`FAILURE_THRESHOLD`) before creating new incidents.
   - Implement safe HTTP method controls (GET/HEAD default; POST/PUT require confirmation).
   - Sanitize CSV exports against formula injection (`=`, `+`, `-`, `@`).
10. **Dashboard & Analytics Accuracy**:
    - Return `null` / `N/A` for uptime and latency when 0 checks exist.
    - Provide historical analytics windows: 1h, 24h, 7d, 30d.
11. **Incident Lifecycle & AI Optimization**:
    - Lifecycle: `OPEN` -> `INVESTIGATING` -> `RESOLVED`.
    - Consolidate AI root cause analysis and summary into a single call.
    - Pass `api_id` to `detect_anomalies` to activate Isolation Forest cache.

### Priority 3: Verification & Documentation
12. **Automated Testing & Build Verification**:
    - Run `npm run build` and `npm run lint`.
    - Run full Pytest backend test suite.
    - Add frontend tests.
13. **Documentation**:
    - Create `docs/FINAL_IMPLEMENTATION_REPORT.md`.
    - Update `docs/CHECKLIST.md` with evidence-based status.
