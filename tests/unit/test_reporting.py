import json

from bugscout.reporting import write_report


def test_writes_json_and_markdown_report(tmp_path):
    observation = {"url": "http://127.0.0.1:8000/", "title": "Fixture"}
    findings = [{
        "id": "BS-123",
        "title": "Console error",
        "severity": "medium",
        "category": "console",
        "confidence": "high",
        "status": "observed_not_manually_verified",
        "url": observation["url"],
        "actual": "TypeError",
        "expected": "No runtime error",
        "evidence": {"message": "TypeError"},
    }]
    json_path, markdown_path = write_report(observation, findings, tmp_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["findings"][0]["id"] == "BS-123"
    assert "Console error" in markdown_path.read_text(encoding="utf-8")
    assert (tmp_path / "report.html").exists()


def test_report_writes_html_and_redacts_observation_secrets(tmp_path):
    observation = {
        "url": "http://127.0.0.1:8000/?token=secret-value",
        "title": "Fixture",
        "pages": [{
            "url": "http://127.0.0.1:8000/?session=secret-value",
            "screenshot": "page-01/page.png",
        }],
        "console_errors": [{"text": "Request failed?api_key=secret-value"}],
    }
    json_path, markdown_path = write_report(observation, [], tmp_path)
    html_path = tmp_path / "report.html"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    serialized = json.dumps(payload)

    assert html_path.exists()
    assert "secret-value" not in serialized
    assert "report.html" in markdown_path.read_text(encoding="utf-8")
    assert "page-01/page.png" in html_path.read_text(encoding="utf-8")


def test_report_includes_source_screenshot_responsive_and_performance_evidence(tmp_path):
    observation = {
        "url": "http://127.0.0.1:8000/",
        "title": "Fixture",
        "pages": [{
            "url": "http://127.0.0.1:8000/",
            "title": "Fixture",
            "screenshot": "page-01/page.png",
            "source_location": {"source": "src/App.tsx", "line": 42},
        }],
        "responsive_checks": [{
            "url": "http://127.0.0.1:8000/",
            "checks": [{
                "profile": "mobile", "width": 390,
                "document_width": 620, "horizontal_overflow": True,
            }],
        }],
        "performance": [{
            "url": "http://127.0.0.1:8000/",
            "metrics": {"dom_content_loaded_ms": 4200, "load_event_ms": 4500},
        }],
    }
    findings = [{
        "id": "BS-ABCDEF123456",
        "title": "Mobile overflow",
        "severity": "medium",
        "category": "responsive",
        "confidence": "high",
        "status": "observed_not_manually_verified",
        "url": observation["url"],
        "actual": "Document width exceeds viewport",
        "expected": "No horizontal overflow",
        "evidence": {
            "source_location": {"source": "src/App.tsx", "line": 42},
            "page_screenshot": "page-01/page.png",
        },
    }]
    _, markdown_path = write_report(observation, findings, tmp_path)
    markdown = markdown_path.read_text(encoding="utf-8")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")

    assert "Responsive checks" in markdown
    assert "Performance observations" in markdown
    assert "src/App.tsx:42" in markdown
    assert "page-01/page.png" in markdown
    assert "Open page screenshot" in html
    assert "src/App.tsx" in html
    assert "Responsive checks" in html
    assert "Performance observations" in html


def test_report_includes_project_session_summary_and_escapes_untrusted_content(tmp_path):
    observation = {
        "url": "http://127.0.0.1:8000/",
        "title": "Fixture",
        "project": {"name": "Demo <script>alert(1)</script>", "root": "C:/demo", "type": "web", "frameworks": ["Vite"]},
        "session": {"run_id": "run-1", "started_at": "2025-01-01T12:00:00+00:00", "planner": "rule", "page_budget": 5, "action_budget": 10, "stop_reason": "queue_exhausted"},
        "pages_visited": 2,
        "successful_pages": 1,
        "navigation_failures": 1,
        "elapsed_seconds": 4.2,
        "stop_reason": "queue_exhausted",
    }
    findings = [{
        "id": "BS-1", "title": "Broken <link>", "severity": "high", "category": "network",
        "confidence": "high", "status": "observed_not_manually_verified", "url": observation["url"],
        "actual": "Request failed", "expected": "Request succeeds", "occurrence_count": 1,
        "recommended_fix": "Check the route handler.",
        "action_sequence": [{"action": "navigate_link", "target": observation["url"]}],
        "evidence": {"message": "connection reset"},
    }]

    json_path, markdown_path = write_report(observation, findings, tmp_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")

    assert data["summary"]["severity_counts"]["high"] == 1
    assert data["summary"]["category_counts"]["network"] == 1
    assert data["summary"]["affected_urls"] == [observation["url"]]
    assert "navigation failure(s)" in markdown
    assert "Suggested reproduction sequence" in markdown
    assert "Recommended fix" in markdown
    assert "Severity distribution" in html
    assert "Affected URLs" in html
    assert "&lt;script&gt;" in html
    assert "<script>alert(1)</script>" not in html


def test_report_renders_optional_model_explanation_as_untrusted_escaped_text(tmp_path):
    finding = {
        "id": "BS-1", "title": "Observed request failure", "severity": "medium",
        "category": "network", "confidence": "high", "status": "observed_not_manually_verified",
        "url": "http://127.0.0.1:8000/", "expected": "Request succeeds", "actual": "Request failed",
        "evidence": {"request": {"url": "http://127.0.0.1:8000/api/data"}},
        "ai_explanation": {
            "summary": "The request failed.", "technical_explanation": "Observed <b>failure</b>.",
            "potential_impact": "A feature may not load.", "possible_root_cause": "Unknown.",
            "suggested_fix": "Inspect the request handler.", "uncertainty": "Root cause is not proven.",
        },
    }
    observation = {"session": {"explanations_added": 1, "explanation_failures": 0}}
    write_report(observation, [finding], tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Optional local model explanation" in markdown
    assert "Observed &lt;b&gt;failure&lt;/b&gt;." in html
    assert "Observed <b>failure</b>." not in html
