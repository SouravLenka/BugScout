"""Conservative deterministic checks over captured browser evidence."""
from __future__ import annotations
import hashlib
from typing import Any

def _finding(category: str, title: str, severity: str, confidence: str, url: str, actual: str, evidence: dict[str, Any]) -> dict[str, Any]:
    key = hashlib.sha256(f"{category}|{url}|{title}".encode()).hexdigest()[:12]
    return {"id": f"BS-{key.upper()}", "category": category, "title": title, "severity": severity, "confidence": confidence, "url": url, "expected": "The page should load and expose usable, accessible content without browser errors.", "actual": actual, "evidence": evidence, "status": "observed_not_manually_verified"}

def detect_findings(observation: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn explicit browser signals into traceable findings; avoid speculative claims."""
    findings: list[dict[str, Any]] = []
    url = str(observation.get("url", ""))
    page = observation.get("page") if isinstance(observation.get("page"), dict) else {}
    status = observation.get("http_status")
    if isinstance(status, int) and status >= 400:
        findings.append(_finding("http", f"Application returned HTTP {status}", "high" if status >= 500 else "medium", "high", url, f"Initial document response status was {status}.", {"http_status": status}))
    for error in observation.get("page_errors", [])[:30]:
        findings.append(_finding("javascript", "Uncaught page exception", "high", "high", url, str(error), {"page_error": str(error)}))
    for error in observation.get("console_errors", [])[:30]:
        findings.append(_finding("console", "Browser console error", "medium", "medium", url, str(error.get("text", "")), {"console": error}))
    for request in observation.get("failed_requests", [])[:50]:
        findings.append(_finding("network", "Network request failed", "medium", "medium", url, str(request.get("failure") or "Request failed"), {"request": request}))
    if page.get("horizontalOverflow"):
        findings.append(_finding("layout", "Horizontal page overflow detected", "low", "medium", url, "Document width exceeds the viewport width.", {"viewport": page.get("viewport")}))
    for button in page.get("buttons", []):
        if not button.get("text", "").strip() and not button.get("aria_label", "").strip():
            findings.append(_finding("accessibility", "Button has no accessible name", "low", "medium", url, "A visible button has no text label or captured accessible label.", {"button": button}))
    for image in page.get("images", []):
        if not image.get("alt_present"):
            findings.append(_finding("accessibility", "Image is missing alternative text", "low", "high", url, "A visible image does not have an alt attribute.", {"image": image}))
    return list({item["id"]: item for item in findings}.values())
