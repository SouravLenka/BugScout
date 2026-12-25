from bugscout.cli import _approval_granted, _print_findings


def test_approval_is_case_insensitive_and_ignores_surrounding_whitespace():
    assert _approval_granted("YES")
    assert _approval_granted("yes")
    assert _approval_granted(" YeS ")
    assert not _approval_granted("y")
    assert not _approval_granted("yes please")


def test_cli_prints_findings_and_report_location(tmp_path, capsys):
    report = tmp_path / "report.md"
    findings = [
        {
            "id": "BS-123",
            "title": "Uncaught page exception",
            "severity": "high",
            "category": "javascript",
            "confidence": "high",
            "url": "http://127.0.0.1:8000/",
        }
    ]

    _print_findings(findings, report)
    output = capsys.readouterr().out

    assert "[HIGH] Uncaught page exception" in output
    assert "BS-123" in output
    assert "http://127.0.0.1:8000/" in output
    assert str(report) in output
    assert str(report.with_suffix(".json")) in output


def test_cli_explains_when_no_findings_were_detected(tmp_path, capsys):
    _print_findings([], tmp_path / "report.md")
    output = capsys.readouterr().out

    assert "No deterministic findings were detected." in output
    assert "does not prove the application is defect-free" in output


def test_interactive_startup_prompts_for_application_url(monkeypatch):
    from bugscout.cli import _interactive_arguments

    monkeypatch.setattr("builtins.input", lambda prompt: "http://127.0.0.1:5173")
    assert _interactive_arguments() == [".", "--launch", "--url", "http://127.0.0.1:5173"]


def test_cli_imports_project_source_correlation():
    from bugscout.project_analyzer import correlate_runtime_url

    assert callable(correlate_runtime_url)


def test_environment_check_reports_missing_chromium(monkeypatch, capsys):
    from bugscout.cli import _run_environment_checks

    monkeypatch.setattr("bugscout.cli._environment_checks", lambda: [
        ("Python", True, "3.12 (requires 3.11+)"),
        ("Playwright", True, "1.50 installed"),
        ("Chromium", False, "missing at C:/browser.exe"),
    ])

    assert _run_environment_checks(True, False, "qwen2.5:3b") == 1
    assert "MISSING Chromium" in capsys.readouterr().out


def test_ollama_check_is_local_and_validates_selected_model(monkeypatch):
    import json
    from bugscout.cli import _ollama_check

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return json.dumps({"models": [{"name": "qwen2.5:3b"}]}).encode()

    class Opener:
        def open(self, request, timeout):
            assert request.full_url == "http://127.0.0.1:11434/api/tags"
            assert timeout == 2.0
            return Response()

    monkeypatch.setattr(
        "bugscout.agent.ollama_client.urllib.request.build_opener",
        lambda *_handlers: Opener(),
    )

    assert _ollama_check("qwen2.5:3b") == (True, "service is running; model 'qwen2.5:3b' is available")
    assert _ollama_check("missing:latest")[0] is False


def test_page_progress_prints_inspection_and_finding_count(capsys):
    from bugscout.cli import _print_page_progress

    _print_page_progress({"url": "http://127.0.0.1:8000/", "finding_ids": ["a", "b"]}, 1, 5)
    assert "Page 1/5 inspected" in capsys.readouterr().out
