"""Bounded filesystem scanner that ignores symlinks and sensitive files."""

from dataclasses import dataclass
from pathlib import Path

from bugscout.project_analyzer.models import ScanLimits

IGNORED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor",
    ".venv", "venv", "env", "__pycache__", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", ".tox", ".next", ".nuxt", ".svelte-kit", "dist", "build",
    "coverage", ".coverage", ".idea", ".vscode", "target", "out",
}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    "credentials.json", "secrets.json",
}
METADATA_NAMES = {
    "package.json", "pyproject.toml", "requirements.txt", "Pipfile",
    "setup.py", "setup.cfg", "manage.py", "Cargo.toml", "go.mod",
    "composer.json", "angular.json", "vite.config.js", "vite.config.ts",
    "next.config.js", "next.config.ts", "next.config.mjs", "nuxt.config.ts",
    "svelte.config.js", "README.md",
}


@dataclass
class ScanResult:
    files: list[Path]
    metadata_files: list[Path]
    skipped_directories: list[str]
    warnings: list[str]


class ProjectScanner:
    def __init__(self, limits: ScanLimits | None = None):
        self.limits = limits or ScanLimits()

    def scan(self, root: Path) -> ScanResult:
        files: list[Path] = []
        metadata: list[Path] = []
        skipped: set[str] = set()
        warnings: list[str] = []
        stack: list[tuple[Path, int]] = [(root, 0)]

        while stack:
            current, depth = stack.pop()
            try:
                entries = sorted(current.iterdir(), key=lambda p: p.name.lower())
            except PermissionError:
                warnings.append(f"Permission denied while scanning: {current.relative_to(root)}")
                continue
            except OSError as exc:
                warnings.append(f"Could not scan {current.relative_to(root)}: {type(exc).__name__}")
                continue

            for entry in entries:
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_dir():
                        if entry.name in IGNORED_DIRS or entry.name.startswith(".cache"):
                            skipped.add(entry.name)
                            continue
                        if depth < self.limits.max_depth:
                            stack.append((entry, depth + 1))
                        else:
                            warnings.append(f"Maximum scan depth reached at: {entry.relative_to(root)}")
                        continue
                    if not entry.is_file() or entry.name in SENSITIVE_NAMES:
                        continue
                    if entry.name.startswith(".env"):
                        continue
                    files.append(entry)
                    if entry.name in METADATA_NAMES:
                        try:
                            if entry.stat().st_size <= self.limits.max_metadata_bytes:
                                metadata.append(entry)
                            else:
                                warnings.append(f"Metadata file exceeds size limit: {entry.relative_to(root)}")
                        except OSError:
                            warnings.append(f"Could not inspect metadata file: {entry.relative_to(root)}")
                    if len(files) >= self.limits.max_files:
                        warnings.append(f"File scan stopped at configured limit ({self.limits.max_files}).")
                        return ScanResult(files, metadata, sorted(skipped), warnings)
                except OSError:
                    continue

        return ScanResult(files, metadata, sorted(skipped), warnings)
