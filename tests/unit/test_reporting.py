import json
from bugscout.reporting import write_report


def test_writes_json_and_markdown_report(tmp_path):
    observation = {"url": "http://127.0.0.1:8000/", "title": "Fixture"}
    findings = [{"id": "BS-123", "title": "Console error", "severity": "medium", "category": "console", "confidence": "high", "status": "observed_not_manually_verified", "url": observation["url"], "actual": "TypeError", "expected": "No runtime error", "evidence": {"message": "TypeError"}}]
    json_path, markdown_path = write_report(observation, findings, tmp_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["findings"][0]["id"] == "BS-123"
    assert "Console error" in markdown_path.read_text(encoding="utf-8")
