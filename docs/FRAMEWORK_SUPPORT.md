# Supported Backend Frameworks & Discovery Coverage

The Automatic API Discovery Engine uses **OpenAPI / Swagger specifications** as the primary source of truth whenever present, and falls back to **zero-execution static source code analysis** (AST and syntax parsers).

---

## Implemented & Tested Frameworks

| Framework | Language | Discovery Method | Prefix / Router Resolution | Auth Detection |
| :--- | :--- | :--- | :--- | :--- |
| **OpenAPI 3.x & Swagger 2.0** | Language-agnostic | JSON & YAML (`yaml.safe_load`) + local `$ref` | `servers` & `basePath` | `securitySchemes` / `securityDefinitions` |
| **FastAPI** | Python | Python `ast` (`@app.*`, `@router.*`, `api_route`) | `APIRouter(prefix=...)` + `include_router(..., prefix=...)` | `Depends(...)` / `Security(...)` |
| **Flask** | Python | Python `ast` (`@app.route`, `@bp.route`) | `Blueprint(..., url_prefix=...)` | — |
| **Express.js** | JS / TS | Static syntax parser (`app.get/post/...`, `router.*`) | `app.use('/prefix', router)` | Auth middleware hints |
| **NestJS** | TypeScript | Decorator parser (`@Controller`, `@Get/@Post/...`) | Controller prefix + method path | `@UseGuards(...)` |
| **Next.js** | JS / TS | App Router (`app/**/route.ts\|js`) & Pages Router (`pages/api/**`) | File-system route segments | — |
| **Spring Boot** | Java / Kotlin | Annotation parser (`@RestController`, `@RequestMapping`, `@GetMapping`, etc.) | Class-level + method-level paths | `@PreAuthorize` / `@Secured` |

---

## Detected (OpenAPI-Recommended / Partial Support)
Manifest detection (`framework_detector.py`) also identifies **Django REST Framework**, **Fastify**, **Go Gin**, **Go Fiber**, **Laravel**, and **ASP.NET Core**, and warns the user when static route coverage is partial unless an OpenAPI/Swagger spec is provided.

## Known Limitations
- Dynamically computed route strings (e.g., template literals with variables, runtime loops registering routes) are flagged as `LOW` confidence and never auto-activated.
- External `$ref` URLs in OpenAPI specs are intentionally not fetched to prevent SSRF.
