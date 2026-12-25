"""Shared bounded HTTP transport for local Ollama operations."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse


class LocalOllamaError(RuntimeError):
    """The configured local Ollama service is unavailable or returned invalid data."""


class _LoopbackRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        parsed = urlparse(new_url)
        if (
            parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and parsed.username is None
            and parsed.password is None
        ):
            return super().redirect_request(request, response, code, message, headers, new_url)
        return None


class OllamaClient:
    """Send bounded requests to an HTTP Ollama service on loopback only."""

    def __init__(
        self,
        model: str,
        endpoint: str = "http://127.0.0.1:11434/api/chat",
        timeout: float = 20.0,
    ):
        parsed = urlparse(endpoint)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Ollama endpoint contains an invalid port.") from exc
        if (
            not model or len(model) > 100
            or parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or not parsed.path.startswith("/")
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("Ollama endpoint must be a local HTTP address and model name must be valid.")
        if not 0.1 <= timeout <= 120:
            raise ValueError("Ollama timeout must be between 0.1 and 120 seconds.")
        self.model = model
        self.endpoint = endpoint
        self.timeout = timeout
        self._origin = f"http://{parsed.netloc}"

    def _request(self, url: str, payload: dict[str, Any] | None, limit: int) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method="POST" if data is not None else "GET",
        )
        try:
            opener = urllib.request.build_opener(_LoopbackRedirectHandler())
            with opener.open(request, timeout=self.timeout) as response:
                result = json.loads(response.read(limit))
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise LocalOllamaError("Local Ollama request failed or returned invalid JSON.") from exc
        if not isinstance(result, dict):
            raise LocalOllamaError("Local Ollama returned an invalid response object.")
        return result

    def chat(self, messages: list[dict[str, str]]) -> str:
        result = self._request(
            self.endpoint,
            {
                "model": self.model,
                "stream": False,
                "format": "json",
                "messages": messages,
                "options": {"temperature": 0},
            },
            1_000_000,
        )
        content = result.get("message", {}).get("content") if isinstance(result.get("message"), dict) else None
        if not isinstance(content, str):
            raise LocalOllamaError("Local Ollama response is missing message content.")
        return content

    def model_names(self) -> set[str]:
        result = self._request(f"{self._origin}/api/tags", None, 1_000_000)
        models = result.get("models")
        if not isinstance(models, list):
            raise LocalOllamaError("Local Ollama model list is malformed.")
        return {
            str(item["name"])
            for item in models
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
