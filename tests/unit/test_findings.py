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
