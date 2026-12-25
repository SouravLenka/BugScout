"""Write sanitized JSON, Markdown and standalone HTML testing reports."""
from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path
from typing import Any

from bugscout.findings import sanitize_payload

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")


def _report_summary(findings: list[dict[str, Any]]) -> dict[str, Any]:
    severities = Counter(str(item.get("severity", "unknown")) for item in findings)
    categories = Counter(str(item.get("category", "general")) for item in findings)
    return {
        "finding_count": len(findings),
        "severity_counts": {key: severities.get(key, 0) for key in (*SEVERITY_ORDER, "unknown")},
        "category_counts": dict(sorted(categories.items())),
        "affected_urls": sorted({str(item.get("url", "")) for item in findings if item.get("url")}),
    }


def _md(value: Any) -> str:
    """Escape untrusted text for readable Markdown without allowing raw HTML."""
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "\\|")
    )


def _html_explanation(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    labels = (
        ("Summary", "summary"), ("Technical explanation", "technical_explanation"),
        ("Potential impact", "potential_impact"), ("Possible root cause", "possible_root_cause"),
        ("Suggested fix", "suggested_fix"), ("Uncertainty", "uncertainty"),
    )
    paragraphs = "".join(
        f"<p><strong>{label}:</strong> {html.escape(str(value[key]))}</p>"
        for label, key in labels if value.get(key)
    )
    return (
        "<section class='panel'><h4>Optional local model explanation</h4>"
        f"{paragraphs}<p class='muted'>Model text is not verified evidence or a severity decision.</p></section>"
    )


def write_report(
    observation: dict[str, Any],
    findings: list[dict[str, Any]],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    safe_observation = sanitize_payload(observation)
    safe_findings = sanitize_payload(findings)
    summary = _report_summary(safe_findings)
    payload = {
        "schema_version": 2,
        "observation": safe_observation,
        "findings": safe_findings,
        "summary": summary,
        "finding_status_note": (
            "Findings are evidence-backed observations, not manually reproduced defects."
        ),
    }
    json_path, markdown_path = out / "report.json", out / "report.md"
    html_path = out / "report.html"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    project = safe_observation.get("project", {})
    session = safe_observation.get("session", {})
    started_at = session.get("started_at", "not recorded")
    planner = session.get("planner", "rule")
    duration = safe_observation.get("elapsed_seconds", "not recorded")
    successful_pages = safe_observation.get(
        "successful_pages", safe_observation.get("pages_visited", 0)
    )
    failures = safe_observation.get("navigation_failures", 0)
    stop_reason = session.get("stop_reason", safe_observation.get("stop_reason", "not recorded"))
    explanation_count = session.get("explanations_added", 0)
    explanation_failures = session.get("explanation_failures", 0)

    lines = [
        "# BugScout Inspection Report", "",
        "## Project", "",
        f"- Name: {_md(project.get('name', '(not recorded)'))}",
        f"- Type: {_md(project.get('type', '(not recorded)'))}",
        f"- Frameworks: {_md(', '.join(project.get('frameworks', [])) or 'Not detected')}",
        f"- Root: {_md(project.get('root', '(not recorded)'))}",
        f"- Start URL: {_md(safe_observation.get('url', 'unknown'))}",
        f"- Page title: {_md(safe_observation.get('title') or '(none)')}", "",
        "## Testing session", "",
        f"- Run ID: {_md(session.get('run_id', '(not recorded)'))}",
        f"- Started (UTC): {_md(started_at)}",
        f"- Planner: {_md(planner)}",
        f"- Local explanations: {explanation_count} added; {explanation_failures} unavailable",
        f"- Pages inspected: {safe_observation.get('pages_visited', 0)} "
        f"({successful_pages} loaded; {failures} navigation failure(s))",
        f"- Page budget: {_md(session.get('page_budget', safe_observation.get('page_budget', 'not recorded')))}",
        f"- Action budget: {_md(session.get('action_budget', 'not recorded'))}",
        f"- Elapsed: {_md(duration)} seconds",
        f"- Stop reason: {_md(stop_reason)}", "",
        "## Summary", "",
        f"- Findings: {summary['finding_count']}",
        "- Severity: " + ", ".join(
            f"{key} {count}" for key, count in summary["severity_counts"].items() if count
        ) if summary["finding_count"] else "- Severity: none",
        "- Categories: " + (
            ", ".join(f"{key} {count}" for key, count in summary["category_counts"].items())
            or "none"
        ),
        "",
    ]
    if summary["affected_urls"]:
        lines.extend(["### Affected URLs", ""])
        lines.extend(f"- {_md(url)}" for url in summary["affected_urls"])
        lines.append("")

    interaction_events = safe_observation.get("interaction_events", [])
    if interaction_events or safe_observation.get("session", {}).get("interactive"):
        lines.extend([
            "## Safe interactions", "",
            f"- Elements tested: {safe_observation.get('elements_tested', len(interaction_events))}",
            f"- Successful: {safe_observation.get('successful_interactions', 0)}",
            f"- Failed: {safe_observation.get('failed_interactions', 0)}",
            f"- Blocked: {safe_observation.get('blocked_interactions', 0)}", "",
        ])
        if interaction_events:
            lines.extend(["| Page | Control | Action | Result |", "|---|---|---|---|"])
            for event in interaction_events[:100]:
                lines.append("| " + " | ".join(_md(event.get(key, "")) for key in
                    ("page", "label", "action", "status")) + " |")
            lines.append("")

    project_map = safe_observation.get("project_map", {})
    if project_map:
        routes = project_map.get("routes", [])
        forms = project_map.get("forms", [])
        endpoints = project_map.get("api_endpoints", [])
        components = project_map.get("components", [])
        lines.extend([
            "## Project source map", "",
            f"- Routes: {len(routes)}", f"- Forms: {len(forms)}",
            f"- API paths: {len(endpoints)}", f"- Component hints: {len(components)}", "",
        ])
        if routes:
            lines.extend(["### Routes", "", "| Route | Source | Line |", "|---|---|---:|"])
            for route in routes[:100]:
                lines.append(
                    f"| {_md(route.get('path', ''))} | {_md(route.get('source', ''))} | "
                    f"{_md(route.get('line', ''))} |"
                )
            lines.append("")
        if endpoints:
            lines.extend(["### API paths", "", "| Path | Source | Line |", "|---|---|---:|"])
            for endpoint in endpoints[:100]:
                lines.append(
                    f"| {_md(endpoint.get('path', ''))} | {_md(endpoint.get('source', ''))} | "
                    f"{_md(endpoint.get('line', ''))} |"
                )
            lines.append("")
        correlated = [page for page in safe_observation.get("pages", []) if page.get("source_location")]
        if correlated:
            lines.extend([
                "### Browser page to source correlation", "",
                "| Browser URL | Source file | Line |", "|---|---|---:|",
            ])
            for page in correlated:
                source = page["source_location"]
                lines.append(
                    f"| {_md(page.get('url', ''))} | {_md(source.get('source', ''))} | "
                    f"{_md(source.get('line', ''))} |"
                )
            lines.append("")

    responsive = safe_observation.get("responsive_checks", [])
    if responsive:
        lines.extend([
            "## Responsive checks", "",
            "| Page | Viewport | Width | Document width | Overflow |", "|---|---|---:|---:|---|",
        ])
        for page in responsive:
            for check in page.get("checks", []):
                lines.append(
                    f"| {_md(page.get('url', ''))} | {_md(check.get('profile', ''))} | "
                    f"{_md(check.get('width', ''))} | {_md(check.get('document_width', ''))} | "
                    f"{'Yes' if check.get('horizontal_overflow') else 'No'} |"
                )
        lines.append("")
    performance = safe_observation.get("performance", [])
    if performance:
        lines.extend([
            "## Performance observations", "",
            "| Page | DOM ready (ms) | Load event (ms) | Transfer (bytes) | Resources |",
            "|---|---:|---:|---:|---:|",
        ])
        for item in performance:
            metrics = item.get("metrics") or {}
            lines.append(
                f"| {_md(item.get('url', ''))} | {_md(metrics.get('dom_content_loaded_ms', ''))} | "
                f"{_md(metrics.get('load_event_ms', ''))} | {_md(metrics.get('transfer_size_bytes', ''))} | "
                f"{_md(metrics.get('resource_count', ''))} |"
            )
        lines.append("")

    lines.extend(["## Findings", ""])
    if not safe_findings:
        lines.append("No deterministic findings were produced. This does not prove the application is defect-free.")
    for item in safe_findings:
        lines.extend([
            f"### {_md(item['title'])}", "",
            f"- ID: {_md(item['id'])}", f"- Severity: {_md(item['severity'])}",
            f"- Category: {_md(item['category'])}", f"- Confidence: {_md(item['confidence'])}",
            f"- Status: {_md(item['status'])}", f"- Occurrences: {item.get('occurrence_count', 1)}",
            f"- URL: {_md(item['url'])}", "",
            f"Observed: {_md(item['actual'])}", "", f"Expected: {_md(item['expected'])}", "",
        ])
        if item.get("action_sequence"):
            sequence = json.dumps(item["action_sequence"], ensure_ascii=False)
            lines.extend([f"Suggested reproduction sequence: `{_md(sequence)}`", ""])
        if item.get("recommended_fix"):
            lines.extend([f"Recommended fix: {_md(item['recommended_fix'])}", ""])
        explanation = item.get("ai_explanation")
        if isinstance(explanation, dict):
            lines.extend(["#### Optional local model explanation", ""])
            for label, key in (
                ("Summary", "summary"), ("Technical explanation", "technical_explanation"),
                ("Potential impact", "potential_impact"), ("Possible root cause", "possible_root_cause"),
                ("Suggested fix", "suggested_fix"), ("Uncertainty", "uncertainty"),
            ):
                if explanation.get(key):
                    lines.append(f"- **{label}:** {_md(explanation[key])}")
            lines.extend(["", "Model text is an optional explanation, not verified evidence or a severity decision.", ""])
        lines.extend([f"Evidence: `{_md(json.dumps(item['evidence'], ensure_ascii=False)[:1500])}`", ""])
        source = item.get("evidence", {}).get("source_location")
        if source:
            lines.append(f"Source: {_md(source.get('source', ''))}:{_md(source.get('line', ''))}")
        screenshot = item.get("evidence", {}).get("page_screenshot", "")
        if isinstance(screenshot, str) and screenshot.startswith("page-") and "/" in screenshot and ".." not in screenshot:
            lines.append(f"Screenshot: [{_md(screenshot)}]({_md(screenshot)})")
        lines.append("")
    lines.extend([
        "## Limitations", "",
        "Findings are heuristic observations and have not been manually reproduced. "
        "A clean report does not prove the application is defect-free.", "",
        "## Artifacts", "",
        "- `report.json`: sanitized machine-readable report.",
        "- `report.html`: standalone browser-readable report.",
        "- `page-*/page.png`: captured screenshots.",
        "- `application.log`: application output when launched by BugScout.",
        "- `memory.json`: per-run exploration memory.",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cards = []
    for item in safe_findings:
        evidence = html.escape(json.dumps(item["evidence"], ensure_ascii=False, indent=2))
        source = item.get("evidence", {}).get("source_location") or {}
        shot = str(item.get("evidence", {}).get("page_screenshot", ""))
        action_sequence = item.get("action_sequence", [])
        cards.append(
            "<article class='finding'>"
            f"<p class='meta'><span class='severity {html.escape(item['severity'])}'>"
            f"{html.escape(item['severity'].upper())}</span> · {html.escape(item['category'])} · "
            f"{html.escape(item['confidence'])} confidence</p>"
            f"<h3>{html.escape(item['title'])}</h3>"
            f"<p class='muted'>{html.escape(item['id'])} · {html.escape(item['status'])} · "
            f"{item.get('occurrence_count', 1)} occurrence(s)</p>"
            f"<p><strong>Affected URL:</strong> {html.escape(item['url'])}</p>"
            f"<p><strong>Observed:</strong> {html.escape(item['actual'])}</p>"
            f"<p><strong>Expected:</strong> {html.escape(item['expected'])}</p>"
            + (f"<p><strong>Suggested fix:</strong> {html.escape(item['recommended_fix'])}</p>" if item.get("recommended_fix") else "")
            + _html_explanation(item.get("ai_explanation"))
            + (f"<p><strong>Source:</strong> {html.escape(str(source.get('source', '')))}:{html.escape(str(source.get('line', '')))}</p>" if source else "")
            + (f"<p><strong>Reproduction sequence:</strong></p><pre>{html.escape(json.dumps(action_sequence, ensure_ascii=False, indent=2))}</pre>" if action_sequence else "")
            + (f"<p><a href='{html.escape(shot, quote=True)}'>Open page screenshot</a></p>" if shot.startswith("page-") and ".." not in shot else "")
            + f"<details><summary>Evidence</summary><pre>{evidence}</pre></details>"
            "</article>"
        )

    severity_tiles = "".join(
        f"<div class='severity-tile'><span>{html.escape(key.title())}</span><strong>{count}</strong></div>"
        for key, count in summary["severity_counts"].items()
    )
    categories = "".join(
        f"<li><span>{html.escape(category)}</span><strong>{count}</strong></li>"
        for category, count in summary["category_counts"].items()
    ) or "<li>None</li>"
    urls = "".join(f"<li>{html.escape(url)}</li>" for url in summary["affected_urls"]) or "<li>None</li>"
    screenshots = []
    for page in safe_observation.get("pages", []):
        screenshot = str(page.get("screenshot", ""))
        if screenshot.startswith("page-") and "/" in screenshot and screenshot.endswith(".png") and ".." not in screenshot:
            label = page.get("title") or page.get("url") or screenshot
            screenshots.append(
                f"<li><a href='{html.escape(screenshot, quote=True)}'>{html.escape(str(label))}</a></li>"
            )
    responsive_rows = []
    for page in safe_observation.get("responsive_checks", []):
        for check in page.get("checks", []):
            responsive_rows.append(
                "<tr>"
                f"<td>{html.escape(str(page.get('url', '')))}</td>"
                f"<td>{html.escape(str(check.get('profile', '')))}</td>"
                f"<td>{html.escape(str(check.get('width', '')))}</td>"
                f"<td>{html.escape(str(check.get('document_width', '')))}</td>"
                f"<td>{'Yes' if check.get('horizontal_overflow') else 'No'}</td>"
                "</tr>"
            )
    responsive_section = (
        "<section class='panel'><h2>Responsive checks</h2><div class='table-wrap'><table>"
        "<thead><tr><th>Page</th><th>Viewport</th><th>Width</th><th>Document</th><th>Overflow</th></tr></thead>"
        f"<tbody>{''.join(responsive_rows)}</tbody></table></div></section>"
        if responsive_rows else ""
    )
    performance_rows = []
    for item in safe_observation.get("performance", []):
        metrics = item.get("metrics") or {}
        performance_rows.append(
            "<tr>"
            f"<td>{html.escape(str(item.get('url', '')))}</td>"
            f"<td>{html.escape(str(metrics.get('dom_content_loaded_ms', '')))}</td>"
            f"<td>{html.escape(str(metrics.get('load_event_ms', '')))}</td>"
            f"<td>{html.escape(str(metrics.get('transfer_size_bytes', '')))}</td>"
            f"<td>{html.escape(str(metrics.get('resource_count', '')))}</td>"
            "</tr>"
        )
    performance_section = (
        "<section class='panel'><h2>Performance observations</h2><div class='table-wrap'><table>"
        "<thead><tr><th>Page</th><th>DOM ready (ms)</th><th>Load event (ms)</th><th>Transfer (bytes)</th><th>Resources</th></tr></thead>"
        f"<tbody>{''.join(performance_rows)}</tbody></table></div></section>"
        if performance_rows else ""
    )
    interaction_rows = []
    interaction_events = safe_observation.get("interaction_events", [])
    for event in interaction_events[:100]:
        interaction_rows.append("<tr>" + "".join(
            f"<td>{html.escape(str(event.get(key, '')))}</td>"
            for key in ("page", "label", "action", "status")
        ) + "</tr>")
    interaction_section = (
        "<section class='panel'><h2>Safe interactions</h2>"
        f"<p>Tested: {html.escape(str(safe_observation.get('elements_tested', len(interaction_events))))}; "
        f"successful: {html.escape(str(safe_observation.get('successful_interactions', 0)))}; "
        f"failed: {html.escape(str(safe_observation.get('failed_interactions', 0)))}; "
        f"blocked: {html.escape(str(safe_observation.get('blocked_interactions', 0)))}</p>"
        "<div class='table-wrap'><table><thead><tr><th>Page</th><th>Control</th><th>Action</th><th>Result</th></tr></thead>"
        f"<tbody>{''.join(interaction_rows)}</tbody></table></div></section>"
        if session.get("interactive") else ""
    )
    document = (
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>BugScout report — {html.escape(str(project.get('name') or safe_observation.get('title') or 'Inspection'))}</title>"
        "<style>body{font:16px/1.55 system-ui,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1rem;color:#17212b;background:#f6f8fb}"
        "header,.panel,.finding{background:#fff;border:1px solid #dbe2ea;border-radius:12px;padding:1.1rem;margin:1rem 0}"
        "h1,h2,h3{line-height:1.25}h1{margin:.1rem 0}.muted{color:#526170;font-size:.9rem}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:.7rem;margin-top:1rem}"
        ".metric,.severity-tile{background:#f2f5f8;border-radius:9px;padding:.8rem}.metric strong,.severity-tile strong{display:block;font-size:1.3rem}"
        ".severity.high,.severity.critical{color:#a12622}.severity.medium{color:#875900}.severity.low,.severity.info{color:#385d85}"
        ".severity-tile{display:flex;justify-content:space-between;gap:.5rem}.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:1rem}"
        "ul{padding-left:1.3rem}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7f9;padding:.8rem;border-radius:8px}"
        ".table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{text-align:left;border-bottom:1px solid #dbe2ea;padding:.55rem}"
        "a{color:#1457a6}details{margin-top:.8rem}</style><body>"
        "<header><p class='muted'>BugScout testing report</p>"
        f"<h1>{html.escape(str(project.get('name') or 'Local web application'))}</h1>"
        f"<p>{html.escape(str(safe_observation.get('title') or '(untitled page)'))} · "
        f"{html.escape(str(safe_observation.get('url', 'unknown')))}</p>"
        "<div class='grid'>"
        f"<div class='metric'><span>Findings</span><strong>{summary['finding_count']}</strong></div>"
        f"<div class='metric'><span>Pages loaded</span><strong>{html.escape(str(successful_pages))}</strong></div>"
        f"<div class='metric'><span>Navigation failures</span><strong>{html.escape(str(failures))}</strong></div>"
        f"<div class='metric'><span>Elapsed seconds</span><strong>{html.escape(str(duration))}</strong></div>"
        "</div></header>"
        "<section class='panel'><h2>Session details</h2><div class='columns'>"
        f"<div><strong>Project type</strong><br>{html.escape(str(project.get('type', 'not recorded')))}</div>"
        f"<div><strong>Frameworks</strong><br>{html.escape(', '.join(project.get('frameworks', [])) or 'Not detected')}</div>"
        f"<div><strong>Started (UTC)</strong><br>{html.escape(str(started_at))}</div>"
        f"<div><strong>Planner</strong><br>{html.escape(str(planner))}"
        f"{(' · ' + html.escape(str(session.get('model'))) if session.get('model') else '')}</div>"
        f"<div><strong>Stop reason</strong><br>{html.escape(str(stop_reason))}</div>"
        f"<div><strong>Project root</strong><br>{html.escape(str(project.get('root', 'not recorded')))}</div>"
        "</div></section>"
        "<section class='panel'><h2>Finding summary</h2><h3>Severity distribution</h3>"
        f"<div class='grid'>{severity_tiles}</div><div class='columns'>"
        f"<div><h3>Categories</h3><ul>{categories}</ul></div>"
        f"<div><h3>Affected URLs</h3><ul>{urls}</ul></div></div></section>"
        + responsive_section
        + performance_section
        + interaction_section
        + "<section><h2>Findings</h2>"
        + ("".join(cards) if cards else "<article class='finding'>No deterministic findings were produced. This does not prove the application is defect-free.</article>")
        + "</section>"
        + ("<section class='panel'><h2>Screenshots</h2><ul>" + "".join(screenshots) + "</ul></section>" if screenshots else "")
        + "<section class='panel'><h2>Testing limitations</h2><p>Findings are heuristic observations and have not been manually reproduced. A clean report does not prove the application is defect-free.</p></section>"
        + "<p class='muted'>Machine-readable details are available in report.json.</p></body></html>"
    )
    html_path.write_text(document, encoding="utf-8")
    return json_path, markdown_path
