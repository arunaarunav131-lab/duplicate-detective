"""Read endpoints out of Spring controllers, Flask/FastAPI apps and OpenAPI specs.

Nothing is imported or executed: Python is parsed with `ast`, Java with regular
expressions, and specs with a safe YAML loader.
"""
import ast
import json
import re
from pathlib import Path

import yaml

from .models import Endpoint

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "build", "dist", "target", "__pycache__", "test", "tests"}
MAX_FILE_BYTES = 1_000_000
HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def scan_workspace(root: Path) -> list[Endpoint]:
    """Treat every folder directly under `root` as one repository."""
    root = Path(root)
    endpoints = []
    for repo in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        endpoints += scan_repo(repo)
    return endpoints


def scan_repo(repo: Path) -> list[Endpoint]:
    java, python, specs = {}, {}, {}
    for file in sorted(repo.rglob("*")):
        relative = file.relative_to(repo)
        if SKIP_DIRS & set(relative.parts[:-1]) or file.is_symlink() or not file.is_file():
            continue
        bucket = {".java": java, ".py": python, ".yaml": specs, ".yml": specs, ".json": specs}.get(file.suffix)
        if bucket is None or file.stat().st_size > MAX_FILE_BYTES:
            continue
        bucket[relative.as_posix()] = file.read_text(encoding="utf-8", errors="replace")

    found = _spring(repo.name, java) + _python(repo.name, python) + _openapi(repo.name, specs)
    unique = {}
    for endpoint in found:  # a service may have both code and a spec; keep the code
        unique.setdefault(endpoint.id, endpoint)
    return list(unique.values())


def join_path(*parts: str) -> str:
    path = "/" + "/".join(p.strip("/") for p in parts if p and p.strip("/"))
    path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", path)          # Flask: <int:id>
    return re.sub(r"\{(\w+):[^/]*\}", r"{\1}", path)            # Spring/FastAPI: {id:regex}


# --- Spring -----------------------------------------------------------------

MAPPING = re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\b\s*(\((?:[^()]|\([^()]*\))*\))?")
ANNOTATIONS = r"(?:\s*@\w+(?:\s*\((?:[^()]|\([^()]*\))*\))?)*\s*"
MODIFIERS = r"(?:(?:public|protected|private|static|final|abstract)\s+)*"
CLASS_AFTER = re.compile(ANNOTATIONS + MODIFIERS + r"(?:class|interface)\s")
METHOD_AFTER = re.compile(ANNOTATIONS + MODIFIERS + r"([\w<>\[\],.?\s]+?)\s+(\w+)\s*\(")
JAVADOC_BEFORE = re.compile(r"/\*\*((?:(?!\*/).)*)\*/" + ANNOTATIONS + r"$", re.S)


def _spring(repo: str, files: dict[str, str]) -> list[Endpoint]:
    files = {name: _blank_comments(code) for name, code in files.items()}
    types = {}
    for code in files.values():
        types.update(_java_types(code))

    endpoints = []
    for name, code in files.items():
        prefix = ""
        for match in MAPPING.finditer(code):
            kind, args = match.group(1), match.group(2) or ""
            path = _mapping_path(args)
            if CLASS_AFTER.match(code, match.end()):
                prefix = path
                continue
            signature = METHOD_AFTER.match(code, match.end())
            if not signature:
                continue
            verb = re.search(r"RequestMethod\.(\w+)", args)
            method = kind.upper() if kind != "Request" else (verb.group(1) if verb else "GET")
            params = code[signature.end():_closing(code, signature.end() - 1)]
            doc = JAVADOC_BEFORE.search(code, 0, match.start())
            endpoints.append(Endpoint(
                repo=repo, method=method, path=join_path(prefix, path), handler=signature.group(2),
                summary=_clean_javadoc(doc.group(1)) if doc else "",
                inputs=_java_inputs(params, types), outputs=_java_outputs(signature.group(1), types),
                file=name, line=code.count("\n", 0, match.start()) + 1,
            ))
    return endpoints


