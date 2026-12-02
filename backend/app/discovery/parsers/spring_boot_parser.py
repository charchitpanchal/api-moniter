import re
from app.discovery.base import FrameworkParser, NormalizedEndpoint, join_paths

SPRING_CLASS_RE = re.compile(r"@(?:RestController|Controller)\b")
SPRING_CLASS_MAPPING_RE = re.compile(
    r"""@RequestMapping\s*\(\s*(?:(?:value|path)\s*=\s*)?["']([^"']+)["']""",
    re.MULTILINE,
)

SPRING_METHOD_MAPPING_RE = re.compile(
    r"""@(?P<ann>GetMapping|PostMapping|PutMapping|PatchMapping|DeleteMapping|RequestMapping)\s*(?:\(\s*(?P<args>[^)]*)\))?""",
    re.MULTILINE,
)

SPRING_PREAUTH_RE = re.compile(r"@PreAuthorize\b|@Secured\b|@RolesAllowed\b")


def _extract_spring_path(args: str | None) -> str:
    if not args:
        return ""
    m = re.search(r"""(?:(?:value|path)\s*=\s*)?["']([^"']+)["']""", args)
    return m.group(1) if m else ""


def _extract_spring_methods(ann: str, args: str | None) -> list[str]:
    mapping = {
        "GetMapping": "GET",
        "PostMapping": "POST",
        "PutMapping": "PUT",
        "PatchMapping": "PATCH",
        "DeleteMapping": "DELETE",
    }
    if ann in mapping:
        return [mapping[ann]]
    if args:
        found = re.findall(r"RequestMethod\.(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)", args)
        if found:
            return found
    return ["GET"]


class SpringBootParser(FrameworkParser):
    """Static analyzer for Java Spring Boot @RestController endpoints."""

    framework_name = "Spring Boot"

    def parse_files(self, files: dict[str, str], backend_dir: str = "") -> tuple[list[NormalizedEndpoint], list[str]]:
        endpoints: list[NormalizedEndpoint] = []
        warnings: list[str] = []

        for rel_path, content in files.items():
            if not rel_path.endswith((".java", ".kt")):
                continue
            if not SPRING_CLASS_RE.search(content):
                continue

            class_pos = SPRING_CLASS_RE.search(content).start()
            # Look for @RequestMapping before or right around class declaration
            header_slice = content[: class_pos + 300]
            class_prefix = ""
            cm = SPRING_CLASS_MAPPING_RE.search(header_slice)
            if cm:
                class_prefix = cm.group(1)

            has_class_auth = bool(SPRING_PREAUTH_RE.search(header_slice))

            for m in SPRING_METHOD_MAPPING_RE.finditer(content):
                # Skip class-level @RequestMapping if it was the one we already captured
                if cm and m.start() == cm.start():
                    continue
                ann = m.group("ann")
                args = m.group("args")
                sub_path = _extract_spring_path(args)
                methods = _extract_spring_methods(ann, args)
                full_path = join_paths(class_prefix, sub_path)
                line_no = content.count("\n", 0, m.start()) + 1

                # Check nearby lines for @PreAuthorize
                nearby = content[max(0, m.start() - 120) : m.end() + 120]
                auth_reqs = ["Spring Security"] if (has_class_auth or SPRING_PREAUTH_RE.search(nearby)) else []

                for method in methods:
                    endpoints.append(
                        NormalizedEndpoint(
                            http_method=method,
                            path=full_path,
                            framework="Spring Boot",
                            discovery_method="STATIC_ANALYSIS",
                            confidence="HIGH",
                            source_file=rel_path,
                            source_line=line_no,
                            auth_requirements=auth_reqs,
                        )
                    )

        return endpoints, warnings
