"""BugScout command-line interface."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from bugscout.project_analyzer import ProjectAnalyzer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bugscout", description="Analyze and safely inspect a local web project.")
    parser.add_argument("project", nargs="?", default=".", help="Path to the project directory")
    parser.add_argument("--json", action="store_true", help="Print the project manifest as JSON")
    parser.add_argument("--launch", action="store_true", help="Request an approved local launch and read-only browser inspection")
    parser.add_argument("--url", help="Local application URL, for example http://127.0.0.1:5173")
    parser.add_argument("--proposal-index", type=int, default=0, help="Startup proposal to use (default: 0)")
    parser.add_argument("--output", default="bugscout-artifacts", help="Evidence output directory (default: ./bugscout-artifacts)")
    parser.add_argument("--startup-timeout", type=float, default=45.0, help="Readiness timeout in seconds (max 180)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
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
    if not manifest.startup_proposals or not 0 <= args.proposal_index < len(manifest.startup_proposals):
        print("BugScout: selected startup proposal does not exist.", file=sys.stderr)
        return 2

    proposal = manifest.startup_proposals[args.proposal_index]
    print("\nBugScout is about to execute this project command:")
    print(f"  command: {' '.join(proposal.command)}")
    print(f"  working directory: {proposal.working_directory}")
    print(f"  target: {args.url}")
    print("Project startup scripts can execute arbitrary code.")
    try:
        approval = input("Type YES to approve this exact launch: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nLaunch cancelled.")
        return 1
    if approval != "YES":
        print("Launch cancelled. No project command was executed.")
        return 1

    from bugscout.browser import BrowserController
    from bugscout.environment import EnvironmentRunner
    from bugscout.detectors import detect_findings
    from bugscout.reporting import write_report

    runner = EnvironmentRunner()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(args.output).expanduser().resolve() / stamp
    app = None
    try:
        log_path = output / "application.log"
        app = runner.start(proposal, proposal.command, args.url, log_path)
        print(f"Started process PID {app.process.pid}; waiting up to {args.startup_timeout:g}s for {app.base_url}")
        if not runner.wait_until_ready(app, timeout=args.startup_timeout):
            print("Application did not become ready. Check:", log_path, file=sys.stderr)
            return 3
        observation = BrowserController().inspect(app.base_url, output)
        findings = detect_findings(observation)
        report_json, report_markdown = write_report(observation, findings, output)
        print(f"Inspected: {observation['url']}")
        print(f"Page title: {observation['title'] or '(none)'}")
        print(f"Console errors: {len(observation['console_errors'])}; page errors: {len(observation['page_errors'])}; failed requests: {len(observation['failed_requests'])}")
        print(f"Deterministic findings: {len(findings)}")
        print(f"Reports: {report_json} and {report_markdown}")
        print(f"Evidence: {output}")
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
