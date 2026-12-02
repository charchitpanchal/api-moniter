import json
import re
from typing import Iterable


def detect_framework(file_paths: Iterable[str], manifest_contents: dict[str, str]) -> tuple[str, list[str]]:
    """
    Detects the primary backend framework and language clues from manifest files
    and repository structure without executing any code.
    Returns (primary_framework, detected_frameworks_list).
    """
    paths_lower = [p.lower() for p in file_paths]
    detected: list[str] = []

    # 1. Python manifests (requirements.txt, pyproject.toml, Pipfile)
    py_text = ""
    for fname, content in manifest_contents.items():
        lower_name = fname.lower().rsplit("/", 1)[-1]
        if lower_name in ("requirements.txt", "pyproject.toml", "pipfile", "setup.py"):
            py_text += "\n" + content.lower()

    if "fastapi" in py_text:
        detected.append("FastAPI")
    if "flask" in py_text:
        detected.append("Flask")
    if "djangorestframework" in py_text or "django" in py_text:
        detected.append("Django REST Framework")

    # 2. Node.js / TypeScript package.json
    for fname, content in manifest_contents.items():
        if fname.lower().endswith("package.json"):
            try:
                pkg = json.loads(content)
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                dep_keys = {k.lower() for k in deps.keys()}
                if "@nestjs/core" in dep_keys or "@nestjs/common" in dep_keys:
                    detected.append("NestJS")
                if "next" in dep_keys and any(
                    ("/api/" in p or p.endswith("/route.ts") or p.endswith("/route.js")) for p in paths_lower
                ):
                    detected.append("Next.js")
                if "express" in dep_keys:
                    detected.append("Express.js")
                if "fastify" in dep_keys:
                    detected.append("Fastify")
            except Exception:
                pass

    # 3. Java (pom.xml / build.gradle)
    for fname, content in manifest_contents.items():
        lower_name = fname.lower().rsplit("/", 1)[-1]
        if lower_name in ("pom.xml", "build.gradle", "build.gradle.kts"):
            if "spring-boot-starter-web" in content.lower() or "springframework.boot" in content.lower():
                detected.append("Spring Boot")

    # 4. Go / C# / PHP hints
    for fname, content in manifest_contents.items():
        lower_name = fname.lower().rsplit("/", 1)[-1]
        if lower_name == "go.mod":
            if "github.com/gin-gonic/gin" in content:
                detected.append("Go Gin")
            elif "github.com/gofiber/fiber" in content:
                detected.append("Go Fiber")
        elif lower_name == "composer.json" and "laravel/framework" in content.lower():
            detected.append("Laravel")

    if any(p.endswith(".csproj") for p in paths_lower):
        for fname, content in manifest_contents.items():
            if fname.lower().endswith(".csproj") and "microsoft.aspnetcore" in content.lower():
                detected.append("ASP.NET Core")

    # 5. Fallback heuristic based on file paths if manifests are missing
    if not detected:
        if any(p.endswith("route.ts") or p.endswith("route.js") or "/pages/api/" in p for p in paths_lower):
            detected.append("Next.js")
        elif any(p.endswith(".java") and ("controller" in p or "resource" in p) for p in paths_lower):
            detected.append("Spring Boot")
        elif any(p.endswith(".py") for p in paths_lower):
            detected.append("Python (FastAPI/Flask)")
        elif any(p.endswith(".js") or p.endswith(".ts") for p in paths_lower):
            detected.append("Express.js")

    primary = detected[0] if detected else "Unknown"
    return primary, detected
