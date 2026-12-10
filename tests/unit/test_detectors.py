from bugscout.detectors import detect_findings

def test_detects_runtime_and_layout_signals():
    observation = {"url": "http://127.0.0.1:8000/", "http_status": 200, "page_errors": ["TypeError: broken"], "console_errors": [{"type": "error", "text": "bad"}], "failed_requests": [{"url": "http://127.0.0.1:8000/api", "failure": "connection reset"}], "page": {"horizontalOverflow": True, "viewport": {"width": 800, "documentWidth": 1200}, "buttons": [], "images": []}}
    findings = detect_findings(observation)
    assert {item["category"] for item in findings} == {"javascript", "console", "network", "layout"}
    assert all(item["id"].startswith("BS-") for item in findings)

def test_empty_observation_does_not_claim_application_is_bug_free():
    assert detect_findings({"url": "http://127.0.0.1:8000/", "page": {}}) == []
