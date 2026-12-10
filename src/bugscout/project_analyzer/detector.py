"""Framework, language, package-manager and startup hint detection."""

import json
import tomllib
from pathlib import Path
from typing import Any

from bugscout.project_analyzer.models import ProjectManifest, StartupProposal

LOCKFILES = {
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "package-lock.json": "npm",
    "bun.lockb": "bun",
    "bun.lock": "bun",
}
JS_FRAMEWORKS = {
    "vite": "Vite",
    "next": "Next.js",
    "react": "React",
    "vue": "Vue",
    "@angular/core": "Angular",
    "svelte": "Svelte",
    "nuxt": "Nuxt",
    "express": "Express",
}
PY_FRAMEWORKS = {
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    "streamlit": "Streamlit",
}


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def _read_pyproject(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            value = tomllib.load(handle)
        return value if isinstance(value, dict) else {}
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def detect_project(root: Path, files: list[Path], metadata: list[Path]) -> ProjectManifest:
    relative_files = {str(path.relative_to(root)).replace("\\", "/") for path in files}
    metadata_names = {path.name for path in metadata}
    frameworks: set[str] = set()
    languages: set[str] = set()
    proposals: list[StartupProposal] = []
    package_manager = next((manager for lock, manager in LOCKFILES.items() if (root / lock).exists()), None)
    package = _read_json(root / "package.json") if "package.json" in metadata_names else {}
    pyproject = _read_pyproject(root / "pyproject.toml") if "pyproject.toml" in metadata_names else {}

    if package or "package.json" in metadata_names:
        languages.add("JavaScript")
        dependencies_raw = package.get("dependencies")
        dev_dependencies_raw = package.get("devDependencies")
        dependencies = {}
        if isinstance(dependencies_raw, dict):
            dependencies.update(dependencies_raw)
        if isinstance(dev_dependencies_raw, dict):
            dependencies.update(dev_dependencies_raw)
        for key, label in JS_FRAMEWORKS.items():
            if key in dependencies:
                frameworks.add(label)
        if "typescript" in dependencies or any(name.endswith(".ts") or name.endswith(".tsx") for name in relative_files):
            languages.add("TypeScript")
        scripts = package.get("scripts") if isinstance(package.get("scripts"), dict) else {}
        if package_manager is None:
            package_manager = "npm"
        for script_name in ("dev", "start", "serve"):
            if isinstance(scripts.get(script_name), str):
                executable = {"npm": "npm", "pnpm": "pnpm", "yarn": "yarn", "bun": "bun"}[package_manager]
                args = (executable, "run", script_name) if script_name != "start" else (executable, "run", "start")
                proposals.append(StartupProposal(
                    command=args, working_directory=str(root),
                    reason=f"package.json defines the '{script_name}' script.",
                    source="package.json",
                ))
                break

    python_markers = {"pyproject.toml", "requirements.txt", "Pipfile", "setup.py", "setup.cfg"}
    if metadata_names.intersection(python_markers) or any(name.endswith(".py") for name in relative_files):
        languages.add("Python")
        project_metadata = pyproject.get("project", {})
        if not isinstance(project_metadata, dict):
            project_metadata = {}
        declared_dependencies = project_metadata.get("dependencies", [])
        if not isinstance(declared_dependencies, list):
            declared_dependencies = []
        dependency_text = " ".join(str(item).lower() for item in declared_dependencies)
        optional = project_metadata.get("optional-dependencies", {})
        if isinstance(optional, dict):
            dependency_text += " " + " ".join(str(x).lower() for values in optional.values() if isinstance(values, list) for x in values)
        requirements = root / "requirements.txt"
        if requirements.is_file() and not requirements.is_symlink():
            try:
                if requirements.stat().st_size <= 1_000_000:
                    dependency_text += " " + requirements.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                pass
        for key, label in PY_FRAMEWORKS.items():
            if key in dependency_text:
                frameworks.add(label)
        if (root / "manage.py").is_file():
            frameworks.add("Django")
            proposals.append(StartupProposal(
                command=("python", "manage.py", "runserver", "127.0.0.1:8000"),
                working_directory=str(root), reason="Django manage.py entry point detected.",
                source="manage.py",
            ))
        elif "Streamlit" in frameworks:
            app_file = next((name for name in ("app.py", "streamlit_app.py", "main.py") if (root / name).is_file()), None)
            if app_file:
                proposals.append(StartupProposal(
                    command=("streamlit", "run", app_file),
                    working_directory=str(root), reason="Streamlit dependency and app entry point detected.",
                    source=app_file,
                ))
        elif "FastAPI" in frameworks and (root / "main.py").is_file():
            proposals.append(StartupProposal(
                command=("uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"),
                working_directory=str(root), reason="FastAPI dependency and main.py detected; ASGI object name is assumed.",
                source="pyproject.toml / requirements.txt",
            ))
        elif "Flask" in frameworks and (root / "app.py").is_file():
            proposals.append(StartupProposal(
                command=("flask", "--app", "app", "run", "--host", "127.0.0.1", "--port", "5000"),
                working_directory=str(root), reason="Flask dependency and app.py detected.",
                source="pyproject.toml / requirements.txt",
            ))

    if "index.html" in relative_files and not proposals:
        proposals.append(StartupProposal(
            command=("python", "-m", "http.server", "8000", "--bind", "127.0.0.1"),
            working_directory=str(root),
            reason="Static index.html detected; Python's built-in server can serve this folder locally.",
            source="index.html",
        ))

    if "Cargo.toml" in metadata_names:
        languages.add("Rust")
    if "go.mod" in metadata_names:
        languages.add("Go")
    if "composer.json" in metadata_names:
        languages.add("PHP")

    project_name = str(package.get("name") or pyproject.get("project", {}).get("name") or root.name)
    project_type = "web" if frameworks or "package.json" in metadata_names or "index.html" in relative_files else ("python" if "Python" in languages else "unknown")
    entry_points = [name for name in (
        "index.html", "src/main.tsx", "src/main.jsx", "src/main.ts", "src/main.js",
        "main.py", "app.py", "manage.py", "server.js", "index.js",
    ) if name in relative_files or (root / name).is_file()]

    return ProjectManifest(
        root=str(root), project_name=project_name, project_type=project_type,
        frameworks=sorted(frameworks), languages=sorted(languages),
        package_manager=package_manager, entry_points=entry_points,
        metadata_files=sorted(str(p.relative_to(root)).replace("\\", "/") for p in metadata),
        scanned_files=len(files), skipped_directories=[], startup_proposals=proposals,
    )
