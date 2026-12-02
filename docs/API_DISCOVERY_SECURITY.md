# API Discovery — Security & Safety Architecture

1. **Zero Code Execution**:
   - Repository source files are parsed strictly as static data (`ast.parse`, regex syntax analyzers, `json.loads`, `yaml.safe_load`).
   - `npm install`, `pip install`, Maven/Gradle builds, Dockerfiles, and repository scripts are never executed.
2. **Path & Size Guardrails**:
   - Rejects path traversal (`..`, leading `/`), binary files, dependency directories (`node_modules/`, `.venv/`, `vendor/`, `dist/`, `build/`), and secret files (`.env`, `.env.production`, `credentials.json`, `*.pem`).
   - Enforces `MAX_REPO_SIZE_KB = 250_000`, `MAX_TREE_FILES = 2000`, `MAX_FILE_BYTES = 512_000`, and `MAX_SPEC_BYTES = 2_000_000`.
3. **SSRF & DNS Rebinding Protection**:
   - All deployment base URLs, live OpenAPI URLs, and endpoint connection tests pass through `validate_url_safe()` and `verify_connection_level_ip()` to block loopbacks, RFC1918 private networks, carrier-grade NAT, and cloud metadata IPs (`169.254.169.254`).
4. **Safe Method & Sensitive Route Policy**:
   - `POST`, `PUT`, `PATCH`, `DELETE`, and sensitive paths (`/payment`, `/checkout`, `/delete`, `/reset`, `/admin`, `/logout`) are disabled by default and require explicit user authorization (`authorize_unsafe_method=True`).
   - Endpoints with unresolved path parameters cannot be tested or monitored until configured.
5. **Credential Encryption & AI Privacy**:
   - Deployment environment tokens/headers are encrypted at rest with Fernet AES-128-CBC and never returned in plaintext or sent to AI providers.
   - AI-assisted discovery is opt-in (`ai_opt_in_confirmed=True`), redacts secrets, limits snippet size, and frames code as untrusted data.
6. **Webhook & Tenant Security**:
   - GitHub webhooks require valid HMAC-SHA256 (`X-Hub-Signature-256`) over the raw body, enforce a 1 MB payload cap, and deduplicate by `X-GitHub-Delivery`.
   - Every repository, environment, scan, and endpoint route enforces `user_id == current_user.id`.
