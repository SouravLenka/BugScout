"""Project analyzer orchestration."""
from pathlib import Path

from bugscout.project_analyzer.detector import detect_project
from bugscout.project_analyzer.models import ProjectManifest, ScanLimits, normalize_root
from bugscout.project_analyzer.scanner import ProjectScanner
from bugscout.project_analyzer.source_map import extract_project_map


class ProjectAnalyzer:
    """Inspect bounded project metadata and source hints without executing code."""

    def __init__(self, limits: ScanLimits | None = None):
        self.scanner = ProjectScanner(limits)

    def inspect(self, project_path: str | Path) -> ProjectManifest:
        root = normalize_root(project_path)
        result = self.scanner.scan(root)
        manifest = detect_project(root, result.files, result.metadata_files)
        source_map = extract_project_map(root, result.files)
        manifest.routes = source_map["routes"]
        manifest.route_hints = sorted({item["path"] for item in manifest.routes})
        manifest.forms = source_map["forms"]
        manifest.api_endpoints = source_map["api_endpoints"]
        manifest.component_hints = source_map["components"]
        manifest.skipped_directories = result.skipped_directories
        manifest.warnings.extend(result.warnings)
        if not manifest.startup_proposals:
            manifest.warnings.append(
                "No supported startup command was identified. Review the project manually; BugScout will not guess or execute one."
            )
        return manifest
