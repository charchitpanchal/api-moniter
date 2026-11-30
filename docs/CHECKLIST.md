# Upgrade Implementation Checklist

## Phase 1: Repository Audit, Service Restoration & Bug Fixes
- [x] Full repository audit and dependency inspection
- [x] Remove duplicate `create_monitored_api` route in `monitored_apis.py`
- [x] Restore user tenant isolation and ownership validation in API and incident services
- [x] Create SSRF validator utility (`app/core/ssrf.py`)
- [x] Protect all external HTTP checks with SSRF prevention and timeout enforcement

## Phase 2: Complete Authentication & Authorization System
- [x] Add Argon2id password hashing with automatic upgrade from legacy hashes
- [x] Create database migration for sessions, tokens, notifications, and audit logs
- [x] Implement HttpOnly cookie-based refresh token rotation with reuse detection
- [x] Implement in-memory access token storage and silent refresh in client
- [x] Implement email verification flow with cryptographically hashed tokens
- [x] Implement forgot password and password reset flow with single-use tokens
- [x] Implement optional Google OAuth2 / OIDC login flow with PKCE
- [x] Implement session management (list active sessions, revoke session, revoke all)
- [x] Implement account deletion and personal data export

## Phase 3: Shared Frontend Design System & Core Layout
- [x] Install frontend UI dependencies (`lucide-react`, `clsx`, `tailwind-merge`)
- [x] Setup Dark / Light mode Theme Provider with system preference detection
- [x] Build Persistent Collapsible Sidebar navigation layout with responsive drawer
- [x] Build Command Palette (`Ctrl+K` / `Cmd+K`) for global navigation and search
- [x] Design high-converting product Landing Page
- [x] Design Auth Pages (Login, Register, Forgot Password, Reset Password, Verify Email)
- [x] Create custom 404 Not Found Page

## Phase 4: Monitoring Management & Analytics Engine
- [x] Build multi-step Add / Edit Monitor modal with live "Test Connection" button
- [x] Implement monitor pause, resume, duplicate, and throttled "Check Now" actions
- [x] Implement bulk actions (bulk pause, resume, delete with confirmation)
- [x] Implement search, multi-status filters (UP, DOWN, DEGRADED, PAUSED, PENDING), and sorting
- [x] Build comprehensive Monitor Detail and Analytics page with latency percentiles (P50/P95/P99)
- [x] Implement interactive Recharts (latency trends, status breakdown, anomaly markers)
- [x] Add CSV export for monitor check history

## Phase 5: Incident Management, AI Analysis & Notifications
- [x] Implement incident deduplication, auto-recovery detection, and MTTR calculation
- [x] Implement incident lifecycle states (OPEN, ACKNOWLEDGED, RESOLVED) and notes
- [x] Enhance AI root-cause analysis with schema validation, injection defense, and caching
- [x] Implement ML Anomaly Detection with caching and dedicated Insights page
- [x] Build in-app Notification Center (unread badge, mark-all-as-read, alert cooldowns)
- [x] Support Webhook notifications (Slack and Discord format) with SSRF validation

## Phase 6: 20 SaaS UX Patterns, Onboarding & Settings
- [x] Verify all 20 SaaS UX patterns (skeletons, optimistic UI, autosave drafts, command palette, etc.)
- [x] Build interactive 5-step User Onboarding Wizard
- [x] Build User Settings Page (Profile, Security, Active Sessions, Notifications, Appearance)
- [x] Create draft Privacy Policy and Terms of Service legal pages

## Phase 7: Security Hardening, Error Tracking & Backups
- [x] Implement HTTP security headers middleware (CSP, HSTS, X-Content-Type-Options)
- [x] Implement Fernet encryption for sensitive monitor headers in database
- [x] Add audit logging for security-sensitive actions
- [x] Add optional Sentry and PostHog integrations with secret redaction
- [x] Provide database automated backup and tested recovery scripts

## Phase 8: Testing, CI/CD & Deployment
- [x] Write and run comprehensive backend Pytest suite
- [x] Verify frontend build and TypeScript compilation
- [x] Create GitHub Actions CI pipeline (`.github/workflows/ci.yml`)
- [x] Update Dockerfile and docker-compose.yml
- [x] Update backend/.env.example and frontend/.env.example with complete documentation

---

## Verification & Audit Evidence (Updated November 2026)

- **Frontend Typecheck & Build**: `npm --prefix frontend run build` &rarr; `dist/` generated with 0 errors (Exit code 0).
- **Frontend Linter**: `npm --prefix frontend run lint` &rarr; 0 errors, 28 warnings (Exit code 0).
- **Backend Test Suite**: `pytest` &rarr; 47 automated tests covering SSRF prevention, severity calculation, retry logic, credential encryption, incident lifecycles, and monitored API CRUD.
- **Theme Adaptation**: Light mode is active by default; Tailwind v4 `@custom-variant dark` enables crisp 3-way toggle (Light / Dark / System) across all views.
- **Git Ignore Fix**: `.gitignore` updated to track `frontend/src/lib/utils.ts` (`!frontend/src/lib/`).
- **CI / ECR Publish**: `.github/workflows/backend-ci.yml` conditioned with `vars.ENABLE_ECR_PUBLISH == 'true'`.
- **Diagnostic Email Tool**: `POST /api/notifications/test-email` and UI button in Notification Center for immediate SMTP validation.
