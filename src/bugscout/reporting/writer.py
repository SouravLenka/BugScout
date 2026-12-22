"""Write sanitized JSON, Markdown and self-contained HTML reports."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from bugscout.findings import sanitize_payload


def write_report(
    observation: dict[str, Any],
    findings: list[dict[str, Any]],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    safe_observation = sanitize_payload(observation)
    safe_findings = sanitize_payload(findings)
    payload = {
        "schema_version": 2,
        "observation": safe_observation,
        "findings": safe_findings,
        "finding_status_note": (
            "Findings are evidence-backed observations, not manually reproduced defects."
        ),
    }
    json_path, markdown_path = out / "report.json", out / "report.md"
    html_path = out / "report.html"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# BugScout Inspection Report",
        "",
        f"- URL: {safe_observation.get('url', 'unknown')}",
        f"- Page title: {safe_observation.get('title') or '(none)'}",
        f"- Pages inspected: {safe_observation.get('pages_visited', 0)}",
        f"- Findings: {len(safe_findings)}",
        "",
    ]
    project_map = safe_observation.get("project_map", {})
    if project_map:
        routes = project_map.get("routes", [])
        forms = project_map.get("forms", [])
        endpoints = project_map.get("api_endpoints", [])
        components = project_map.get("components", [])
        lines.extend([
            "## Project source map", "",
            f"- Routes: {len(routes)}",
            f"- Forms: {len(forms)}",
            f"- API paths: {len(endpoints)}",
            f"- Component hints: {len(components)}", "",
        ])
        if routes:
            lines.extend(["### Routes", "", "| Route | Source | Line |", "|---|---|---:|"])
            for route in routes[:100]:
                lines.append(
                    f"| {route.get('path', '')} | {route.get('source', '')} | {route.get('line', '')} |"
                )
            lines.append("")
        if endpoints:
            lines.extend(["### API paths", "", "| Path | Source | Line |", "|---|---|---:|"])
            for endpoint in endpoints[:100]:
                lines.append(
                    f"| {endpoint.get('path', '')} | {endpoint.get('source', '')} | {endpoint.get('line', '')} |"
                )
            lines.append("")
        pages = safe_observation.get("pages", [])
        correlated = [page for page in pages if page.get("source_location")]
        if correlated:
            lines.extend([
                "### Browser page to source correlation", "",
                "| Browser URL | Source file | Line |", "|---|---|---:|",
            ])
            for page in correlated:
                source = page["source_location"]
                lines.append(
                    f"| {page.get('url', '')} | {source.get('source', '')} | {source.get('line', '')} |"
                )
            lines.append("")

    responsive = safe_observation.get("responsive_checks", [])
    if responsive:
        lines.extend(["## Responsive checks", "", "| Page | Viewport | Width | Document width | Overflow |", "|---|---|---:|---:|---|"])
        for page in responsive:
            for check in page.get("checks", []):
                lines.append(
                    f"| {page.get('url', '')} | {check.get('profile', '')} | "
                    f"{check.get('width', '')} | {check.get('document_width', '')} | "
                    f"{'Yes' if check.get('horizontal_overflow') else 'No'} |"
                )
        lines.append("")
    performance = safe_observation.get("performance", [])
    if performance:
        lines.extend(["## Performance observations", "", "| Page | DOM ready (ms) | Load event (ms) | Transfer (bytes) | Resources |", "|---|---:|---:|---:|---:|"])
        for item in performance:
            metrics = item.get("metrics") or {}
            lines.append(
                f"| {item.get('url', '')} | {metrics.get('dom_content_loaded_ms', '')} | "
                f"{metrics.get('load_event_ms', '')} | {metrics.get('transfer_size_bytes', '')} | "
                f"{metrics.get('resource_count', '')} |"
            )
        lines.append("")
    lines.extend(["## Findings", ""])
    if not safe_findings:
        lines.append(
            "No deterministic findings were produced. This does not prove the application is defect-free."
        )
    for item in safe_findings:
        lines.extend([
            f"### {item['title']}", "",
            f"- ID: {item['id']}",
            f"- Severity: {item['severity']}",
            f"- Category: {item['category']}",
            f"- Confidence: {item['confidence']}",
            f"- Status: {item['status']}",
            f"- Occurrences: {item.get('occurrence_count', 1)}",
            f"- URL: {item['url']}", "",
            f"Observed: {item['actual']}", "",
            f"Expected: {item['expected']}", "",
            f"Evidence: {json.dumps(item['evidence'], ensure_ascii=False)[:1500]}", "",
        ])
        source = item.get("evidence", {}).get("source_location")
        if source:
            lines.append(
                f"Source: {source.get('source', '')}:{source.get('line', '')}"
            )
        screenshot = item.get("evidence", {}).get("page_screenshot", "")
        if isinstance(screenshot, str) and screenshot.startswith("page-") and "/" in screenshot and ".." not in screenshot:
            lines.append(f"Screenshot: [{screenshot}]({screenshot})")
        lines.append("")
    lines.extend([
        "## Artifacts", "",
        "- report.json: sanitized machine-readable report.",
        "- report.html: standalone browser-readable report.",
        "- page-*/page.png: captured screenshots.",
        "- application.log: application output when launched by BugScout.",
        "- memory.json: per-run exploration memory when enabled.", "",
        "Findings are evidence-backed observations and may require manual reproduction.",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cards = []
    for item in safe_findings:
        evidence = html.escape(json.dumps(item["evidence"], ensure_ascii=False, indent=2))
        cards.append(
            "<article class='finding'>"
            f"<p class='meta'>{html.escape(item['severity'].upper())} · "
            f"{html.escape(item['category'])} · {html.escape(item['confidence'])} confidence</p>"
            f"<h2>{html.escape(item['title'])}</h2>"
            f"<p><strong>{html.escape(item['id'])}</strong> — "
            f"{html.escape(item['status'])}; {item.get('occurrence_count', 1)} occurrence(s)</p>"
            f"<p><strong>Page:</strong> {html.escape(item['url'])}</p>"
            f"<p><strong>Observed:</strong> {html.escape(item['actual'])}</p>"
            f"<p><strong>Expected:</strong> {html.escape(item['expected'])}</p>"
            + (
                f"<p><strong>Source:</strong> {html.escape(str(item['evidence'].get('source_location', {}).get('source', '')))}:"
                f"{html.escape(str(item['evidence'].get('source_location', {}).get('line', '')))}</p>"
                if item.get("evidence", {}).get("source_location") else ""
            )
            + (
                f"<p><a href='{html.escape(str(item['evidence'].get('page_screenshot', '')), quote=True)}'>Open page screenshot</a></p>"
                if str(item.get("evidence", {}).get("page_screenshot", "")).startswith("page-")
                and ".." not in str(item.get("evidence", {}).get("page_screenshot", "")) else ""
            )
            + f"<details><summary>Evidence</summary><pre>{evidence}</pre></details>"
            "</article>"
        )
    screenshot_links = []
    for page in safe_observation.get("pages", []):
        screenshot = str(page.get("screenshot", ""))
        if screenshot.startswith("page-") and "/" in screenshot and screenshot.endswith(".png") and ".." not in screenshot:
            screenshot_links.append(
                f"<li><a href='{html.escape(screenshot, quote=True)}'>"
                f"{html.escape(str(page.get('title') or page.get('url') or screenshot))}</a></li>"
            )
    document = (
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>BugScout report — {html.escape(str(safe_observation.get('title') or 'Inspection'))}</title>"
        "<style>body{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#202124}"
        ".finding{border:1px solid #ddd;border-radius:10px;padding:1rem;margin:1rem 0}"
        ".meta{font-size:.8rem;text-transform:uppercase;color:#555}pre{white-space:pre-wrap;overflow-wrap:anywhere}"
        "a{color:#1457a6}</style><body>"
        "<h1>BugScout Inspection Report</h1>"
        f"<p><strong>Application:</strong> {html.escape(str(safe_observation.get('url', 'unknown')))}</p>"
        f"<p><strong>Page title:</strong> {html.escape(str(safe_observation.get('title') or '(none)'))}</p>"
        f"<p><strong>Pages inspected:</strong> {safe_observation.get('pages_visited', 0)} · "
        f"<strong>Findings:</strong> {len(safe_findings)}</p>"
        "<p>Findings are evidence-backed observations, not manually reproduced defects.</p>"
        "<h2>Findings</h2>"
        + ("".join(cards) if cards else "<p>No deterministic findings were produced.</p>")
        + ("<h2>Screenshots</h2><ul>" + "".join(screenshot_links) + "</ul>" if screenshot_links else "")
        + "<p>Machine-readable details are available in report.json.</p></body></html>"
    )
    html_path.write_text(document, encoding="utf-8")
    return json_path, markdown_path
