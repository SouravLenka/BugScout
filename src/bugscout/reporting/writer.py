"""Write JSON and Markdown reports without uploading evidence."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

def write_report(observation: dict[str, Any], findings: list[dict[str, Any]], output_dir: str | Path) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "observation": observation, "findings": findings}
    json_path, markdown_path = out / "report.json", out / "report.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# BugScout Inspection Report", "", f"- URL: {observation.get('url', 'unknown')}", f"- Page title: {observation.get('title') or '(none)'}", f"- Findings: {len(findings)}", "", "## Findings", ""]
    if not findings:
        lines.append("No deterministic findings were produced. This does not prove the application is defect-free.")
    for item in findings:
        lines.extend([f"### {item['title']}", "", f"- ID: {item['id']}", f"- Severity: {item['severity']}", f"- Category: {item['category']}", f"- Confidence: {item['confidence']}", f"- Status: {item['status']}", f"- URL: {item['url']}", "", f"Observed: {item['actual']}", "", f"Expected: {item['expected']}", "", f"Evidence: {json.dumps(item['evidence'], ensure_ascii=False)[:1500]}", ""])
    lines.extend(["## Artifacts", "", "- observation.json: raw browser observation.", "- page.png: initial screenshot.", "- application.log: application output when launched by BugScout.", "", "Findings are observations from deterministic checks and may require manual reproduction."])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path
