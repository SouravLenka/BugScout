from __future__ import annotations

import json
import pytest

from bugscout.agent.explainer import (
    ExplanationError,
    FindingExplanation,
    OllamaExplainer,
    add_explanations,
)
from bugscout.agent.ollama_client import OllamaClient


EXPLANATION = {
    "summary": "The request failed.",
    "technical_explanation": "A request did not complete successfully.",
    "potential_impact": "The affected feature may not load.",
    "possible_root_cause": "Unknown from the available evidence.",
    "suggested_fix": "Inspect the observed request failure.",
    "uncertainty": "The evidence does not identify the server-side cause.",
}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit):
        return json.dumps(self.payload).encode()


def test_explanation_contract_rejects_missing_extra_and_unbounded_fields():
    assert FindingExplanation.from_dict(EXPLANATION).summary == EXPLANATION["summary"]
    with pytest.raises(ValueError):
        FindingExplanation.from_dict({**EXPLANATION, "severity": "high"})
    with pytest.raises(ValueError):
        FindingExplanation.from_dict({**EXPLANATION, "summary": "x" * 801})


def test_ollama_explainer_sends_only_sanitized_finding_and_validates_output(monkeypatch):
    seen = {}

    class Opener:
        def open(self, request, timeout):
            seen["request"] = request
            seen["timeout"] = timeout
            return FakeResponse({"message": {"content": json.dumps(EXPLANATION)}})

    monkeypatch.setattr("urllib.request.build_opener", lambda *_args: Opener())
    original = {
        "id": "BS-1", "title": "Network failure", "category": "network",
        "expected": "Request succeeds", "actual": "token=secret-value request failed",
        "evidence": {"request": {"url": "http://127.0.0.1:8000/data?token=secret-value"}},
        "severity": "high",
    }
    explanation = OllamaExplainer("qwen2.5:3b", timeout=4).explain(original)
    request_data = json.loads(seen["request"].data)
    user_text = request_data["messages"][1]["content"]
    assert explanation.summary == EXPLANATION["summary"]
    assert seen["timeout"] == 4
    assert "secret-value" not in user_text
    assert original["severity"] == "high"
    assert original["evidence"]["request"]["url"].endswith("?token=secret-value")


def test_ollama_rejects_remote_endpoint_and_invalid_model_output(monkeypatch):
    with pytest.raises(ValueError):
        OllamaExplainer("model", "https://example.com/api/chat")

    class Opener:
        def open(self, *_args, **_kwargs):
            return FakeResponse({"message": {"content": '{"summary":"only one field"}'}})

    monkeypatch.setattr("urllib.request.build_opener", lambda *_args: Opener())
    with pytest.raises(ExplanationError):
        OllamaExplainer("model").explain({})


def test_shared_ollama_client_enforces_local_endpoint_and_timeout_bounds():
    with pytest.raises(ValueError):
        OllamaClient("model", "http://example.com:11434/api/chat")
    with pytest.raises(ValueError):
        OllamaClient("model", "http://127.0.0.1:11434/api/chat?token=x")
    with pytest.raises(ValueError):
        OllamaClient("model", timeout=0)


def test_explanation_failure_preserves_deterministic_finding():
    finding = {"id": "BS-1", "severity": "high", "evidence": {"actual": "failed"}}
    original = json.loads(json.dumps(finding))

    class Unavailable:
        def explain(self, _finding):
            raise ExplanationError("unavailable")

    assert add_explanations([finding], Unavailable()) == (0, 1)
    assert finding["id"] == original["id"]
    assert finding["severity"] == original["severity"]
    assert finding["evidence"] == original["evidence"]
    assert finding["explanation_status"] == "unavailable"
