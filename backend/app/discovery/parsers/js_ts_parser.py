import re
from app.discovery.base import FrameworkParser, NormalizedEndpoint, join_paths

EXPRESS_ROUTE_RE = re.compile(
    r"""(?P<obj>\b[A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(?P<method>get|post|put|patch|delete|head|options)\s*\(\s*(?P<quote>['"`])(?P<path>[^'"`]+)(?P=quote)""",
    re.MULTILINE,
)

EXPRESS_USE_RE = re.compile(
    r"""\bapp\s*\.\s*use\s*\(\s*(?P<quote>['"`])(?P<prefix>[^'"`]+)(?P=quote)\s*,\s*(?P<target>[A-Za-z_$][A-Za-z0-9_$]*)""",
    re.MULTILINE,
)

EXPRESS_AUTH_HINT_RE = re.compile(r"\b(auth|authenticate|verifyToken|requireAuth|jwt|passport)\b", re.IGNORECASE)

NEST_CONTROLLER_RE = re.compile(
    r"""@Controller\s*\(\s*(?:(?P<quote>['"`])(?P<prefix>[^'"`]*)(?P=quote))?\s*\)""",
    re.MULTILINE,
)

NEST_METHOD_RE = re.compile(
    r"""@(?P<method>Get|Post|Put|Patch|Delete|Head|Options)\s*\(\s*(?:(?P<quote>['"`])(?P<path>[^'"`]*)(?P=quote))?\s*\)""",
    re.MULTILINE,
)

NEST_GUARD_RE = re.compile(r"@UseGuards\s*\(", re.MULTILINE)

NEXT_APP_EXPORT_RE = re.compile(
    r"""export\s+(?:async\s+)?(?:function|const)\s+(?P<method>GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b""",
    re.MULTILINE,
)


def _line_number(content: str, offset: int) -> int:
    return content.count("\n", 0, offset) + 1


