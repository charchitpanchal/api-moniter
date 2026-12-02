# Automatic API Discovery — Testing & Verification Guide

## 1. Backend Automated Tests
- **Unit Tests** (`backend/tests/unit/test_discovery_engine.py`):
  - GitHub URL parsing & validation (valid, invalid host, missing repo).
  - Safe path filtering (blocks `.env`, `node_modules/`, `../`, binary files).
  - OpenAPI 3.x parsing, local `$ref` resolution, server URL extraction, and safety classification.
  - Python AST parser for FastAPI (`APIRouter` + `include_router` prefixes) and Flask (`Blueprint` prefixes).
  - JS/TS parser for Express.js (`app.use` prefix resolution), NestJS (`@Controller`/`@Get`), and Next.js (`app/**/route.ts`).
  - Spring Boot parser (`@RestController` + `@RequestMapping` + `@GetMapping`/`@PostMapping`).
  - Full discovery pipeline deduplication, framework detection, and deployment URL suggestions.
- **Integration Tests** (`backend/tests/integration/test_repository_discovery_api.py`):
  - Public repository import, background scan, endpoint inventory, SSRF rejection on `169.254.169.254`, safe bulk monitor creation, idempotent duplicate prevention, and HMAC-SHA256 webhook signature validation & `X-GitHub-Delivery` deduplication.

## 2. Frontend & End-to-End Tests
- **Playwright E2E Suite** (`frontend/e2e/discovery.spec.ts`):
  - Navigates to `/repositories`, opens the 7-step Connection Wizard, verifies Public & Private options.
  - Navigates to `/discovery` and verifies endpoint inventory filtering.
- **Run Commands**:
  ```powershell
  # Backend tests
  backend/.venv/Scripts/python -m pytest backend/tests

  # Frontend unit tests
  npm --prefix frontend test -- --run

  # Playwright E2E tests
  cd frontend; npx playwright test
  ```
