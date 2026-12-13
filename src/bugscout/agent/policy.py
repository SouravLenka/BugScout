"""Deterministic guardrails; planner output is never trusted directly."""
from __future__ import annotations
from urllib.parse import urlparse
from bugscout.agent.contracts import AgentAction, CandidateLink

class ActionPolicy:
    def __init__(self, origin: tuple[str, str, int], max_pages: int, max_depth: int = 3):
        if not 1 <= max_pages <= 10:
            raise ValueError("max_pages must be between 1 and 10.")
        self.origin = origin
        self.max_pages = max_pages
        self.max_depth = max_depth

    def authorize(self, action: AgentAction, links: list[CandidateLink], visited: set[str], queued: set[str], current_depth: int, pages_visited: int) -> CandidateLink | None:
        if action.action == "stop":
            return None
        if pages_visited + len(queued - visited) >= self.max_pages:
            raise ValueError("Page budget exhausted.")
        if current_depth >= self.max_depth:
            raise ValueError("Navigation depth budget exhausted.")
        candidates = {link.index: link for link in links}
        link = candidates.get(action.link_index)
        if link is None:
            raise ValueError("Planner selected a link that was not observed.")
        parsed = urlparse(link.href)
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ValueError("Planner selected a malformed URL.") from exc
        if (parsed.scheme, parsed.hostname or "", port) != self.origin:
            raise ValueError("Navigation outside the exact local origin is forbidden.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are forbidden.")
        if link.href in visited or link.href in queued:
            raise ValueError("URL has already been visited or queued.")
        return link
