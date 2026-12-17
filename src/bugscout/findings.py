"""Finding normalization, evidence sanitization, validation and deduplication."""
from __future__ import annotations

import hashlib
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
    r"(?i)([?&][a-z0-9_.-]+=)[^&#\s]+"
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")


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
            return safe_url(value) or sanitize_text(value)
        return sanitize_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:500]


def _finding_id(category: str, url: str, title: str) -> str:
    digest = hashlib.sha256(f"{category}|{url}|{title}".encode("utf-8")).hexdigest()[:12]
    return f"BS-{digest.upper()}"


def normalize_findings(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate candidate structure, redact evidence, and group duplicate observations.

    This validates evidence shape and provenance, not the underlying application behavior.
    Findings retain status observed_not_manually_verified until reproduced.
    """
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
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
        key = (category, url, title)
        if key in grouped:
            grouped[key]["occurrence_count"] += 1
            continue
        grouped[key] = {
            "id": _finding_id(category, url, title),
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
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    return sorted(
        grouped.values(),
        key=lambda item: (severity_order[item["severity"]], item["category"], item["url"], item["title"]),
    )
