"""Project analyzer orchestration."""

from pathlib import Path

from bugscout.project_analyzer.detector import detect_project
from bugscout.project_analyzer.models import ProjectManifest, ScanLimits, normalize_root
from bugscout.project_analyzer.scanner import ProjectScanner


class ProjectAnalyzer:
    """Inspect project metadata without executing project code or reading secrets."""

    def __init__(self, limits: ScanLimits | None = None):
        self.scanner = ProjectScanner(limits)

    def inspect(self, project_path: str | Path) -> ProjectManifest:
        root = normalize_root(project_path)
        result = self.scanner.scan(root)
        manifest = detect_project(root, result.files, result.metadata_files)
        manifest.skipped_directories = result.skipped_directories
        manifest.warnings.extend(result.warnings)
        if not manifest.startup_proposals:
            manifest.warnings.append(
                "No supported startup command was identified. Review the project manually; BugScout will not guess or execute one."
            )
        return manifest