def _blank_comments(code: str) -> str:
    """Remove comments but keep Javadoc, strings and line numbers."""
    pattern = re.compile(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', re.S)

    def replace(match):
        text = match.group(0)
        if text.startswith('"') or text.startswith("/**"):
            return text
        return re.sub(r"[^\n]", " ", text)

    return pattern.sub(replace, code)


def _mapping_path(args: str) -> str:
    named = re.search(r'(?:value|path)\s*=\s*\{?\s*"([^"]*)"', args)
    bare = re.match(r'\(\s*\{?\s*"([^"]*)"', args)
    found = named or bare
    return found.group(1) if found else ""


def _closing(code: str, start: int) -> int:
    depth = 0
    for i in range(start, len(code)):
        depth += {"(": 1, ")": -1}.get(code[i], 0)
        if depth == 0:
            return i
    return len(code)


def _split(params: str) -> list[str]:
    parts, depth, current = [], 0, ""
    for char in params:
        depth += {"(": 1, "<": 1, ")": -1, ">": -1}.get(char, 0)
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    return [p.strip() for p in [*parts, current] if p.strip()]


def _java_types(code: str) -> dict[str, list[str]]:
    types = {}
    for match in re.finditer(r"\brecord\s+(\w+)\s*\(", code):
        body = code[match.end():_closing(code, match.end() - 1)]
        types[match.group(1)] = [p.split()[-1] for p in _split(body)]
    for match in re.finditer(r"\bclass\s+(\w+)[^{]*\{", code):
        fields = re.findall(r"private\s+(?!static)(?:final\s+)?[\w<>,.\s]+?\s+(\w+)\s*(?:=[^;]*)?;", code[match.end():])
        types.setdefault(match.group(1), fields)
    return types


def _java_inputs(params: str, types: dict) -> list[str]:
    names = []
    for param in _split(params):
        if not re.search(r"@(RequestBody|PathVariable|RequestParam)", param):
            continue
        pieces = re.sub(r"@\w+(\([^)]*\))?", " ", param).split()
        if len(pieces) < 2:
            continue
        java_type, name = pieces[-2], pieces[-1]
        names += types.get(java_type, [name])
    return names


def _java_outputs(return_type: str, types: dict) -> list[str]:
    return [f for t in re.findall(r"\w+", return_type) for f in types.get(t, [])]


def _clean_javadoc(text: str) -> str:
    text = re.sub(r"^\s*\*", " ", text, flags=re.M).split("@param")[0].split("@return")[0]
    return " ".join(re.sub(r"<[^>]+>|\{@\w+|\}", " ", text).split())


# --- Flask and FastAPI ------------------------------------------------------

def _python(repo: str, files: dict[str, str]) -> list[Endpoint]:
    trees = {}
    for name, code in files.items():
        try:
            trees[name] = ast.parse(code)
        except SyntaxError:
            continue  # Python 2 or a template; nothing useful to read

    types = {
        node.name: [f.target.id for f in node.body if isinstance(f, ast.AnnAssign) and isinstance(f.target, ast.Name)]
        for tree in trees.values() for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
    }
    endpoints = []
    for name, tree in trees.items():
        prefixes = _router_prefixes(tree)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                for method, router, path, response in _route(decorator):
                    endpoints.append(Endpoint(
                        repo=repo, method=method, path=join_path(prefixes.get(router, ""), path),
                        handler=node.name, summary=" ".join((ast.get_docstring(node) or "").split()),
                        inputs=_python_inputs(node, types),
                        outputs=_annotation_fields(response or node.returns, types),
                        file=name, line=node.lineno,
                    ))
    return endpoints


def _router_prefixes(tree: ast.AST) -> dict[str, str]:
    prefixes = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and isinstance(node.targets[0], ast.Name):
            for keyword in node.value.keywords:
                if keyword.arg in ("prefix", "url_prefix") and isinstance(keyword.value, ast.Constant):
                    prefixes[node.targets[0].id] = str(keyword.value.value)
    return prefixes


def _route(decorator: ast.AST):
    """Yield (method, router name, path, response model) for a route decorator."""
    if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
            and isinstance(decorator.func.value, ast.Name) and decorator.args
            and isinstance(decorator.args[0], ast.Constant) and isinstance(decorator.args[0].value, str)):
        return
    router, kind, path = decorator.func.value.id, decorator.func.attr, decorator.args[0].value
    options = {k.arg: k.value for k in decorator.keywords}
    if kind in HTTP_METHODS:
        yield kind.upper(), router, path, options.get("response_model")
    elif kind == "route":
        listed = options.get("methods")
        methods = [e.value for e in listed.elts if isinstance(e, ast.Constant)] if isinstance(listed, (ast.List, ast.Tuple)) else ["GET"]
        for method in methods:
            yield method.upper(), router, path, None


