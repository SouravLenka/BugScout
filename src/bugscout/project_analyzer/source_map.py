"""Bounded, metadata-only extraction of routes, forms, API paths and components.

Source text is processed locally and never returned or persisted. Only compact
symbol/path hints and source locations are exposed in the project manifest.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

SOURCE_SUFFIXES = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".html", ".htm", ".py", ".php"}
MAX_SOURCE_FILE_BYTES = 256_000
MAX_TOTAL_SOURCE_BYTES = 4_000_000
MAX_SOURCE_FILES = 2_000
MAX_HINTS_PER_KIND = 500

_ROUTE_PATTERNS = (
    ("react-router", re.compile(r"""<Route\b[^>]*?\bpath\s*=\s*["']([^"'?#]+)""")),
    ("route-config", re.compile(r"""\bpath\s*:\s*["']([^"'?#]+)""")),
    ("flask-fastapi", re.compile(r"""@(?:app|router|blueprint)\.(?:get|post|put|patch|delete|options|route)\s*\(\s*["']([^"'?#]+)""")),
    ("django", re.compile(r"""\b(?:path|re_path)\s*\(\s*["']([^"'?#]+)""")),
)
_FORM_PATTERN = re.compile(r"""<form\b([^>]*)>(.*?)</form\s*>""", re.IGNORECASE | re.DOTALL)
_ATTR_PATTERN = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_INPUT_PATTERN = re.compile(r"""<(input|select|textarea|button)\b([^>]*)>""", re.IGNORECASE)
_API_PATTERNS = (
    ("fetch", re.compile(r"""\bfetch\s*\(\s*["']([^"']+)["']""")),
    ("fetch-template", re.compile(r"""\bfetch\s*\(\s*`([^`]+)`""")),
    ("axios", re.compile(r"""\baxios\.(?:get|post|put|patch|delete|request)\s*\(\s*["']([^"']+)["']""")),
    ("http-client", re.compile(r"""\b(?:url|endpoint)\s*:\s*["']([^"']+)["']""")),
    ("python-request", re.compile(r"""\brequests\.(?:get|post|put|patch|delete)\s*\(\s*["']([^"']+)["']""")),
    ("server-route", re.compile(r"""\b(?:app|router|server)\.(?:get|post|put|patch|delete|options|all)\s*\(\s*["']([^"']+)["']""")),
    ("pathname-match", re.compile(r"""\b(?:url\.)?pathname\s*(?:===|==)\s*["']([^"']+)["']""")),
)
_COMPONENT_PATTERN = re.compile(
    r"""(?:export\s+(?:default\s+)?(?:function|class)\s+|(?:function|class)\s+|(?:const|let)\s+)([A-Z][A-Za-z0-9_]*)"""
)


def _line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _clean_path(value: str) -> str | None:
    value = value.strip()
    if not value or value.startswith(("http://", "https://", "//", "data:", "javascript:")):
        return None
    if any(ord(char) < 32 for char in value):
        return None
    parts = urlsplit(value)
    path = parts.path
    if not path:
        return None
    if not path.startswith(("/", "./", "../")) and not re.match(r"^[A-Za-z0-9_~.-]+(?:/|$)", path):
        return None
    return path[:300]


