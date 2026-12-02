# Automatic API Discovery — System Architecture

```mermaid
flowchart LR
    GH["GitHub REST API / Webhooks"] -->|"Public URL or GitHub App JWT"| Client["GitHubClient + Redis Cache"]
    Client -->|"Safe Tree & File Fetch"| Engine["Discovery Engine"]
    Engine -->|"Primary"| OpenAPI["OpenAPI 3.x / Swagger 2.0 Parser"]
    Engine -->|"Fallback"| Static["Static Parsers (Python AST, JS/TS, Spring Boot)"]
    Engine -->|"Opt-in Fallback"| AI["Privacy-Guarded AI Discovery"]
    OpenAPI & Static & AI --> Norm["Endpoint Normalizer & Diff Engine"]
    Norm --> DB[("PostgreSQL Discovery Tables")]
    DB --> Bulk["Safe Bulk Monitor Creator"]
    Bulk --> Mon["Existing Monitoring & Incident Engine"]
```

## Core Data Model Relationships
- `users` 1:N `github_installations` 1:N `connected_repositories`
- `connected_repositories` 1:N `deployment_environments`, `repository_scans`, `discovered_endpoints`
- `discovered_endpoints` 1:N `endpoint_versions` (linked to `repository_scans`)
- `discovered_endpoints` + `deployment_environments` -> `endpoint_monitor_links` -> `monitored_apis`
- `webhook_deliveries` provides idempotent `X-GitHub-Delivery` tracking.
