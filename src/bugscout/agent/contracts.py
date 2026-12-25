"""Strict contracts shared by planners and the browser policy."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

ActionType = Literal["navigate_link", "stop"]
InteractionType = Literal["toggle_disclosure", "select_tab"]

@dataclass(frozen=True)
class CandidateLink:
    index: int
    text: str
    href: str

@dataclass(frozen=True)
class AgentAction:
    action: ActionType
    link_index: int | None = None
    reason: str = ""

    @classmethod
    def from_dict(cls, payload: object) -> "AgentAction":
        if not isinstance(payload, dict):
            raise ValueError("Planner output must be a JSON object.")
        action = payload.get("action")
        if action not in {"navigate_link", "stop"}:
            raise ValueError("Unsupported planner action.")
        index = payload.get("link_index")
        if action == "navigate_link" and (not isinstance(index, int) or isinstance(index, bool) or index < 0):
            raise ValueError("navigate_link requires a non-negative integer link_index.")
        if action == "stop" and index is not None:
            raise ValueError("stop must not include link_index.")
        reason = payload.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 300:
            raise ValueError("Action reason must be a string of at most 300 characters.")
        return cls(action=action, link_index=index, reason=reason)


@dataclass(frozen=True)
class InteractionAction:
    """A typed proposal referencing an element in the current DOM inventory."""

    action: InteractionType
    element_id: str
    reason: str = ""

    @classmethod
    def from_dict(cls, payload: object) -> "InteractionAction":
        if not isinstance(payload, dict):
            raise ValueError("Interaction output must be a JSON object.")
        action = payload.get("action")
        if action not in {"toggle_disclosure", "select_tab"}:
            raise ValueError("Unsupported interaction action.")
        element_id = payload.get("element_id")
        if not isinstance(element_id, str) or not element_id or len(element_id) > 80:
            raise ValueError("Interaction action requires a bounded element_id.")
        reason = payload.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 300:
            raise ValueError("Interaction reason must be a string of at most 300 characters.")
        return cls(action=action, element_id=element_id, reason=reason)
