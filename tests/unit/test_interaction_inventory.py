import pytest

from bugscout.agent.interaction import build_interaction_inventory, classify_control


@pytest.mark.parametrize(
    ("control", "risk"),
    [
        ({"tag": "a", "text": "About", "href": "http://127.0.0.1:8000/about"}, "navigation_candidate"),
        ({"tag": "button", "text": "Delete project"}, "blocked"),
        ({"tag": "button", "text": "Save changes"}, "approval_required"),
        ({"tag": "input", "type": "checkbox", "name": "newsletter"}, "approval_required"),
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
    assert inventory[1]["risk"] == "approval_required"
    assert inventory[1]["label"] == "search"
