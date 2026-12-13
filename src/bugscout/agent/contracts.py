"""Strict contracts shared by planners and the browser policy."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

ActionType = Literal["navigate_link", "stop"]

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
