"""Risk classification for discovered controls; this module never executes actions."""
from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlparse

_BLOCKED_TERMS = (
    "delete", "remove account", "erase", "destroy", "purchase", "buy now",
    "checkout", "pay", "transfer", "send message", "send email", "submit order",
    "unsubscribe", "cancel subscription", "publish", "deploy",
)
_AUTH_TERMS = ("login", "log in", "sign in", "sign out", "log out", "register", "account")
_APPROVAL_TERMS = (
    "save", "submit", "sign up", "upload", "download", "export", "import", "invite", "share", "update",
    "change password", "confirm", "apply", "book", "reserve",
)


def _is_loopback_url(value: str, allowed_origin: tuple[str, str, int] | None) -> bool:
    try:
        parsed = urlparse(value)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        return False
    if allowed_origin is None:
        return True
    return (parsed.scheme, parsed.hostname, port) == allowed_origin


def classify_control(
    control: dict[str, Any],
    allowed_origin: tuple[str, str, int] | None = None,
) -> dict[str, str]:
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
    if any(term in label for term in _AUTH_TERMS) or control_type == "password":
        return {"risk": "blocked", "reason": "Authentication controls are outside the interaction boundary."}
    if tag == "a" and href:
        if not _is_loopback_url(href, allowed_origin):
            return {"risk": "blocked", "reason": "External or malformed links are not interaction candidates."}
        return {"risk": "navigation_candidate", "reason": "Link must still pass exact-origin and observed-link policy."}
    if control.get("disabled"):
        return {"risk": "observe_only", "reason": "Disabled controls are not activated."}
    if tag in {"input", "textarea", "select"} or control_type in {"submit", "image", "file"}:
        return {"risk": "blocked", "reason": "Form, submit, and file controls are never activated."}

    target_is_unique = bool(control.get("controls_target_exists")) and int(
        control.get("controls_target_count", 0) or 0
    ) == 1
    no_form_owner = not bool(control.get("form_owner"))
    if (
        tag == "button"
        and control_type == "button"
        and control.get("aria_expanded") in {"true", "false"}
        and control.get("aria_controls")
        and target_is_unique
        and no_form_owner
    ):
        return {
            "risk": "safe_interaction_candidate",
            "interaction_kind": "toggle_disclosure",
            "reason": "Explicit non-submit disclosure state and unique controlled target were observed.",
        }
    if role == "tab" and control.get("aria_selected") in {"true", "false"} and target_is_unique and no_form_owner:
        return {
            "risk": "safe_interaction_candidate",
            "interaction_kind": "select_tab",
            "reason": "ARIA tab state and unique controlled panel were observed.",
        }
    if any(term in label for term in _APPROVAL_TERMS):
        return {"risk": "approval_required", "reason": "Action may submit data or change application state."}
    if tag in {"button", "input", "textarea", "select"} or control_type in {
        "checkbox", "radio", "button", "file", "submit", "image"
    } or role in {"button", "tab", "menuitem", "checkbox", "radio", "switch", "combobox"}:
        return {"risk": "approval_required", "reason": "Interactive state changes are disabled in inventory-only mode."}
    return {"risk": "observe_only", "reason": "No interaction is proposed for this element."}


def build_interaction_inventory(
    observation: dict[str, Any],
    allowed_origin: tuple[str, str, int] | None = None,
) -> list[dict[str, Any]]:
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
        digest = hashlib.sha256(
            f"{identity[0]}|{selector or label}|{str(item.get('role', '')).casefold()}".encode("utf-8")
        ).hexdigest()[:12]
        classification = classify_control(item, allowed_origin)
        inventory.append({
            "element_id": f"el-{digest}",
            "index": len(inventory),
            "tag": str(item.get("tag", "")).casefold()[:20],
            "role": str(item.get("role", "")).casefold()[:30],
            "type": str(item.get("type", "")).casefold()[:30],
            "label": label,
            "selector": selector,
            "href": str(item.get("href", ""))[:1000],
            "aria_expanded": str(item.get("aria_expanded", ""))[:10],
            "aria_controls": str(item.get("aria_controls", ""))[:180],
            "aria_selected": str(item.get("aria_selected", ""))[:10],
            "controls_target_exists": bool(item.get("controls_target_exists")),
            "controls_target_count": int(item.get("controls_target_count", 0) or 0),
            "form_owner": bool(item.get("form_owner")),
            "disabled": bool(item.get("disabled")),
            **classification,
        })
    return inventory