def _attrs(raw: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for match in _ATTR_PATTERN.finditer(raw):
        result[match.group(1).lower()] = match.group(2) if match.group(2) else match.group(3)
    return result


def _read_source(path: Path) -> str | None:
    try:
        if path.is_symlink() or path.stat().st_size > MAX_SOURCE_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _add_unique(target: list[dict], item: dict, key_fields: tuple[str, ...]) -> None:
    key = tuple(item.get(field) for field in key_fields)
    if not any(tuple(existing.get(field) for field in key_fields) == key for existing in target):
        if len(target) < MAX_HINTS_PER_KIND:
            target.append(item)


def extract_project_map(root: Path, files: list[Path]) -> dict[str, list]:
    """Extract bounded source hints without retaining source snippets or values."""
    routes: list[dict] = []
    forms: list[dict] = []
    api_endpoints: list[dict] = []
    components: list[dict] = []
    total_bytes = 0
    scanned = 0

    for path in files:
        if scanned >= MAX_SOURCE_FILES or total_bytes >= MAX_TOTAL_SOURCE_BYTES:
            break
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if path.name.endswith((".min.js", ".map")) or path.name in {".env", ".env.local"}:
            continue
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_SOURCE_FILE_BYTES or total_bytes + size > MAX_TOTAL_SOURCE_BYTES:
            continue
        text = _read_source(path)
        if text is None:
            continue
        scanned += 1
        total_bytes += size
        relative = str(path.relative_to(root)).replace("\\", "/")

        for kind, pattern in _ROUTE_PATTERNS:
            for match in pattern.finditer(text):
                route = _clean_path(match.group(1))
                if route:
                    _add_unique(routes, {
                        "path": route, "source": relative,
                        "line": _line_number(text, match.start()), "kind": kind,
                    }, ("path", "source", "kind"))

        parts = Path(relative).parts
        if path.name in {"page.js", "page.jsx", "page.ts", "page.tsx"} and parts and parts[0] == "app":
            route_parts = list(parts[1:])
            if route_parts and route_parts[-1].startswith("page."):
                route_parts.pop()
            route = "/" + "/".join(part for part in route_parts if not (part.startswith("(") and part.endswith(")")))
            route = route.rstrip("/") or "/"
            _add_unique(routes, {
                "path": route, "source": relative, "line": 1, "kind": "next-app-router",
            }, ("path", "source", "kind"))
        elif parts and parts[0] == "pages" and path.stem not in {"_app", "_document", "_error"}:
            route_parts = list(parts[1:])
            if route_parts:
                route_parts[-1] = path.stem
            route = "/" + "/".join(part for part in route_parts if part != "index")
            route = route.rstrip("/") or "/"
            _add_unique(routes, {
                "path": route, "source": relative, "line": 1, "kind": "next-pages-router",
            }, ("path", "source", "kind"))

        for form_match in _FORM_PATTERN.finditer(text):
            attributes = _attrs(form_match.group(1))
            action = _clean_path(attributes.get("action", ""))
            fields = []
            body = form_match.group(2)
            for field_match in _INPUT_PATTERN.finditer(body):
                field_attrs = _attrs(field_match.group(2))
                field_type = field_attrs.get("type", "text").lower()
                fields.append({
                    "tag": field_match.group(1).lower(),
                    "type": field_type[:40],
                    "name": field_attrs.get("name", "")[:100],
                    "id": field_attrs.get("id", "")[:100],
                    "required": bool(re.search(r"\brequired\b", field_match.group(2), re.IGNORECASE)),
                })
            _add_unique(forms, {
                "source": relative, "line": _line_number(text, form_match.start()),
                "action": action, "method": attributes.get("method", "get").lower(),
                "fields": fields[:50],
            }, ("source", "line"))

        for kind, pattern in _API_PATTERNS:
            for match in pattern.finditer(text):
                raw_endpoint = re.sub(r"\$\{[^}]+\}", ":param", match.group(1))
                endpoint = _clean_path(raw_endpoint)
                if endpoint and endpoint.startswith("/"):
                    _add_unique(api_endpoints, {
                        "path": endpoint, "source": relative,
                        "line": _line_number(text, match.start()), "kind": kind,
                    }, ("path", "source", "kind"))

        if path.suffix.lower() in {".jsx", ".tsx", ".vue", ".svelte"}:
            for match in _COMPONENT_PATTERN.finditer(text):
                _add_unique(components, {
                    "name": match.group(1), "source": relative,
                    "line": _line_number(text, match.start()),
                }, ("name", "source"))

    return {
        "routes": routes,
        "forms": forms,
        "api_endpoints": api_endpoints,
        "components": components,
    }


def correlate_runtime_url(runtime_url: str, routes: list[dict]) -> dict | None:
    """Match a browser URL to an extracted route, including common dynamic segments."""
    runtime_path = urlsplit(runtime_url).path.rstrip("/") or "/"
    runtime_parts = runtime_path.strip("/").split("/") if runtime_path != "/" else []
    for route in routes:
        route_path = str(route.get("path", "/")).rstrip("/") or "/"
        route_parts = route_path.strip("/").split("/") if route_path != "/" else []
        if len(runtime_parts) != len(route_parts):
            continue
        matched = True
        for expected, actual in zip(route_parts, runtime_parts):
            dynamic = (
                (expected.startswith(":") and len(expected) > 1)
                or (expected.startswith("[") and expected.endswith("]"))
                or (expected.startswith("<") and expected.endswith(">"))
            )
            if not dynamic and expected != actual:
                matched = False
                break
        if matched:
            return {"route": route_path, "source": route.get("source"), "line": route.get("line"), "kind": route.get("kind")}
    return None
