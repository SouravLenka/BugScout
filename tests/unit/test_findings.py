from bugscout.findings import normalize_findings, sanitize_payload


def _candidate(url="http://127.0.0.1:8000/profile?token=private"):
    return {
        "category": "javascript",
        "title": "Uncaught page exception",
        "severity": "high",
        "confidence": "high",
        "url": url,
        "expected": "The page should render without uncaught exceptions.",
        "actual": "TypeError: request failed",
        "evidence": {
            "page_error": "Bearer very-secret-token",
            "request": {"url": "http://127.0.0.1:8000/api?session=private"},
            "password": "dont-store-this",
        },
        "status": "ignored-input-status",
    }


def test_normalizes_and_deduplicates_same_finding_across_query_variants():
    findings = normalize_findings([
        _candidate(),
        _candidate("http://127.0.0.1:8000/profile?token=another-secret"),
    ])

    assert len(findings) == 1
    assert findings[0]["occurrence_count"] == 2
    assert findings[0]["url"] == "http://127.0.0.1:8000/profile"
    assert findings[0]["status"] == "observed_not_manually_verified"


def test_redacts_secrets_from_finding_evidence():
    findings = normalize_findings([_candidate()])
    serialized = repr(findings)

    assert "very-secret-token" not in serialized
    assert "private" not in serialized
    assert "dont-store-this" not in serialized
    assert "[REDACTED]" in serialized


def test_rejects_incomplete_or_invalid_finding_candidates():
    assert normalize_findings([{"title": "incomplete"}]) == []
    invalid = _candidate()
    invalid["severity"] = "catastrophic"
    assert normalize_findings([invalid]) == []


def test_sanitizes_sensitive_keys_and_url_values():
    result = sanitize_payload({
        "authorization": "Bearer secret",
        "href": "http://127.0.0.1:8000/path?code=abc#fragment",
    })

    assert result["authorization"] == "[REDACTED]"
    assert result["href"] == "http://127.0.0.1:8000/path"


def test_rejects_non_loopback_finding_urls():
    candidate = _candidate("https://example.com/login")
    assert normalize_findings([candidate]) == []


def test_keeps_distinct_elements_and_errors_separate_but_groups_repeats():
    first = _candidate()
    first["category"] = "accessibility"
    first["title"] = "Button has no accessible name"
    first["actual"] = "An unnamed button was observed."
    first["evidence"] = {"element": {"selector": "main > button:nth-of-type(1)", "tag": "button"}}
    second = {**first, "evidence": {"element": {"selector": "main > button:nth-of-type(2)", "tag": "button"}}}
    repeated = {**first, "url": "http://127.0.0.1:8000/profile?session=other"}

    findings = normalize_findings([first, second, repeated])

    assert len(findings) == 2
    assert sorted(item["occurrence_count"] for item in findings) == [1, 2]
    assert len({item["id"] for item in findings}) == 2


def test_distinguishes_errors_and_ignores_volatile_error_values():
    base = _candidate()
    first = {**base, "evidence": {"page_error": "TypeError: request 123456 failed at 2025-01-01T12:00:00Z"}}
    repeated = {**base, "evidence": {"page_error": "TypeError: request 987654 failed at 2026-02-02T13:00:00Z"}}
    different = {**base, "evidence": {"page_error": "ReferenceError: missing function"}}

    findings = normalize_findings([first, repeated, different])

    assert len(findings) == 2
    assert sorted(item["occurrence_count"] for item in findings) == [1, 2]


def test_distinguishes_failed_request_paths_without_retaining_query_values():
    first = _candidate()
    first["category"] = "network"
    first["title"] = "Network request failed"
    first["evidence"] = {"request": {"url": "https://api.example.test/a?token=secret", "failure": "timeout"}}
    second = {**first, "evidence": {"request": {"url": "https://api.example.test/b?token=another", "failure": "timeout"}}}

    findings = normalize_findings([first, second])

    assert len(findings) == 2
    assert "secret" not in repr(findings)


def test_preserves_sanitized_recommendation_and_reproduction_sequence():
    candidate = _candidate()
    candidate["recommended_fix"] = "Add a stable accessible label. token=hidden-value"
    candidate["action_sequence"] = [{"action": "navigate_link", "target": "http://127.0.0.1:8000/?token=private"}]

    finding = normalize_findings([candidate])[0]

    assert "Add a stable accessible label." in finding["recommended_fix"]
    assert "hidden-value" not in finding["recommended_fix"]
    assert finding["action_sequence"][0]["target"] == "http://127.0.0.1:8000/"
