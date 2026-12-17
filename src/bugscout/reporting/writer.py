"""Write JSON and Markdown reports without uploading evidence."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_report(
    observation: dict[str, Any],
    findings: list[dict[str, Any]],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "observation": observation, "findings": findings}
    json_path, markdown_path = out / "report.json", out / "report.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# BugScout Inspection Report",
        "",
        f"- URL: {observation.get('url', 'unknown')}",
        f"- Page title: {observation.get('title') or '(none)'}",
        f"- Pages inspected: {observation.get('pages_visited', 0)}",
        f"- Findings: {len(findings)}",
        "",
    ]
    project_map = observation.get("project_map", {})
    if project_map:
        routes = project_map.get("routes", [])
        forms = project_map.get("forms", [])
        endpoints = project_map.get("api_endpoints", [])
        components = project_map.get("components", [])
        lines.extend([
            "## Project source map",
            "",
            f"- Routes: {len(routes)}",
            f"- Forms: {len(forms)}",
            f"- API paths: {len(endpoints)}",
            f"- Component hints: {len(components)}",
            "",
        ])
        if routes:
            lines.extend(["### Routes", "", "| Route | Source | Line |", "|---|---|---:|"])
            for route in routes[:100]:
                lines.append(f"| {route.get('path', '')} | {route.get('source', '')} | {route.get('line', '')} |")
            lines.append("")
        if endpoints:
            lines.extend(["### API paths", "", "| Path | Source | Line |", "|---|---|---:|"])
            for endpoint in endpoints[:100]:
                lines.append(f"| {endpoint.get('path', '')} | {endpoint.get('source', '')} | {endpoint.get('line', '')} |")
            lines.append("")
        pages = observation.get("pages", [])
        correlated = [page for page in pages if page.get("source_location")]
        if correlated:
            lines.extend(["### Browser page to source correlation", "", "| Browser URL | Source file | Line |", "|---|---|---:|"])
            for page in correlated:
                source = page["source_location"]
                lines.append(
                    f"| {page.get('url', '')} | {source.get('source', '')} | {source.get('line', '')} |"
                )
            lines.append("")

    lines.extend(["## Findings", ""])
    if not findings:
        lines.append(
            "No deterministic findings were produced. This does not prove the application is defect-free."
        )
    for item in findings:
        lines.extend([
            f"### {item['title']}",
            "",
            f"- ID: {item['id']}",
            f"- Severity: {item['severity']}",
            f"- Category: {item['category']}",
            f"- Confidence: {item['confidence']}",
            f"- Status: {item['status']}",
            f"- URL: {item['url']}",
            "",
            f"Observed: {item['actual']}",
            "",
            f"Expected: {item['expected']}",
            "",
            f"Evidence: {json.dumps(item['evidence'], ensure_ascii=False)[:1500]}",
            "",
        ])
    lines.extend([
        "## Artifacts",
        "",
        "- observation.json: raw browser observation.",
        "- page.png: initial screenshot.",
        "- application.log: application output when launched by BugScout.",
        "- memory.json: per-run exploration memory when enabled.",
        "",
        "Findings are observations from deterministic checks and may require manual reproduction.",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path
