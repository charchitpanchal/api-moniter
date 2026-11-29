# Production-Ready AI-Powered API Monitoring SaaS Platform — Implementation Plan

## 1. Executive Summary & Objective

This document outlines the architectural upgrade of the AI-powered API monitoring and incident management application into a production-grade, secure, multi-tenant SaaS platform. 

The existing core foundation (FastAPI, PostgreSQL, SQLAlchemy, Redis, APScheduler, Scikit-learn, React 19, Vite, TanStack Query, Recharts) will be preserved, refactored, hardened, and significantly elevated in functionality, UI/UX aesthetics, and system reliability.

---

## 2. Initial Repository Audit & Analysis

### 2.1 Component Assessment
* **Backend Framework**: FastAPI with Python 3.13, using SQLAlchemy 2.0 ORM and Alembic migrations.
* **Database State**: PostgreSQL 16/18 running locally with tables `users`, `monitored_apis`, `api_checks`, `incidents`, `ai_analyses`. Data preserved.
* **Scheduler**: APScheduler running `AsyncIOScheduler` checking every 10s. Lacks distributed locking and fine-grained jitter/failure isolation.
* **ML Layer**: Scikit-Learn `IsolationForest` on latency with `MIN_CHECKS_REQUIRED = 10`. Retrains on every HTTP request without caching.
* **AI Layer**: Abstracted LLM provider (`Groq`, `OpenAI`, `Anthropic`). Needs structured schema validation, input sanitization, timeout controls, and prompt injection defense.
* **Frontend**: React 19, TypeScript, Vite, Tailwind CSS 4, Axios, TanStack React Query, React Router v7, Recharts. Lacks a unified design system, command palette, full SaaS UX patterns, and persistent navigation.

### 2.2 Identified Flaws & Incomplete Areas
1. **Duplicate Endpoints**: `backend/app/api/routes/monitored_apis.py` contains duplicate `POST ""` routes (lines 16-23 and lines 163-180).
2. **Hardcoded URLs**: `frontend/src/api/client.ts` previously had a hardcoded remote AWS EC2 IP (`http://3.109.153.243:8000`). Needs environment variable `VITE_API_BASE_URL`.
3. **SSRF Vulnerability**: Monitored endpoints allow arbitrary URLs without checking against loopback (127.0.0.1, ::1), private RFC1918 subnets, or cloud metadata services (169.254.169.254).
4. **Auth System Limitations**:
   * Stored access token in `localStorage` without rotating refresh tokens in HttpOnly cookies.
   * Missing email verification tokens, password recovery flow, session revocation, and remember-me.
   * Single-tier bcrypt without Argon2id migration path.
5. **Missing Database Tables**:
   * Need tables for `user_sessions`, `email_verification_tokens`, `password_reset_tokens`, `oauth_identities`, `notification_preferences`, `notifications`, `incident_events`, and `audit_logs`.
6. **Frontend Experience**:
   * Missing persistent collapsible sidebar, dark/light theme switcher, keyboard shortcut navigation (Cmd/Ctrl+K command palette), skeletons, optimistic UI, empty/error fallbacks, onboarding flow, and legal pages.

---

## 3. Phased Implementation Roadmap

### Phase 1: Repository Audit, Service Restoration & Core Bug Fixes
- [x] Analyze codebase, identify broken/duplicate routes.
- [ ] Remove duplicate `POST /api/monitored-apis` endpoint in `monitored_apis.py`.
- [ ] Restore proper authorization checks and tenant isolation in `dependencies.py` and `api_service.py`.
- [ ] Implement SSRF validation helper (`app/core/ssrf.py`) to block loopback, link-local, private IPs, and cloud metadata.
- [ ] Integrate SSRF validator into URL creation, update, and manual health check endpoints.

### Phase 2: Complete Authentication & Authorization System
- [ ] **Password Security**: Argon2id password hashing with transparent migration from bcrypt on successful login.
- [ ] **Database Schema**: Add tables `user_sessions`, `email_verification_tokens`, `password_reset_tokens`, `oauth_identities`, `audit_logs`.
- [ ] **JWT & Session Management**:
  * Short-lived access tokens (15 minutes).
  * Rotating refresh tokens stored in HttpOnly, Secure, SameSite=Lax/Strict cookies.
  * Server-side session tracking with reuse detection and instant revocation.
  * Background silent refresh mechanism in Axios client.
- [ ] **Registration & Verification**:
  * Form with full name, email, password strength meter, confirm password, terms acceptance.
  * Cryptographic token generation, email dispatch via templated notification service (Console / Mailpit / SMTP).
  * Account email verification flow with success/expired UI.
- [ ] **Password Recovery**:
  * Forgot password endpoint & email token dispatch.
  * Password reset confirmation page with token validation.
- [ ] **Google OAuth2 / OIDC**:
  * Optional Google OAuth2 authorization code flow with state & PKCE.
  * Gracefully hides when Google credentials are not configured.
- [ ] **Account Management**:
  * Update profile (name, email), change password, view active sessions, revoke session, delete account.

### Phase 3: Shared Frontend Design System & Core Layout
- [ ] Install essential UI libraries: `lucide-react`, `clsx`, `tailwind-merge`.
- [ ] Design tokens: Neutral slate/zinc backgrounds, indigo/violet accents, semantic status colors (green/emerald for healthy, red/rose for outages, amber/yellow for degraded performance).
- [ ] Dark / Light mode theme provider with system preference detection and manual toggle.
- [ ] Persistent Collapsible Sidebar:
  * Overview, Monitors, Incidents, Analytics, AI Insights, Notifications, Settings.
  * Breadcrumbs, global search launcher (Ctrl/Cmd+K), notification bell with unread badge, user profile menu.
