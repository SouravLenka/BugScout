"""Conservative deterministic checks over captured browser evidence."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from bugscout.findings import finding_id


def _finding(
    category: str,
    title: str,
    severity: str,
    confidence: str,
    url: str,
    actual: str,
    evidence: dict[str, Any],
    expected: str | None = None,
) -> dict[str, Any]:
    return {
        "id": finding_id(category, url, title, evidence),
        "category": category,
        "title": title,
        "severity": severity,
        "confidence": confidence,
        "url": url,
        "expected": expected or "The page should load and expose usable, accessible content without browser errors.",
        "actual": actual,
        "evidence": evidence,
        "status": "observed_not_manually_verified",
    }


def detect_findings(observation: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn explicit browser signals into traceable findings; avoid speculative claims."""
    findings: list[dict[str, Any]] = []
    url = str(observation.get("url", ""))
    page = observation.get("page") if isinstance(observation.get("page"), dict) else {}
    status = observation.get("http_status")
    if observation.get("navigation_error"):
        message = str(observation["navigation_error"])
        findings.append(_finding(
            "navigation", "Page navigation failed", "medium", "high", url,
            message[:1000], {"navigation_error": message[:1000]},
            "The observed same-origin page should load successfully.",
        ))
    if isinstance(status, int) and status >= 400:
        findings.append(_finding(
            "http", f"Application returned HTTP {status}",
            "high" if status >= 500 else "medium", "high", url,
            f"Initial document response status was {status}.",
            {"http_status": status},
        ))
    headings = page.get("headings", [])
    h1_text = " ".join(
        str(item.get("text", "")).casefold()
        for item in headings if isinstance(item, dict) and item.get("level") == 1
    )
    page_text = str(page.get("text", "")).casefold()
    if status == 404 or ("page not found" in h1_text and "404" in page_text):
        findings.append(_finding(
            "navigation", "Observed route renders a not-found page", "medium", "high", url,
            "The navigated route displayed a 404 or explicit not-found page indicator.",
            {"http_status": status, "h1": h1_text[:240]},
            "Observed application links should lead to a supported page.",
        ))
    for error in observation.get("page_errors", [])[:30]:
        findings.append(_finding(
            "javascript", "Uncaught page exception", "high", "high", url,
            str(error), {"page_error": str(error)},
        ))
    blocked_external = bool(observation.get("blocked_external_requests"))
    for error in observation.get("console_errors", [])[:30]:
        # Chromium emits this generic error after BugScout deliberately aborts an external request.
        if blocked_external and "Failed to load resource: net::ERR_FAILED" in str(error.get("text", "")):
            continue
        findings.append(_finding(
            "console", "Browser console error", "medium", "medium", url,
            str(error.get("text", "")), {"console": error},
        ))
    for request in observation.get("failed_requests", [])[:50]:
        failure = str(request.get("failure", ""))
        if any(marker in failure.casefold() for marker in ("err_aborted", "aborterror", "request was aborted")):
            continue
        findings.append(_finding(
            "network", "Network request failed", "medium", "medium", url,
            str(request.get("failure") or "Request failed"), {"request": request},
        ))

    for check in observation.get("responsive_checks", [])[:10]:
        if check.get("horizontal_overflow"):
            profile = str(check.get("profile", "unknown"))
            findings.append(_finding(
                "responsive", f"Horizontal overflow at {profile} viewport",
                "medium" if profile == "mobile" else "low", "high", url,
                f"Document width {check.get('document_width')}px exceeds viewport width {check.get('width')}px.",
                {"viewport_check": check},
                "Content should fit the viewport without unintended horizontal scrolling.",
            ))
    if not observation.get("responsive_checks") and page.get("horizontalOverflow"):
        findings.append(_finding(
            "layout", "Horizontal page overflow detected", "low", "medium", url,
            "Document width exceeds the viewport width.", {"viewport": page.get("viewport")},
        ))

    for button in page.get("buttons", [])[:150]:
        if not button.get("text", "").strip() and not button.get("aria_label", "").strip() and not button.get("title", "").strip():
            findings.append(_finding(
                "accessibility", "Button has no accessible name", "low", "high", url,
                "A visible button has no text, aria-label, or title.", {"element": button},
                "Every interactive button should expose a programmatic accessible name.",
            ))
    for link in page.get("links", [])[:150]:
        if not link.get("text", "").strip():
            findings.append(_finding(
                "accessibility", "Link has no accessible name", "low", "high", url,
                "A visible link has no captured text or accessible label.", {"element": link},
                "Every link should expose a programmatic accessible name.",
            ))
    for image in page.get("images", [])[:150]:
        if not image.get("alt_present"):
            findings.append(_finding(
                "accessibility", "Image is missing alternative text", "low", "high", url,
                "A visible image does not have an alt attribute.", {"element": image},
                "Images should have appropriate alternative text or an explicit empty alt for decorative images.",
            ))
        image_src = str(image.get("src", ""))
        try:
            image_url = urlsplit(image_src)
            is_local_image = (
                image_url.scheme in {"http", "https"}
                and image_url.hostname in {"127.0.0.1", "localhost", "::1"}
            )
        except ValueError:
            is_local_image = False
        if image.get("loaded") is False and is_local_image:
            findings.append(_finding(
                "resource", "Image resource failed to load", "medium", "high", url,
                "A visible image did not complete loading with non-zero natural dimensions.",
                {"element": image},
            ))
    for field in page.get("fields", [])[:150]:
        if (
            field.get("type") not in {"hidden", "submit", "button", "reset", "image"}
            and not field.get("has_associated_label")
            and not field.get("aria_label")
            and not field.get("aria_labelledby")
        ):
            findings.append(_finding(
                "accessibility", "Form control has no associated label", "low", "high", url,
                "A visible form control has no associated label or captured ARIA naming attribute.",
                {"element": field},
                "Every form control should have a programmatic label.",
            ))

    headings = page.get("headings", [])
    if headings and not any(item.get("level") == 1 for item in headings):
        findings.append(_finding(
            "accessibility", "Page has no level-one heading", "info", "medium", url,
            "No visible h1 element was found in the captured heading structure.",
            {"headings": headings[:30]},
        ))
    previous_level = 0
    for heading in headings[:100]:
        level = heading.get("level")
        if isinstance(level, int) and previous_level and level > previous_level + 1:
            findings.append(_finding(
                "accessibility", "Heading levels skip a hierarchy level", "info", "medium", url,
                f"Heading level jumps from h{previous_level} to h{level}.",
                {"heading": heading, "previous_level": previous_level},
            ))
        if isinstance(level, int):
            previous_level = level
    duplicate_ids = page.get("duplicate_ids", [])
    if duplicate_ids:
        findings.append(_finding(
            "accessibility", "Duplicate HTML IDs detected", "low", "high", url,
            "The page contains repeated id attributes, which can break labels and fragment navigation.",
            {"duplicate_ids": duplicate_ids[:50]},
        ))

    performance = observation.get("performance") or page.get("performance")
    if isinstance(performance, dict):
        dom_ready = performance.get("dom_content_loaded_ms")
        if isinstance(dom_ready, (int, float)) and dom_ready > 3000:
            findings.append(_finding(
                "performance", "Slow DOM content readiness", "low", "medium", url,
                f"DOMContentLoaded occurred after approximately {round(dom_ready)} ms.",
                {"performance": performance},
                "The page should reach DOM content readiness promptly under the tested local conditions.",
            ))
    unique: dict[str, dict[str, Any]] = {}
    for item in findings:
        unique.setdefault(item["id"], item)
    return list(unique.values())
