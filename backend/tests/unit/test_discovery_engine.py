import json
import pytest
from fastapi import HTTPException

from app.discovery.engine import run_discovery_pipeline
from app.discovery.openapi_parser import parse_openapi_spec
from app.discovery.parsers.js_ts_parser import JsTsParser
from app.discovery.parsers.python_ast_parser import PythonAstParser
from app.discovery.parsers.spring_boot_parser import SpringBootParser
from app.services.github_client import is_safe_repo_path, parse_github_url


def test_parse_github_url_valid_and_invalid():
    assert parse_github_url("https://github.com/tiangolo/fastapi") == ("tiangolo", "fastapi")
    assert parse_github_url("https://github.com/owner/repo.git") == ("owner", "repo")

    with pytest.raises(HTTPException) as exc:
        parse_github_url("https://gitlab.com/owner/repo")
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException):
        parse_github_url("https://github.com/onlyowner")


def test_safe_repo_path_filters_secrets_and_binaries():
    assert is_safe_repo_path("backend/app/main.py") is True
    assert is_safe_repo_path(".env") is False
    assert is_safe_repo_path("backend/.env.production") is False
    assert is_safe_repo_path("node_modules/express/index.js") is False
    assert is_safe_repo_path("../etc/passwd") is False
    assert is_safe_repo_path("assets/logo.png") is False


def test_openapi_3_parser_extracts_routes_and_local_refs():
    spec = {
        "openapi": "3.0.3",
        "info": {"title": "Sample", "version": "1.0.0"},
        "servers": [{"url": "https://api.sample-service.com/v1"}],
        "components": {
            "securitySchemes": {"BearerAuth": {"type": "http", "scheme": "bearer"}},
            "schemas": {
                "User": {"type": "object", "properties": {"id": {"type": "integer"}}},
            },
        },
        "paths": {
            "/users/{user_id}": {
                "get": {
                    "operationId": "getUser",
                    "summary": "Fetch user",
                    "security": [{"BearerAuth": []}],
                    "parameters": [{"name": "user_id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                    "responses": {
                        "200": {"description": "OK", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/User"}}}}
                    },
                },
                "delete": {
                    "operationId": "deleteUser",
                    "responses": {"204": {"description": "Deleted"}},
                },
            }
        },
    }
    eps, servers, warns = parse_openapi_spec(json.dumps(spec), "openapi.json", "FastAPI")
    assert warns == []
    assert servers == ["https://api.sample-service.com/v1"]
    assert len(eps) == 2

    get_ep = next(e for e in eps if e.http_method == "GET")
    fin_get = get_ep.finalize()
    assert fin_get["path"] == "/users/{user_id}"
    assert fin_get["auth_requirements"] == ["http:bearer"]
    assert fin_get["requires_configuration"] is True
    assert fin_get["monitoring_eligible"] is True

    del_ep = next(e for e in eps if e.http_method == "DELETE")
    fin_del = del_ep.finalize()
    assert fin_del["monitoring_eligible"] is False


def test_python_ast_parser_fastapi_and_flask():
    files = {
        "app/routes/users.py": (
            "from fastapi import APIRouter, Depends\n"
            "router = APIRouter(prefix='/users')\n"
            "@router.get('/{id}')\n"
            "def get_user(id: int, current_user=Depends(get_current_user)):\n"
            "    return {'id': id}\n"
        ),
        "app/main.py": (
            "from fastapi import FastAPI\n"
            "from app.routes import users\n"
            "app = FastAPI()\n"
            "app.include_router(users.router, prefix='/api')\n"
        ),
        "flask_app.py": (
            "from flask import Flask, Blueprint\n"
            "bp = Blueprint('health', __name__, url_prefix='/v1')\n"
            "@bp.route('/health', methods=['GET', 'HEAD'])\n"
            "def health():\n"
            "    return 'ok'\n"
        ),
    }
    eps, warns = PythonAstParser().parse_files(files)
    paths = {(e.http_method, e.path) for e in eps}
    assert ("GET", "/api/users/{id}") in paths
    assert ("GET", "/v1/health") in paths
    assert ("HEAD", "/v1/health") in paths


def test_js_ts_parser_express_nestjs_nextjs():
    files = {
        "src/routes/orders.js": "const router = require('express').Router();\nrouter.get('/:orderId', getOrder);\nrouter.post('/', createOrder);\n",
        "src/app.js": "const express = require('express');\nconst ordersRouter = require('./routes/orders');\nconst app = express();\napp.use('/api/orders', ordersRouter);\n",
        "src/users.controller.ts": "import { Controller, Get, Post } from '@nestjs/common';\n@Controller('users')\nexport class UsersController {\n  @Get(':id') findOne() {}\n  @Post() create() {}\n}\n",
        "app/api/status/route.ts": "export async function GET() { return Response.json({ ok: true }); }\n",
    }
    eps, warns = JsTsParser().parse_files(files)
    paths = {(e.http_method, e.path, e.framework) for e in eps}
    assert ("GET", "/api/orders/:orderId", "Express.js") in paths
    assert ("POST", "/api/orders", "Express.js") in paths
    assert ("GET", "/users/:id", "NestJS") in paths
    assert ("POST", "/users", "NestJS") in paths
    assert ("GET", "/api/status", "Next.js") in paths


def test_spring_boot_parser():
    files = {
        "src/main/java/com/example/ProductController.java": (
            "@RestController\n"
            "@RequestMapping(\"/api/products\")\n"
            "public class ProductController {\n"
            "    @GetMapping(\"/{id}\")\n"
            "    public Product getById() { return null; }\n"
            "    @PostMapping\n"
            "    public Product create() { return null; }\n"
            "}\n"
        )
    }
    eps, warns = SpringBootParser().parse_files(files)
    paths = {(e.http_method, e.path) for e in eps}
    assert ("GET", "/api/products/{id}") in paths
    assert ("POST", "/api/products") in paths


@pytest.mark.asyncio
async def test_full_discovery_pipeline_deduplicates_and_detects_framework():
    files = {
        "requirements.txt": "fastapi==0.115.0\nuvicorn\n",
        "main.py": "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/ping')\ndef ping(): return {'ok': True}\n",
        "render.yaml": "services:\n  - type: web\n    url: https://my-demo-api.onrender.com\n",
    }
    result = await run_discovery_pipeline(files, list(files.keys()))
    assert result["primary_framework"] == "FastAPI"
    assert len(result["endpoints"]) == 1
    assert result["endpoints"][0]["path"] == "/ping"
    assert any("my-demo-api.onrender.com" in s["url"] for s in result["suggested_urls"])
