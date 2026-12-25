import pytest

from bugscout.interaction import build_interaction_inventory, classify_control


@pytest.mark.parametrize(
    ("control", "risk"),
    [
        ({"tag": "a", "text": "About", "href": "http://127.0.0.1:8000/about"}, "navigation_candidate"),
        ({"tag": "button", "text": "Delete project"}, "blocked"),
        ({"tag": "button", "text": "Save changes"}, "approval_required"),
        ({"tag": "input", "type": "checkbox", "name": "newsletter"}, "blocked"),
        ({"tag": "div", "text": "Static heading"}, "observe_only"),
    ],
)
def test_control_risk_classification_is_conservative(control, risk):
    assert classify_control(control)["risk"] == risk


def test_inventory_is_bounded_deduplicated_and_does_not_execute_controls():
    observation = {
        "page": {
            "controls": [
                {"tag": "button", "text": "Open menu", "selector": "#menu"},
                {"tag": "button", "text": "Open menu", "selector": "#menu"},
            ],
            "fields": [
                {"tag": "input", "type": "text", "name": "search", "selector": "#search"}
            ],
        }
    }
    inventory = build_interaction_inventory(observation)
    assert len(inventory) == 2
    assert inventory[0]["risk"] == "approval_required"
    assert inventory[1]["risk"] == "blocked"
    assert inventory[1]["label"] == "search"


def test_explicit_disclosures_and_tabs_are_the_only_safe_candidates():
    base = {"tag": "button", "type": "button", "selector": "#control",
            "aria_controls": "panel", "controls_target_exists": True,
            "controls_target_count": 1}
    disclosure = classify_control({**base, "aria_expanded": "false"})
    tab = classify_control({**base, "tag": "div", "role": "tab", "aria_selected": "false"})
    assert disclosure["interaction_kind"] == "toggle_disclosure"
    assert tab["interaction_kind"] == "select_tab"
    assert classify_control({**base, "form_owner": True, "aria_expanded": "false"})["risk"] != "safe_interaction_candidate"
    assert classify_control({**base, "aria_controls": "", "aria_expanded": "false"})["risk"] != "safe_interaction_candidate"