- [ ] Landing page: Hero, interactive live preview, core features, how-it-works, FAQ, CTAs, legal links.
- [ ] Authentication pages: Redesigned Login, Register, Forgot Password, Reset Password, Email Verify, 404 Page.

### Phase 4: Monitoring Management & Analytics Engine
- [ ] **Enhanced Add/Edit Monitor Modal/Form**:
  * Step-by-step or clean tabbed form: Name, URL, method (GET/HEAD default, safe POST/PUT/DELETE confirmation), interval (10s to 1h), timeout (1s to 30s), expected status code, custom headers, request body.
  * Live "Test Connection" button with latency and status preview.
  * Safe draft autosave to local memory/session.
- [ ] **Monitor Actions & Bulk Management**:
  * Pause, resume, duplicate, delete with confirmation.
  * Throttled manual "Check Now" button.
  * Bulk pause/resume and bulk delete.
  * Search, filter by status (UP, DOWN, DEGRADED, PAUSED, PENDING), sort by name, latency, uptime.
- [ ] **Detailed Analytics Page (`/apis/:id`)**:
  * Health metrics: Uptime %, Error rate, Avg/Min/Max response time, P50, P95, P99 percentiles.
  * Filter presets: 1h, 24h, 7d, 30d, custom date range.
  * Recharts: Response time trend line chart, uptime history bar, status code breakdown, anomaly markers.
  * Authorized CSV export for reporting.

### Phase 5: Incident Management, AI Root-Cause & ML Anomalies
- [ ] **Incident Lifecycle**:
  * Auto-creation after configured failure threshold.
  * Deduplication: Prevent multiple open incidents for the same monitor.
  * Auto-resolution on successful check recovery, calculating duration / MTTR.
  * States: OPEN, ACKNOWLEDGED, RESOLVED. Severities: LOW, MEDIUM, HIGH, CRITICAL.
  * Incident notes and chronological timeline.
- [ ] **AI Root-Cause Analysis**:
  * Default Groq, optional OpenAI / Anthropic.
  * Prompt injection protection: Treat endpoint error bodies and headers as untrusted raw strings.
  * Schema-validated output: Probable cause, confirmed status, summary, evidence, remediation steps, recommended actions.
  * AI rate limiting, response caching, and timeout controls.
- [ ] **ML Anomaly Detection**:
  * Scikit-Learn `IsolationForest` on historical latency.
  * Minimum sample gate (`>= 10` checks).
  * Cached results to avoid retraining on every web request.
  * Dedicated Anomaly Insights view.
- [ ] **Notification Center**:
  * Email alerts (Gmail SMTP / Mailpit).
  * In-app notifications with read/unread status and mark-all-read.
  * Optional Slack and Discord webhook alerts with URL validation.
  * Alert cooldowns to prevent notification floods.

### Phase 6: SaaS UX Patterns, Onboarding & Settings
- [ ] Implement all 20 SaaS UX Patterns:
  1. Optimistic UI mutations.
  2. Skeleton loaders for cards, tables, charts.
  3. Design palette & tokens.
  4. Persistent, collapsible sidebar.
  5. Empty, loading, and error states.
  6. Configuration autosave drafts.
  7. Debounced search inputs.
  8. Throttled health check actions.
  9. Smart form validation (Zod / frontend + Pydantic backend).
  10. Bulk actions.
  11. Reusable data tables with pagination.
  12. Advanced multi-criteria filters.
  13. Command palette (`Ctrl+K` / `Cmd+K`).
  14. Tier-based UI badges (Free / Pro indicators without fake paywalls).
  15. First-monitor onboarding wizard.
  16. Referral architecture documentation.
  17. Custom 404 page.
  18. Mobile-responsive drawers & touch-friendly tap targets.
  19. Destructive action modals with verification.
  20. Graceful error recovery with retry buttons.
- [ ] Settings Page: Profile, Security, Active Sessions, Notifications, Appearance, Data Export, Delete Account.
- [ ] Legal Pages: Privacy Policy & Terms of Service.

### Phase 7: Security Hardening, Error Tracking & Backups
- [ ] Security headers middleware (CSP, HSTS, X-Frame-Options, X-Content-Type-Options).
- [ ] Fernet encryption for sensitive monitor custom headers and webhook URLs in DB.
- [ ] Audit logging middleware for key user actions.
- [ ] Sentry error tracking integration (optional, safe fallback when DSN missing).
- [ ] PostHog product analytics integration (optional, safe fallback when token missing).
- [ ] Database backup and restore scripts (`scripts/backup_db.py`, `scripts/restore_db.py`).

### Phase 8: Automated Verification, CI/CD & Deployment
- [ ] Pytest suite: Auth, token rotation, SSRF prevention, monitor CRUD, health checks, incidents, anomalies, rate limits.
- [ ] Frontend type check and build verification.
- [ ] GitHub Actions CI workflow (`.github/workflows/ci.yml`).
- [ ] Production Dockerfile and docker-compose configurations.
- [ ] Documentation: `.env.example`, architecture, deployment, and restore guides.