def _annotation_fields(annotation, types: dict) -> list[str]:
    if annotation is None:
        return []
    return [f for n in ast.walk(annotation) if isinstance(n, ast.Name) for f in types.get(n.id, [])]


def _python_inputs(node, types: dict) -> list[str]:
    names = []
    for arg in node.args.args + node.args.kwonlyargs:
        if arg.arg in ("self", "request", "db", "session"):
            continue
        names += _annotation_fields(arg.annotation, types) or [arg.arg]
    for child in ast.walk(node):  # Flask: request.args.get("x"), request.json["x"]
        key = None
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) and child.func.attr == "get" and child.args:
            key, source = child.args[0], child.func.value
        elif isinstance(child, ast.Subscript):
            key, source = child.slice, child.value
        if isinstance(key, ast.Constant) and isinstance(key.value, str) and _is_request_data(source):
            names.append(key.value)
    return list(dict.fromkeys(names))


def _is_request_data(node) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr in ("args", "json", "form")
            and isinstance(node.value, ast.Name) and node.value.id == "request")


# --- OpenAPI ----------------------------------------------------------------

def _openapi(repo: str, files: dict[str, str]) -> list[Endpoint]:
    endpoints = []
    for name, content in files.items():
        try:
            spec = json.loads(content) if name.endswith(".json") else yaml.safe_load(content)
        except (ValueError, yaml.YAMLError, RecursionError):
            continue
        if not isinstance(spec, dict) or not ({"openapi", "swagger"} & spec.keys()):
            continue
        for path, operations in (spec.get("paths") or {}).items():
            for method, operation in (operations or {}).items():
                if method not in HTTP_METHODS or not isinstance(operation, dict):
                    continue
                shared = operations.get("parameters") or []
                parameters = [_resolve(spec, p) for p in shared + (operation.get("parameters") or [])]
                ok = next((r for code, r in (operation.get("responses") or {}).items() if str(code).startswith("2")), {})
                endpoints.append(Endpoint(
                    repo=repo, method=method.upper(), path=join_path(spec.get("basePath", ""), path),
                    handler=operation.get("operationId", ""),
                    summary=" ".join(filter(None, [operation.get("summary"), operation.get("description")])),
                    inputs=[p["name"] for p in parameters if "name" in p] + _schema_fields(spec, operation.get("requestBody")),
                    outputs=_schema_fields(spec, ok), file=name,
                ))
    return endpoints


def _resolve(spec: dict, node) -> dict:
    for _ in range(10):  # a spec can contain circular references
        if not (isinstance(node, dict) and "$ref" in node):
            break
        target = spec
        for key in str(node["$ref"]).lstrip("#/").split("/"):
            target = target.get(key, {}) if isinstance(target, dict) else {}
        node = target
    return node if isinstance(node, dict) else {}


def _schema_fields(spec: dict, body) -> list[str]:
    content = _resolve(spec, body).get("content") or {}
    schema = _resolve(spec, next(iter(content.values()), {}).get("schema"))
    if schema.get("type") == "array":
        schema = _resolve(spec, schema.get("items"))
    return list((schema.get("properties") or {}).keys())
