"""One-page compatibility facade over the persistent browser session."""
from __future__ import annotations

from pathlib import Path

from bugscout.browser.session import BrowserSession


class BrowserController:
    """Keep the existing one-page inspection API for read-only exploration."""

    def __init__(self, timeout_ms: int = 15000):
        self.timeout_ms = timeout_ms

    def inspect(self, url: str, output_dir: str | Path) -> dict:
        with BrowserSession(url, timeout_ms=self.timeout_ms) as session:
            return session.inspect(url, output_dir)
