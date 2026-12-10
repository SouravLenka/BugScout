from bugscout.project_analyzer import ProjectAnalyzer


def test_static_html_project_gets_loopback_server_proposal(tmp_path):
    (tmp_path / "index.html").write_text("<h1>fixture</h1>", encoding="utf-8")
    manifest = ProjectAnalyzer().inspect(tmp_path)
    assert manifest.project_type == "web"
    assert manifest.startup_proposals[0].command == ("python", "-m", "http.server", "8000", "--bind", "127.0.0.1")