class JsTsParser(FrameworkParser):
    """Static analyzer for Express.js, NestJS, and Next.js API routes."""

    framework_name = "Express.js / NestJS / Next.js"

    def parse_files(self, files: dict[str, str], backend_dir: str = "") -> tuple[list[NormalizedEndpoint], list[str]]:
        endpoints: list[NormalizedEndpoint] = []
        warnings: list[str] = []

        # Collect app.use("/prefix", routerVar) mappings across files
        mount_prefixes: dict[str, list[str]] = {}
        for rel_path, content in files.items():
            if not rel_path.endswith((".js", ".ts", ".mjs", ".cjs")):
                continue
            for m in EXPRESS_USE_RE.finditer(content):
                target = m.group("target")
                prefix = m.group("prefix")
                mount_prefixes.setdefault(target, []).append(prefix)

        for rel_path, content in files.items():
            lower_path = rel_path.lower()

            # 1. Next.js App Router: .../app/**/route.(ts|js)
            if re.search(r"(?:^|/)app/.+/route\.(ts|js)$", lower_path) or lower_path.endswith("app/route.ts") or lower_path.endswith("app/route.js"):
                # Convert file path to route path
                idx = lower_path.find("app/")
                sub = rel_path[idx + 4 :] if idx != -1 else rel_path
                sub = re.sub(r"/route\.(ts|js)$", "", sub, flags=re.IGNORECASE)
                # Strip Next.js route groups like (marketing)
                segments = [s for s in sub.split("/") if s and not (s.startswith("(") and s.endswith(")"))]
                route_path = "/" + "/".join(segments)
                for m in NEXT_APP_EXPORT_RE.finditer(content):
                    method = m.group("method").upper()
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=route_path,
                            framework="Next.js",
                            discovery_method="STATIC_ANALYSIS",
                            confidence="HIGH",
                            operation_name=f"{method} {route_path}",
                            source_file=rel_path,
                            source_line=_line_number(content, m.start()),
                        )
                    )
                continue

            # 2. Next.js Pages Router: .../pages/api/**/*.(ts|js)
            if "/pages/api/" in lower_path or lower_path.startswith("pages/api/"):
                if not lower_path.endswith((".ts", ".js")):
                    continue
                idx = lower_path.find("pages/api/")
                sub = rel_path[idx + len("pages/") :]
                sub = re.sub(r"\.(ts|js)$", "", sub, flags=re.IGNORECASE)
                sub = re.sub(r"/index$", "", sub, flags=re.IGNORECASE)
                route_path = "/" + sub.strip("/")
                # Pages router handles requests via default handler; inspect method checks if present
                detected_methods = set(re.findall(r"""req\.method\s*===?\s*['"`](GET|POST|PUT|PATCH|DELETE)['"`]""", content))
                if not detected_methods:
                    detected_methods = {"GET"}
                    confidence = "MEDIUM"
                    reason = "Next.js Pages API handler; HTTP method inferred as GET (inspect req.method branching)."
                else:
                    confidence = "HIGH"
                    reason = None
                for method in sorted(detected_methods):
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=route_path,
                            framework="Next.js",
                            discovery_method="STATIC_ANALYSIS",
                            confidence=confidence,
                            confidence_reason=reason,
                            operation_name=f"{method} {route_path}",
                            source_file=rel_path,
                            source_line=1,
                        )
                    )
                continue

            if not lower_path.endswith((".js", ".ts", ".mjs", ".cjs")):
                continue

            # 3. NestJS Controllers
            ctrl_match = NEST_CONTROLLER_RE.search(content)
            if ctrl_match and "@nestjs/" in content:
                ctrl_prefix = ctrl_match.group("prefix") or ""
                has_guard = bool(NEST_GUARD_RE.search(content))
                for m in NEST_METHOD_RE.finditer(content):
                    method = m.group("method").upper()
                    sub_path = m.group("path") or ""
                    full_path = join_paths(ctrl_prefix, sub_path)
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=full_path,
                            framework="NestJS",
                            discovery_method="STATIC_ANALYSIS",
                            confidence="HIGH",
                            source_file=rel_path,
                            source_line=_line_number(content, m.start()),
                            auth_requirements=["NestJS Guard"] if has_guard else [],
                        )
                    )
                continue

            # 4. Express.js routes
            for m in EXPRESS_ROUTE_RE.finditer(content):
                obj = m.group("obj")
                method = m.group("method").upper()
                raw_path = m.group("path")
                if not raw_path.startswith("/") and "${" not in raw_path:
                    continue

                # Check if template string has unresolved interpolation
                if "${" in raw_path:
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=raw_path,
                            framework="Express.js",
                            discovery_method="STATIC_ANALYSIS",
                            confidence="LOW",
                            confidence_reason="Dynamic template literal in route path requires manual review.",
                            source_file=rel_path,
                            source_line=_line_number(content, m.start()),
                        )
                    )
                    continue

                # Check surrounding snippet for auth middleware hints
                line_start = content.rfind("\n", 0, m.start()) + 1
                line_end = content.find("\n", m.end())
                call_line = content[line_start : line_end if line_end != -1 else len(content)]
                auth_hints = ["Auth Middleware"] if EXPRESS_AUTH_HINT_RE.search(call_line) else []

                # Resolve mount prefixes if obj != app
                prefixes = [""]
                if obj != "app":
                    file_stem = rel_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                    matched_prefixes: list[str] = []
                    for target_var, prefs in mount_prefixes.items():
                        if target_var == obj or file_stem.lower() in target_var.lower():
                            matched_prefixes.extend(prefs)
                    if matched_prefixes:
                        prefixes = list(dict.fromkeys(matched_prefixes))

                for pref in prefixes:
                    full_path = join_paths(pref, raw_path)
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=full_path,
                            framework="Express.js",
                            discovery_method="STATIC_ANALYSIS",
                            confidence="HIGH",
                            source_file=rel_path,
                            source_line=_line_number(content, m.start()),
                            auth_requirements=auth_hints,
                        )
                    )

        return endpoints, warnings
