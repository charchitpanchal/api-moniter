# PulseAPI — AI-Powered API Monitoring & Automatic API Discovery Platform

A production-ready SaaS platform for synthetic API monitoring, incident management, Isolation Forest anomaly detection, AI root-cause analysis, and **GitHub-integrated Automatic API Discovery**.

## Key Features
- **GitHub Integration & Automatic API Discovery**:
  - Import public GitHub repositories by URL or connect private repositories via read-only GitHub App.
  - Discover endpoints from **OpenAPI 3.x / Swagger 2.0** specs or zero-execution static source analysis (**FastAPI**, **Flask**, **Express.js**, **NestJS**, **Next.js**, **Spring Boot**).
  - Safe bulk monitor creation, dynamic parameter configuration, encrypted environment auth, and continuous webhook push synchronization.
- **Synthetic Monitoring & Incident Lifecycle**:
  - Concurrent APScheduler probes with Redis distributed locking, exponential backoff retries, per-monitor failure/latency thresholds, and automatic recovery detection.
- **AI & ML Observability**:
  - Scikit-learn Isolation Forest latency anomaly detection and structured LLM root-cause analysis (Groq / OpenAI).
- **Security Hardening**:
  - Argon2id password hashing, rotating HttpOnly refresh cookies with reuse detection, double-submit CSRF protection, Fernet encryption at rest, and connection-level SSRF / DNS rebinding defense.

## Documentation
- [Implementation Plan](docs/API_DISCOVERY_IMPLEMENTATION_PLAN.md)
- [System Architecture](docs/API_DISCOVERY_ARCHITECTURE.md)
- [Supported Frameworks](docs/FRAMEWORK_SUPPORT.md)
- [GitHub App Setup Guide](docs/GITHUB_APP_SETUP.md)
- [Security Architecture](docs/API_DISCOVERY_SECURITY.md)
- [Testing Guide](docs/API_DISCOVERY_TESTING.md)
- [Final Discovery Report](docs/API_DISCOVERY_REPORT.md)
