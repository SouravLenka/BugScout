"""Per-run exploration memory for URL and page-state deduplication."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def _safe_url(value: str) -> str:
    """Keep URL identity without query values or fragments that may contain secrets."""
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", "", ""))


def _stable_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:12000]


class ExplorationMemory:
    """Tracks visited locations, equivalent page states, elements and action history."""

    def __init__(self) -> None:
        self.visited_urls: set[str] = set()
        self.state_fingerprints: set[str] = set()
        self.explored_elements: set[str] = set()
        self.pages: list[dict] = []
        self.action_history: list[dict] = []

    @staticmethod
    def fingerprint(observation: dict) -> str:
        page = observation.get("page", {})
        payload = {
            "title": _stable_text(observation.get("title", "")),
            "text": _stable_text(page.get("text", "")),
            "links": sorted(
                (_stable_text(link.get("text")), _safe_url(str(link.get("href", ""))))
                for link in page.get("links", [])
            ),
            "buttons": sorted(
                _stable_text(button.get("text") or button.get("aria_label"))
                for button in page.get("buttons", [])
            ),
            "interaction_inventory": sorted(
                (
                    str(item.get("element_id", "")),
                    str(item.get("risk", "")),
                    str(item.get("aria_expanded", "")),
                    str(item.get("aria_selected", "")),
                )
                for item in observation.get("interaction_inventory", [])
            ),
        }
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def record_page(self, observation: dict) -> dict:
        safe_url = _safe_url(str(observation.get("url", "")))
        fingerprint = self.fingerprint(observation)
        duplicate_url = safe_url in self.visited_urls
        duplicate_state = fingerprint in self.state_fingerprints
        self.visited_urls.add(safe_url)
        self.state_fingerprints.add(fingerprint)

        page = observation.get("page", {})
        elements = []
        for link in page.get("links", []):
            key = hashlib.sha256(
                f"link|{_safe_url(str(link.get('href', '')))}|{_stable_text(link.get('text'))}".encode()
            ).hexdigest()
            self.explored_elements.add(key)
            elements.append(key)
        for button in page.get("buttons", []):
            key = hashlib.sha256(
                f"button|{_stable_text(button.get('text') or button.get('aria_label'))}".encode()
            ).hexdigest()
            self.explored_elements.add(key)
            elements.append(key)

        record = {
            "url": safe_url,
            "fingerprint": fingerprint,
            "duplicate_url": duplicate_url,
            "duplicate_state": duplicate_state,
            "element_keys": elements,
        }
        self.pages.append(record)
        return record

    def record_action(self, action: dict) -> None:
        item = dict(action)
        if item.get("page"):
            item["page"] = _safe_url(str(item["page"]))
        if item.get("target"):
            item["target"] = _safe_url(str(item["target"]))
        self.action_history.append(item)

    def to_dict(self) -> dict:
        return {
            "schema_version": 1,
            "visited_urls": sorted(self.visited_urls),
            "state_fingerprints": sorted(self.state_fingerprints),
            "explored_element_count": len(self.explored_elements),
            "pages": self.pages,
            "action_history": self.action_history,
        }

    def save(self, path: str | Path) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return destination
