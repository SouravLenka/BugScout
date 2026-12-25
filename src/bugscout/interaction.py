"""Risk classification for discovered controls; this module never executes actions."""
from __future__ import annotations

from typing import Any

_BLOCKED_TERMS = (
    "delete", "remove account", "erase", "destroy", "purchase", "buy now",
    "checkout", "pay", "transfer", "send message", "send email", "submit order",
    "unsubscribe", "cancel subscription", "publish", "deploy",
)
_APPROVAL_TERMS = (
    "save", "submit", "login", "log in", "sign in", "sign up", "register",
    "upload", "download", "export", "import", "invite", "share", "update",
    "change password", "confirm", "apply", "book", "reserve",
)


def classify_control(control: dict[str, Any]) -> dict[str, str]:
    """Classify a DOM control conservatively without clicking or filling it."""
    label = " ".join(
        str(control.get(key, "")) for key in ("text", "aria_label", "title", "name", "type")
    ).casefold()
    tag = str(control.get("tag", "")).casefold()
    role = str(control.get("role", "")).casefold()
    control_type = str(control.get("type", "")).casefold()
    href = str(control.get("href", "")).strip()

    if any(term in label for term in _BLOCKED_TERMS):
        return {"risk": "blocked", "reason": "Potentially destructive or externally consequential action."}
    if tag == "a" and href:
        return {"risk": "navigation_candidate", "reason": "Link must still pass exact-origin and observed-link policy."}
    if any(term in label for term in _APPROVAL_TERMS):
        return {"risk": "approval_required", "reason": "Action may submit data or change application state."}
    if control_type in {"submit", "image"}:
        return {"risk": "approval_required", "reason": "Submit-like controls are never activated automatically."}
    if tag in {"button", "input", "textarea", "select"} or control_type in {
        "checkbox", "radio", "button", "file"
    } or role in {"button", "tab", "menuitem", "checkbox", "radio", "switch", "combobox"}:
        return {"risk": "approval_required", "reason": "Interactive state changes are disabled in inventory-only mode."}
    return {"risk": "observe_only", "reason": "No interaction is proposed for this element."}


def build_interaction_inventory(observation: dict[str, Any]) -> list[dict[str, Any]]:
    """Return bounded, classified control metadata with stable per-page indices."""
    page = observation.get("page", observation)
    candidates = list(page.get("controls", [])) + list(page.get("fields", []))
    inventory = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(candidates[:300]):
        if not isinstance(item, dict):
            continue
        selector = str(item.get("selector", ""))[:300]
        label = str(item.get("text") or item.get("aria_label") or item.get("name") or item.get("title") or "")[:180]
        identity = (str(item.get("tag", "")).casefold(), selector or label)
        if identity in seen:
            continue
        seen.add(identity)
        inventory.append({
            "index": len(inventory),
            "tag": str(item.get("tag", "")).casefold()[:20],
            "role": str(item.get("role", "")).casefold()[:30],
            "type": str(item.get("type", "")).casefold()[:30],
            "label": label,
            "selector": selector,
            "href": str(item.get("href", ""))[:1000],
            **classify_control(item),
        })
    return inventory
