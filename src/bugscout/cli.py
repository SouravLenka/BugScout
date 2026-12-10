"""Command-line entry point for safe project analysis."""

import argparse
import json
import sys
from pathlib import Path

from bugscout.project_analyzer import ProjectAnalyzer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bugscout", description="Inspect a local project without executing it.")
    parser.add_argument("project", nargs="?", default=".", help="Path to the project directory (default: current directory)")
    parser.add_argument("--json", action="store_true", help="Print the full project manifest as JSON")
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
        return 0

    print(f"Project: {manifest.project_name}")
    print(f"Root: {manifest.root}")
    print(f"Type: {manifest.project_type}")
    print(f"Languages: {', '.join(manifest.languages) or 'Not detected'}")
    print(f"Frameworks: {', '.join(manifest.frameworks) or 'Not detected'}")
    print(f"Package manager: {manifest.package_manager or 'Not detected'}")
    print(f"Files inspected: {manifest.scanned_files}")
    print("\nStartup proposals (NOT executed):")
    if not manifest.startup_proposals:
        print("  None detected.")
    for proposal in manifest.startup_proposals:
        print(f"  {' '.join(proposal.command)}")
        print(f"  Reason: {proposal.reason}")
        print(f"  Working directory: {proposal.working_directory}")
        print("  Approval required: yes")
    for warning in manifest.warnings:
        print(f"Warning: {warning}")
    print("\nNo project code was executed or modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
