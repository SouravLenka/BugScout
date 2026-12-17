"""Data contracts for project analysis.

These models intentionally contain metadata only. They never store source file
contents, environment values, credentials, or arbitrary script bodies.
"""

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class StartupProposal:
    command: tuple[str, ...]
    working_directory: str
    reason: str
    source: str
    requires_approval: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["command"] = list(self.command)
        return data


@dataclass
class ProjectManifest:
    root: str
    project_name: str
    project_type: str
    frameworks: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    package_manager: str | None = None
    entry_points: list[str] = field(default_factory=list)
    route_hints: list[str] = field(default_factory=list)
    routes: list[dict[str, Any]] = field(default_factory=list)
    forms: list[dict[str, Any]] = field(default_factory=list)
    api_endpoints: list[dict[str, Any]] = field(default_factory=list)
    component_hints: list[dict[str, Any]] = field(default_factory=list)
    metadata_files: list[str] = field(default_factory=list)
    scanned_files: int = 0
    skipped_directories: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    startup_proposals: list[StartupProposal] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "startup_proposals": [proposal.to_dict() for proposal in self.startup_proposals],
        }


@dataclass(frozen=True)
class ScanLimits:
    max_files: int = 5000
    max_metadata_bytes: int = 1_000_000
    max_depth: int = 12


def normalize_root(path: str | Path) -> Path:
    """Resolve and validate a project root without following child symlinks."""
    candidate = Path(path).expanduser()
    if not candidate.exists():
        raise FileNotFoundError(f"Project directory does not exist: {candidate}")
    if not candidate.is_dir():
        raise NotADirectoryError(f"Project path is not a directory: {candidate}")
    return candidate.resolve(strict=True)
