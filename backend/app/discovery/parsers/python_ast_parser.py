import ast
import logging
from typing import Any

from app.discovery.base import FrameworkParser, NormalizedEndpoint, join_paths

logger = logging.getLogger("discovery.python_ast")

FASTAPI_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


def _str_const(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _extract_methods_list(node: ast.AST | None) -> list[str]:
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        methods = []
        for elt in node.elts:
            val = _str_const(elt)
            if val:
                methods.append(val.upper())
        return methods or ["GET"]
    val = _str_const(node)
    return [val.upper()] if val else ["GET"]


def _detect_fastapi_auth_in_func(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    auth_hints: list[str] = []
    all_args = list(func_node.args.posonlyargs) + list(func_node.args.args) + list(func_node.args.kwonlyargs)
    defaults = [None] * (len(all_args) - len(func_node.args.defaults)) + list(func_node.args.defaults)
    for arg, default in zip(all_args, defaults):
        if isinstance(default, ast.Call):
            func_name = ""
            if isinstance(default.func, ast.Name):
                func_name = default.func.id
            elif isinstance(default.func, ast.Attribute):
                func_name = default.func.attr
            if func_name in ("Depends", "Security") and default.args:
                dep_arg = default.args[0]
                dep_name = ""
                if isinstance(dep_arg, ast.Name):
                    dep_name = dep_arg.id
                elif isinstance(dep_arg, ast.Attribute):
                    dep_name = dep_arg.attr
                if any(k in dep_name.lower() for k in ("user", "auth", "token", "bearer", "api_key", "apikey", "oauth")):
                    auth_hints.append(f"Depends({dep_name})")
    return auth_hints


def _detect_query_params_in_func(func_node: ast.FunctionDef | ast.AsyncFunctionDef, path: str) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = []
    ignored = {"self", "cls", "db", "request", "response", "background_tasks", "current_user"}
    all_args = list(func_node.args.args) + list(func_node.args.kwonlyargs)
    for arg in all_args:
        name = arg.arg
        if name in ignored or f"{{{name}}}" in path:
            continue
        # Check if it's a Query(...) or primitive type annotation
        ann = arg.annotation
        ann_name = ""
        if isinstance(ann, ast.Name):
            ann_name = ann.id
        if ann_name in ("str", "int", "float", "bool"):
            params.append({
                "name": name,
                "in": "query",
                "required": False,
                "type": ann_name,
            })
    return params


class PythonAstParser(FrameworkParser):
    """
    Zero-execution Python AST analyzer for FastAPI and Flask.
    Resolves APIRouter/Blueprint prefixes and cross-file include_router/register_blueprint calls.
    """

    framework_name = "FastAPI / Flask"

    def parse_files(self, files: dict[str, str], backend_dir: str = "") -> tuple[list[NormalizedEndpoint], list[str]]:
        endpoints: list[NormalizedEndpoint] = []
        warnings: list[str] = []

        # Collect per-file ASTs, router definitions, and include_router registrations
        parsed_trees: dict[str, ast.Module] = {}
        # module_path_hint -> router_var -> prefix
        file_router_prefixes: dict[str, dict[str, str]] = {}
        # (imported_module_hint, router_attr_or_var) -> list of mount prefixes
        mounted_prefixes: dict[str, list[str]] = {}
        unresolved_mounts: list[str] = []

        for rel_path, content in files.items():
            if not rel_path.endswith(".py"):
                continue
            try:
                tree = ast.parse(content, filename=rel_path)
                parsed_trees[rel_path] = tree
            except SyntaxError as e:
                warnings.append(f"SyntaxError while parsing {rel_path}:{e.lineno}: {e.msg}")
                continue

        # Pass 1: Identify APIRouter / Blueprint prefixes and include_router / register_blueprint calls
        for rel_path, tree in parsed_trees.items():
            router_vars: dict[str, str] = {}
            imports_map: dict[str, str] = {}  # local_alias -> module_dotted_path

            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    for alias in node.names:
                        local_name = alias.asname or alias.name
                        imports_map[local_name] = f"{node.module}.{alias.name}"
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        local_name = alias.asname or alias.name
                        imports_map[local_name] = alias.name

                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                    call = node.value
                    callee = ""
                    if isinstance(call.func, ast.Name):
                        callee = call.func.id
                    elif isinstance(call.func, ast.Attribute):
                        callee = call.func.attr

                    if callee in ("APIRouter", "Blueprint"):
                        prefix = ""
                        for kw in call.keywords:
                            if kw.arg in ("prefix", "url_prefix"):
                                p_val = _str_const(kw.value)
                                if p_val is not None:
                                    prefix = p_val
                                else:
                                    unresolved_mounts.append(f"{rel_path}:{node.lineno} dynamic {callee} prefix")
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                router_vars[target.id] = prefix

                # Detect app.include_router(...) or app.register_blueprint(...)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr in ("include_router", "register_blueprint") and node.args:
                        mount_prefix = ""
                        dynamic_mount = False
                        for kw in node.keywords:
                            if kw.arg in ("prefix", "url_prefix"):
                                p_val = _str_const(kw.value)
                                if p_val is not None:
                                    mount_prefix = p_val
                                else:
                                    dynamic_mount = True
                        if dynamic_mount:
                            unresolved_mounts.append(f"{rel_path}:{node.lineno} dynamic {node.func.attr} prefix")
                            continue

                        target_arg = node.args[0]
                        key = None
                        if isinstance(target_arg, ast.Attribute) and isinstance(target_arg.value, ast.Name):
                            mod_name = imports_map.get(target_arg.value.id, target_arg.value.id)
                            key = f"{mod_name}.{target_arg.attr}"
                        elif isinstance(target_arg, ast.Name):
                            key = imports_map.get(target_arg.id, f"{rel_path}:{target_arg.id}")
                        if key:
                            mounted_prefixes.setdefault(key, []).append(mount_prefix)

            file_router_prefixes[rel_path] = router_vars

        if unresolved_mounts:
            warnings.extend([f"Unresolved dynamic prefix: {m}" for m in unresolved_mounts[:10]])

        # Pass 2: Extract route decorators from every Python file
        for rel_path, tree in parsed_trees.items():
            router_vars = file_router_prefixes.get(rel_path, {})
            mod_dotted = rel_path.removesuffix(".py").replace("/", ".")
            is_flask_file = "flask" in ast.dump(tree).lower() and "fastapi" not in ast.dump(tree).lower()

            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue

                for dec in node.decorator_list:
                    if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                        continue

                    attr_name = dec.func.attr.lower()
                    obj_name = dec.func.value.id if isinstance(dec.func.value, ast.Name) else ""

                    # FastAPI decorators: @app.get("/..."), @router.post("/...")
                    if attr_name in FASTAPI_METHODS or attr_name == "api_route":
                        raw_path = _str_const(dec.args[0]) if dec.args else None
                        if raw_path is None:
                            for kw in dec.keywords:
                                if kw.arg == "path":
                                    raw_path = _str_const(kw.value)
                        if raw_path is None:
                            warnings.append(f"Ambiguous route path in {rel_path}:{node.lineno}")
                            continue

                        methods = [attr_name.upper()]
                        if attr_name == "api_route":
                            methods = ["GET"]
                            for kw in dec.keywords:
                                if kw.arg == "methods":
                                    methods = _extract_methods_list(kw.value)

                        router_prefix = router_vars.get(obj_name, "")
                        # Check if this router was mounted in another file with an extra prefix
                        mount_candidates: list[str] = []
                        for mount_key, prefs in mounted_prefixes.items():
                            if mount_key.endswith(f".{obj_name}") and any(
                                part in mod_dotted for part in mount_key.split(".")[:-1] if part not in ("app", "api", "routes")
                            ):
                                mount_candidates.extend(prefs)
                            elif mount_key == f"{rel_path}:{obj_name}":
                                mount_candidates.extend(prefs)
                            elif obj_name == "router" and mod_dotted.endswith(mount_key.rsplit(".", 1)[0]):
                                mount_candidates.extend(prefs)

                        prefixes_to_emit = mount_candidates or [""]
                        auth_reqs = _detect_fastapi_auth_in_func(node)
                        doc = ast.get_docstring(node)

                        for mp in prefixes_to_emit:
                            full_path = join_paths(mp, router_prefix, raw_path)
                            q_params = _detect_query_params_in_func(node, full_path)
                            for m in methods:
                                endpoints.append(
                                    NormalizedEndpoint(
                                        http_method=m,
                                        path=full_path,
                                        framework="FastAPI",
                                        discovery_method="STATIC_ANALYSIS",
                                        confidence="HIGH",
                                        operation_name=node.name,
                                        summary=doc.splitlines()[0] if doc else node.name.replace("_", " ").title(),
                                        description=doc,
                                        source_file=rel_path,
                                        source_line=node.lineno,
                                        required_parameters=q_params,
                                        auth_requirements=auth_reqs,
                                    )
                                )

                    # Flask decorators: @app.route("/...", methods=["GET", "POST"])
                    elif attr_name == "route":
                        raw_path = _str_const(dec.args[0]) if dec.args else None
                        if raw_path is None:
                            continue
                        methods = ["GET"]
                        for kw in dec.keywords:
                            if kw.arg == "methods":
                                methods = _extract_methods_list(kw.value)

                        bp_prefix = router_vars.get(obj_name, "")
                        full_path = join_paths(bp_prefix, raw_path)
                        doc = ast.get_docstring(node)
                        fw = "Flask" if is_flask_file or obj_name in router_vars else "Flask"

                        for m in methods:
                            endpoints.append(
                                NormalizedEndpoint(
                                    http_method=m,
                                    path=full_path,
                                    framework=fw,
                                    discovery_method="STATIC_ANALYSIS",
                                    confidence="HIGH",
                                    operation_name=node.name,
                                    summary=doc.splitlines()[0] if doc else node.name.replace("_", " ").title(),
                                    description=doc,
                                    source_file=rel_path,
                                    source_line=node.lineno,
                                )
                            )

        return endpoints, warnings
