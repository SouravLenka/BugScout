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
