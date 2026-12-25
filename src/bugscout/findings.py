"""Finding normalization, evidence sanitization, validation and deduplication."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

SEVERITIES = {"critical", "high", "medium", "low", "info"}
CONFIDENCES = {"high", "medium", "low"}
REQUIRED_FIELDS = {
    "category", "title", "severity", "confidence", "url",
    "expected", "actual", "evidence",
}
SENSITIVE_KEYS = {
    "authorization", "cookie", "password", "passwd", "secret",
    "token", "access_token", "refresh_token", "api_key", "apikey",
    "client_secret", "clientsecret", "credential", "credentials", "set-cookie", "x-api-key",
}
_QUERY_SECRET = re.compile(
    r"(?i)((?:[?&]|\b)(?:authorization|cookie|password|passwd|secret|token|access_token|refresh_token|api_key|apikey|client_secret|credential|credentials)[a-z0-9_.-]*\s*=\s*)[^&#\s,;]+"
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_UUID = re.compile(r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
_ISO_TIMESTAMP = re.compile(r"\b\d{4}-\d\d-\d\d[T ][\d:.+-]+Z?\b")
_LONG_NUMBER = re.compile(r"\b\d{5,}\b")


def safe_url(value: str) -> str:
    """Remove query strings and fragments so reports never retain URL credentials."""
    try:
        parts = urlsplit(value)
        if (
            parts.scheme not in {"http", "https"}
            or parts.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parts.username is not None
            or parts.password is not None
        ):
            return ""
        return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", "", ""))
    except ValueError:
        return ""


def sanitize_text(value: str) -> str:
    value = _QUERY_SECRET.sub(r"\1[REDACTED]", value)
    value = _BEARER.sub("Bearer [REDACTED]", value)
    return value[:4000]


def sanitize_payload(value: Any, key: str = "", depth: int = 0) -> Any:
    """Bound and redact arbitrary captured evidence before it reaches report files."""
    if key.casefold() in SENSITIVE_KEYS:
        return "[REDACTED]"
    if depth >= 6:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        return {
            str(child_key)[:100]: sanitize_payload(child, str(child_key), depth + 1)
            for child_key, child in list(value.items())[:100]
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_payload(item, key, depth + 1) for item in list(value)[:100]]
    if isinstance(value, str):
        if key.casefold() in {"url", "href", "src", "action", "target"}:
            return safe_url(value) or "[REDACTED_URL]"
        return sanitize_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:500]


def _identity_text(value: Any) -> str:
    text = sanitize_text(str(value or ""))
    text = _UUID.sub("<uuid>", text)
    text = _ISO_TIMESTAMP.sub("<timestamp>", text)
    return _LONG_NUMBER.sub("<number>", text)[:1000]


def _evidence_identity(evidence: Any) -> str:
    """Select stable evidence fields that distinguish separate defects."""
    if not isinstance(evidence, dict):
        return ""
    element = evidence.get("element")
    if isinstance(element, dict):
        fields = (
            "selector", "element_id", "tag", "role", "type", "name", "id",
            "aria_label", "aria_labelledby", "href", "src",
        )
        identity = {key: element[key] for key in fields if element.get(key) not in (None, "")}
        if identity:
            return json_identity(identity)
    request = evidence.get("request")
    if isinstance(request, dict):
        request_url = _url_identity(str(request.get("url", "")))
        failure = _identity_text(request.get("failure", ""))
        if request_url or failure:
            return json_identity({"request_url": request_url, "failure": failure})
    for key in ("page_error", "console", "resource", "duplicate_ids", "viewport_check", "heading"):
        if evidence.get(key) not in (None, "", [], {}):
            return json_identity({key: evidence[key]})
    return json_identity(evidence)


def _url_identity(value: str) -> str:
    """Retain a request's origin and path while dropping credentials and query data."""
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return ""
        host = parts.hostname.lower()
        port = f":{parts.port}" if parts.port else ""
        return urlunsplit((parts.scheme.lower(), host + port, parts.path or "/", "", ""))
    except ValueError:
        return ""


def json_identity(value: Any) -> str:
    """Serialize identity data after removing volatile and sensitive text."""
    sanitized = sanitize_payload(value)

    def normalize(item: Any) -> Any:
        if isinstance(item, dict):
            return {str(key): normalize(child) for key, child in sorted(item.items())}
        if isinstance(item, list):
            return [normalize(child) for child in item]
        if isinstance(item, str):
            return _identity_text(item)
        return item

    return json.dumps(normalize(sanitized), sort_keys=True, ensure_ascii=False)


def finding_id(category: str, url: str, title: str, evidence: Any) -> str:
    identity = _evidence_identity(evidence)
    digest = hashlib.sha256(f"{category}|{url}|{title}|{identity}".encode("utf-8")).hexdigest()[:12]
    return f"BS-{digest.upper()}"


def normalize_findings(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate candidate structure, redact evidence, and group duplicate observations.

    This validates evidence shape and provenance, not the underlying application behavior.
    Findings retain status observed_not_manually_verified until reproduced.
    """
    grouped: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        if not isinstance(candidate, dict) or not REQUIRED_FIELDS.issubset(candidate):
            continue
        category = str(candidate.get("category", "")).strip().lower()[:80]
        title = str(candidate.get("title", "")).strip()[:240]
        severity = str(candidate.get("severity", "")).lower()
        confidence = str(candidate.get("confidence", "")).lower()
        url = safe_url(str(candidate.get("url", "")))
        expected = str(candidate.get("expected", "")).strip()[:1000]
        actual = str(candidate.get("actual", "")).strip()[:1000]
        evidence = sanitize_payload(candidate.get("evidence"))
        if (
            not category or not title or severity not in SEVERITIES
            or confidence not in CONFIDENCES or not url
            or not expected or not actual or not isinstance(evidence, dict) or not evidence
        ):
            continue
        key = finding_id(category, url, title, candidate.get("evidence"))
        if key in grouped:
            grouped[key]["occurrence_count"] += 1
            continue
        normalized = {
            "id": key,
            "category": category,
            "title": title,
            "severity": severity,
            "confidence": confidence,
            "url": url,
            "expected": sanitize_text(expected),
            "actual": sanitize_text(actual),
            "evidence": evidence,
            "status": "observed_not_manually_verified",
            "occurrence_count": 1,
        }
        if candidate.get("recommended_fix"):
            normalized["recommended_fix"] = sanitize_text(str(candidate["recommended_fix"]))[:1000]
        if isinstance(candidate.get("action_sequence"), list):
            normalized["action_sequence"] = sanitize_payload(candidate["action_sequence"][:20])
        grouped[key] = normalized
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    return sorted(
        grouped.values(),
        key=lambda item: (severity_order[item["severity"]], item["category"], item["url"], item["title"]),
    )
