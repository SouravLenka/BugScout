"""Safe, metadata-only project inspection for BugScout."""

from bugscout.project_analyzer.service import ProjectAnalyzer
from bugscout.project_analyzer.models import ProjectManifest, StartupProposal

__all__ = ["ProjectAnalyzer", "ProjectManifest", "StartupProposal"]
