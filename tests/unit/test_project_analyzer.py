import json

from bugscout.project_analyzer import ProjectAnalyzer
from bugscout.project_analyzer.models import ScanLimits


def test_detects_vite_react_and_npm_startup(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({
        "name": "sample-web",
        "scripts": {"dev": "vite --host 0.0.0.0"},
        "dependencies": {"react": "^18.0.0", "vite": "^5.0.0"},
        "devDependencies": {"typescript": "^5.0.0"},
    }), encoding="utf-8")
    (tmp_path / "package-lock.json").write_text("{}", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.tsx").write_text("export {}", encoding="utf-8")

    manifest = ProjectAnalyzer().inspect(tmp_path)

    assert manifest.project_name == "sample-web"
    assert manifest.frameworks == ["React", "Vite"]
    assert manifest.languages == ["JavaScript", "TypeScript"]
    assert manifest.package_manager == "npm"
    assert manifest.startup_proposals[0].command == ("npm", "run", "dev")
    assert manifest.startup_proposals[0].requires_approval is True


def test_ignores_secrets_and_dependency_directories(tmp_path):
    (tmp_path / ".env").write_text("TOKEN=do-not-read", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "package.json").write_text("{}", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"name":"safe"}', encoding="utf-8")

    manifest = ProjectAnalyzer().inspect(tmp_path)

    assert ".env" not in manifest.metadata_files
    assert "node_modules/package.json" not in manifest.metadata_files
    assert "node_modules" in manifest.skipped_directories


def test_unknown_project_does_not_guess_start_command(tmp_path):
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")

    manifest = ProjectAnalyzer().inspect(tmp_path)

    assert manifest.startup_proposals == []
    assert any("No supported startup command" in warning for warning in manifest.warnings)


def test_scan_stops_at_file_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file-{index}.txt").write_text("x", encoding="utf-8")

    manifest = ProjectAnalyzer(ScanLimits(max_files=3)).inspect(tmp_path)

    assert manifest.scanned_files == 3
    assert any("configured limit" in warning for warning in manifest.warnings)


def test_project_analyzer_includes_source_aware_map(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps({"name": "mapped-app", "scripts": {"dev": "vite"}}),
        encoding="utf-8",
    )
    source = tmp_path / "src"
    source.mkdir()
    (source / "App.tsx").write_text(
        '<Route path="/dashboard" element={<Dashboard />} />',
        encoding="utf-8",
    )

    manifest = ProjectAnalyzer().inspect(tmp_path)

    assert manifest.route_hints == ["/dashboard"]
    assert manifest.routes[0]["source"] == "src/App.tsx"
    assert manifest.to_dict()["routes"][0]["path"] == "/dashboard"
