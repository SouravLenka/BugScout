"""Deterministic guardrails; planner output is never trusted directly."""
from __future__ import annotations
from urllib.parse import urlparse
from bugscout.agent.contracts import AgentAction, CandidateLink, InteractionAction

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

    def authorize_interaction(
        self,
        action: InteractionAction,
        inventory: list[dict],
        attempted_elements: set[str],
        interactions_used: int,
        max_interactions: int,
        authentication_boundary: bool = False,
    ) -> dict:
        """Authorize only a typed action on a freshly observed safe candidate."""
        if authentication_boundary:
            raise ValueError("Interactions are blocked at an authentication boundary.")
        if interactions_used >= max_interactions:
            raise ValueError("Interaction budget exhausted.")
        if action.action not in {"toggle_disclosure", "select_tab"}:
            raise ValueError("Interaction action is not in the allowlist.")
        element = next(
            (item for item in inventory if item.get("element_id") == action.element_id),
            None,
        )
        if element is None:
            raise ValueError("Interaction target was not present in the current inventory.")
        if element.get("risk") != "safe_interaction_candidate":
            raise ValueError("Target control is not classified as a safe interaction candidate.")
        if element.get("interaction_kind") != action.action:
            raise ValueError("Action does not match the observed control semantics.")
        if element.get("disabled"):
            raise ValueError("Disabled controls cannot be activated.")
        if not element.get("selector"):
            raise ValueError("Safe control has no observed selector.")
        if element["element_id"] in attempted_elements:
            raise ValueError("Interaction target has already been attempted in this run.")
        return element
