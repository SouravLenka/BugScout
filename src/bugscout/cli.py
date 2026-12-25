"""BugScout command-line interface."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bugscout.project_analyzer import ProjectAnalyzer, correlate_runtime_url
from bugscout.findings import normalize_findings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bugscout",
        description="Analyze and safely inspect a local web project.",
        epilog=(
            "Windows examples:\n"
            "  .\\.venv\\Scripts\\bugscout.exe --help\n"
            "  .\\.venv\\Scripts\\bugscout.exe \"C:\\path\\to\\web-app\"\n"
            "  .\\.venv\\Scripts\\bugscout.exe \"C:\\path\\to\\web-app\" "
            "--launch --url http://127.0.0.1:5173\n\n"
            "If you want to type 'bugscout' without its full path, activate the "
            "BugScout virtual environment first: .\\.venv\\Scripts\\Activate.ps1"
        ),
    )
    parser.add_argument(
        "--activate",
        action="store_true",
        help="Open a new PowerShell window with the BugScout environment activated (Windows)",
    )
    parser.add_argument("project", nargs="?", default=".", help="Path to the project directory")
    parser.add_argument("--json", action="store_true", help="Print the project manifest as JSON")
    parser.add_argument("--launch", action="store_true", help="Request an approved local launch and browser inspection")
    parser.add_argument("--url", help="Local application URL, for example http://127.0.0.1:5173")
    parser.add_argument("--proposal-index", type=int, default=0, help="Startup proposal to use (default: 0)")
    parser.add_argument("--output", default="bugscout-artifacts", help="Evidence output directory")
    parser.add_argument("--startup-timeout", type=float, default=45.0, help="Readiness timeout in seconds (max 180)")
    parser.add_argument("--max-pages", type=int, default=5, help="Maximum same-origin pages to inspect (1-10)")
    parser.add_argument("--max-actions", type=int, default=20, help="Maximum planner decisions (1-100)")
    parser.add_argument("--max-seconds", type=float, default=120.0, help="Maximum exploration duration in seconds")
    parser.add_argument("--planner", choices=("rule", "ollama"), default="rule", help="Navigation planner; Ollama uses a local model only")
    parser.add_argument("--model", default="qwen2.5:3b", help="Local Ollama model name")
    return parser


def _interactive_arguments() -> list[str] | None:
    """Start a guided run when the command is invoked without arguments."""
    print("\nBugScout — Local Web Application QA")
    print("Run this command from the root of the project you want BugScout to inspect.")
    try:
        target_url = input("Application URL (for example http://127.0.0.1:5173): ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nStartup cancelled.")
        return None
    if not target_url:
        print("No application URL supplied. Startup cancelled.")
        return None
    return [".", "--launch", "--url", target_url]


def _open_activated_shell() -> int:
    """Open a new PowerShell window with this BugScout virtual environment active."""
    if sys.platform != "win32":
        print("BugScout: --activate is currently supported on Windows only.", file=sys.stderr)
        return 2

    venv_root = Path(sys.prefix).resolve()
    activate_script = venv_root / "Scripts" / "Activate.ps1"
    if not activate_script.is_file():
        print(
            "BugScout: could not find the virtual environment activation script at "
            f"{activate_script}. Reinstall BugScout or run it from its virtual environment.",
            file=sys.stderr,
        )
        return 2

    # Prefer the Windows PowerShell desktop executable. When launched from
    # Windows Terminal, child shells inherit WT_SESSION and are opened as tabs.
    # Remove those markers and request a new console so activation always gets
    # its own standalone window instead of reusing the caller's terminal.
    shell = shutil.which("powershell.exe") or shutil.which("pwsh") or "powershell.exe"
    # Escape apostrophes because the path is embedded in a PowerShell single-quoted string.
    quoted_script = str(activate_script).replace("'", "''")
    command = f". '{quoted_script}'"
    child_env = os.environ.copy()
    child_env.pop("WT_SESSION", None)
    child_env.pop("WT_PROFILE_ID", None)
    new_console = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    try:
        subprocess.Popen(
            [shell, "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", command],
            cwd=str(venv_root.parent),
            env=child_env,
            creationflags=new_console,
        )
    except OSError as exc:
        print(f"BugScout: could not open a new PowerShell window: {exc}", file=sys.stderr)
        return 2

    print("Opened a new PowerShell window with BugScout activated.")
    print("Type 'bugscout --help' in the new window to see available commands.")
    return 0


def _approval_granted(response: str) -> bool:
    """Accept the approval token without making letter casing significant."""
    return response.strip().casefold() == "yes"


def _print_findings(findings: list[dict[str, Any]], report_markdown: Path) -> None:
    """Print a concise, point-wise triage summary with a route to full evidence."""
    print("\nBasic findings")
    print("-" * 60)
    if not findings:
        print("  No deterministic findings were detected.")
        print("  This does not prove the application is defect-free.")
    else:
        for index, finding in enumerate(findings, start=1):
            severity = str(finding.get("severity", "unknown")).upper()
            title = finding.get("title", "Untitled finding")
            finding_id = finding.get("id", "unknown")
            confidence = finding.get("confidence", "unknown")
            category = finding.get("category", "general")
            url = finding.get("url", "URL not recorded")
            print(f"  {index}. [{severity}] {title}")
            print(f"     ID: {finding_id} | Category: {category} | Confidence: {confidence}")
            print(f"     Page: {url}")
    print("\nDetailed report")
    print(f"  Markdown: {report_markdown}")
    print(f"  JSON:     {report_markdown.with_suffix('.json')}")
    print("  Open the Markdown report for expected vs. actual behavior and evidence.")


def main(argv: list[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if not raw_args:
        interactive = _interactive_arguments()
        if interactive is None:
            return 1
        raw_args = interactive
    args = build_parser().parse_args(raw_args)
    if args.activate:
        return _open_activated_shell()
    try:
        manifest = ProjectAnalyzer().inspect(Path(args.project))
    except (OSError, ValueError) as exc:
        print(f"BugScout: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(manifest.to_dict(), indent=2))
        if not args.launch:
            return 0

    print(f"Project: {manifest.project_name}\nRoot: {manifest.root}")
    print(f"Type: {manifest.project_type}\nFrameworks: {', '.join(manifest.frameworks) or 'Not detected'}")
    print(f"Languages: {', '.join(manifest.languages) or 'Not detected'}")
    print(f"Source map: {len(manifest.routes)} routes, {len(manifest.forms)} forms, {len(manifest.api_endpoints)} API paths, {len(manifest.component_hints)} component hints")
    print("\nStartup proposals (not executed):")
    for index, proposal in enumerate(manifest.startup_proposals):
        print(f"  [{index}] {' '.join(proposal.command)}")
        print(f"      cwd: {proposal.working_directory}")
        print(f"      reason: {proposal.reason}")
    for warning in manifest.warnings:
        print(f"Warning: {warning}")

    if not args.launch:
        print("\nAnalysis only. No project code was executed or modified.")
        return 0
    if not args.url:
        print("BugScout: --url is required with --launch.", file=sys.stderr)
        return 2
    if not 1 <= args.max_pages <= 10:
        print("BugScout: --max-pages must be between 1 and 10.", file=sys.stderr)
        return 2
    if not 1 <= args.max_actions <= 100:
        print("BugScout: --max-actions must be between 1 and 100.", file=sys.stderr)
        return 2
    if not 1 <= args.max_seconds <= 900:
        print("BugScout: --max-seconds must be between 1 and 900.", file=sys.stderr)
        return 2
    if not manifest.startup_proposals or not 0 <= args.proposal_index < len(manifest.startup_proposals):
        print("BugScout: selected startup proposal does not exist.", file=sys.stderr)
        return 2

    from bugscout.environment import EnvironmentRunner

    runner = EnvironmentRunner()
    try:
        target_url = runner.validate_local_url(args.url)
    except ValueError as exc:
        print(f"BugScout: {exc}", file=sys.stderr)
        return 2

    proposal = manifest.startup_proposals[args.proposal_index]
    print("\nBugScout is about to execute this project command:")
    print(f"  command: {' '.join(proposal.command)}")
    print(f"  working directory: {proposal.working_directory}")
    print(f"  target: {target_url}")
    print("Project startup scripts can execute arbitrary code.")
    try:
        approval = input("Type YES to approve this exact launch: ")
    except (EOFError, KeyboardInterrupt):
        print("\nLaunch cancelled.")
        return 1
    if not _approval_granted(approval):
        print("Launch cancelled. No project command was executed.")
        return 1

    from bugscout.agent import explore_local_site
    from bugscout.agent.planner import OllamaPlanner
    from bugscout.reporting import write_report

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(args.output).expanduser().resolve() / stamp
    app = None
    try:
        log_path = output / "application.log"
        app = runner.start(proposal, proposal.command, target_url, log_path)
        print(f"Started process PID {app.process.pid}; waiting up to {args.startup_timeout:g}s for {app.base_url}")
        if not runner.wait_until_ready(app, timeout=args.startup_timeout):
            print(f"Application did not become ready. Check: {log_path}", file=sys.stderr)
            return 3
        planner = OllamaPlanner(args.model) if args.planner == "ollama" else None
        exploration = explore_local_site(
            app.base_url,
            output,
            max_pages=args.max_pages,
            planner=planner,
            max_actions=args.max_actions,
            max_seconds=args.max_seconds,
        )
        observations = [item["observation"] for item in exploration["pages"]]
        page_by_url = {}
        for page in exploration["pages"]:
            page["source_location"] = correlate_runtime_url(page["url"], manifest.routes)
            page_by_url[page["url"].split("?", 1)[0].split("#", 1)[0]] = page
        for finding in exploration["findings"]:
            evidence = finding.setdefault("evidence", {})
            page = page_by_url.get(finding["url"].split("?", 1)[0].split("#", 1)[0])
            if page:
                evidence["page_title"] = page.get("title", "")
                evidence["page_screenshot"] = page.get("screenshot", "")
                evidence["source_location"] = page.get("source_location")
                evidence["responsive_checks"] = page.get("observation", {}).get("responsive_checks", [])
        findings = normalize_findings(exploration["findings"])
        summary = {
            "url": app.base_url,
            "project_map": {
                "routes": manifest.routes,
                "forms": manifest.forms,
                "api_endpoints": manifest.api_endpoints,
                "components": manifest.component_hints,
            },
            "title": exploration["pages"][0]["title"] if exploration["pages"] else "",
            "pages_visited": exploration["pages_visited"],
            "successful_pages": exploration.get("successful_pages", exploration["pages_visited"]),
            "navigation_failures": exploration.get("navigation_failures", 0),
            "elapsed_seconds": exploration["elapsed_seconds"],
            "time_budget_seconds": exploration["time_budget_seconds"],
            "stop_reason": exploration["stop_reason"],
            "page_budget": exploration["page_budget"],
            "pages": exploration["pages"],
            "decisions": exploration["decisions"],
            "memory_file": exploration["memory_file"],
            "memory": {
                "visited_url_count": len(exploration["memory"]["visited_urls"]),
                "unique_state_count": len(exploration["memory"]["state_fingerprints"]),
                "explored_element_count": exploration["memory"]["explored_element_count"],
                "action_history_count": len(exploration["memory"]["action_history"]),
            },
            "console_errors": [error for item in observations for error in item["console_errors"]],
            "page_errors": [error for item in observations for error in item["page_errors"]],
            "failed_requests": [error for item in observations for error in item["failed_requests"]],
            "blocked_external_requests": [
                error for item in observations for error in item.get("blocked_external_requests", [])
            ],
            "responsive_checks": [
                {"url": item.get("url"), "checks": item.get("responsive_checks", [])}
                for item in observations
            ],
            "performance": [
                {"url": item.get("url"), "metrics": item.get("performance")}
                for item in observations if item.get("performance")
            ],
        }
        report_json, report_markdown = write_report(summary, findings, output)
        print(f"\nStart URL: {app.base_url}")
        print(f"Pages explored: {exploration['pages_visited']} / {exploration['page_budget']}")
        print(f"Planner: {args.planner}")
        print(f"Navigation decisions: {exploration['action_count']} / {exploration['action_budget']}")
        print(f"Exploration time: {exploration['elapsed_seconds']}s / {exploration['time_budget_seconds']}s (stop reason: {exploration['stop_reason']})")
        print(
            "Memory: "
            f"{summary['memory']['visited_url_count']} URLs, "
            f"{summary['memory']['unique_state_count']} states, "
            f"{summary['memory']['explored_element_count']} elements"
        )
        print(f"Page titles: {', '.join(item['title'] or '(none)' for item in exploration['pages'])}")
        print(
            f"Browser signals: {len(summary['console_errors'])} console errors; "
            f"{len(summary['page_errors'])} page exceptions; "
            f"{len(summary['failed_requests'])} failed requests"
        )
        print(f"Validated finding records: {len(findings)}")
        print(f"HTML report: {report_json.with_suffix('.html')}")
        _print_findings(findings, report_markdown)
        print(f"Evidence directory: {output}")
        print("Application log:    " + str(log_path))
        print(f"Exploration memory: {exploration['memory_file']}")
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"BugScout: {exc}", file=sys.stderr)
        return 4
    finally:
        if app is not None:
            runner.stop(app)
            print("Local application process stopped.")


if __name__ == "__main__":
    raise SystemExit(main())
