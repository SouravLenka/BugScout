"""Safe, metadata-only project inspection for BugScout."""

from bugscout.project_analyzer.service import ProjectAnalyzer
from bugscout.project_analyzer.models import ProjectManifest, StartupProposal
from bugscout.project_analyzer.source_map import correlate_runtime_url

__all__ = ["ProjectAnalyzer", "ProjectManifest", "StartupProposal", "correlate_runtime_url"]
