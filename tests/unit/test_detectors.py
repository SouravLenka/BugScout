from bugscout.detectors import detect_findings


def test_detects_runtime_and_layout_signals():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "http_status": 200,
        "page_errors": ["TypeError: broken"],
        "console_errors": [{"type": "error", "text": "bad"}],
        "failed_requests": [{"url": "http://127.0.0.1:8000/api", "failure": "connection reset"}],
        "page": {
            "horizontalOverflow": True,
            "viewport": {"width": 800, "documentWidth": 1200},
            "buttons": [],
            "images": [],
        },
    }
    findings = detect_findings(observation)
    assert {item["category"] for item in findings} == {
        "javascript", "console", "network", "layout",
    }
    assert all(item["id"].startswith("BS-") for item in findings)


def test_empty_observation_does_not_claim_application_is_bug_free():
    assert detect_findings({"url": "http://127.0.0.1:8000/", "page": {}}) == []


def test_detects_mobile_overflow_and_accessibility_findings_with_element_evidence():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "page": {
            "buttons": [{
                "tag": "button", "text": "", "aria_label": "",
                "selector": "main > button:nth-of-type(1)",
            }],
            "links": [{"text": "", "href": "http://127.0.0.1:8000/help", "selector": "a:nth-of-type(1)"}],
            "images": [{
                "src": "http://127.0.0.1:8000/missing.png",
                "alt_present": False, "loaded": False, "selector": "img:nth-of-type(1)",
            }],
            "fields": [{
                "tag": "input", "type": "text", "has_associated_label": False,
                "selector": "input:nth-of-type(1)",
            }],
            "headings": [{"level": 1, "text": "Home"}, {"level": 3, "text": "Details"}],
            "duplicate_ids": ["submit"],
        },
        "responsive_checks": [
            {"profile": "desktop", "width": 1365, "document_width": 1365, "horizontal_overflow": False},
            {"profile": "mobile", "width": 390, "document_width": 620, "horizontal_overflow": True},
        ],
        "performance": {"dom_content_loaded_ms": 4100, "load_event_ms": 4300},
    }

    findings = detect_findings(observation)
    titles = {item["title"] for item in findings}

    assert "Horizontal overflow at mobile viewport" in titles
    assert "Button has no accessible name" in titles
    assert "Link has no accessible name" in titles
    assert "Image is missing alternative text" in titles
    assert "Image resource failed to load" in titles
    assert "Form control has no associated label" in titles
    assert "Heading levels skip a hierarchy level" in titles
    assert "Duplicate HTML IDs detected" in titles
    assert "Slow DOM content readiness" in titles
    button = next(item for item in findings if item["title"] == "Button has no accessible name")
    assert button["evidence"]["element"]["selector"] == "main > button:nth-of-type(1)"


def test_decorative_images_with_explicit_empty_alt_are_not_flagged():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "page": {"images": [{"alt_present": True, "alt_empty": True, "loaded": True, "src": "/decoration.svg"}]},
    }
    assert not any(item["category"] == "accessibility" for item in detect_findings(observation))


def test_blocked_external_images_are_not_reported_as_broken_local_resources():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "page": {
            "images": [{
                "src": "https://cdn.example.com/image.png",
                "alt_present": True,
                "loaded": False,
            }],
        },
        "blocked_external_requests": [{
            "url": "https://cdn.example.com/image.png",
            "reason": "outside_allowed_local_origin",
        }],
    }
    assert not any(item["category"] == "resource" for item in detect_findings(observation))


def test_intentional_request_abort_and_blocked_external_console_noise_are_suppressed():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "console_errors": [{"type": "error", "text": "Failed to load resource: net::ERR_FAILED"}],
        "blocked_external_requests": [{"url": "https://fonts.example.test/font.woff2"}],
        "failed_requests": [{"url": "http://127.0.0.1:8000/api", "failure": "net::ERR_ABORTED"}],
        "page": {},
    }
    assert not detect_findings(observation)


def test_non_abort_request_failures_are_still_reported():
    observation = {
        "url": "http://127.0.0.1:8000/",
        "failed_requests": [{"url": "http://127.0.0.1:8000/api", "failure": "connection refused"}],
        "page": {},
    }
    assert any(item["category"] == "network" for item in detect_findings(observation))


def test_explicit_spa_not_found_page_is_reported_even_with_http_200():
    observation = {
        "url": "http://127.0.0.1:8000/missing-page", "http_status": 200,
        "page": {"text": "404 Page not found. This route does not exist.",
                 "headings": [{"level": 1, "text": "Page not found"}]},
    }
    findings = detect_findings(observation)
    assert any(item["title"] == "Observed route renders a not-found page" for item in findings)
