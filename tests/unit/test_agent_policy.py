import pytest
from bugscout.agent.contracts import AgentAction, CandidateLink
from bugscout.agent.policy import ActionPolicy
from bugscout.agent.planner import RuleBasedPlanner, OllamaPlanner

ORIGIN = ("http", "127.0.0.1", 8000)

def test_action_contract_rejects_unknown_or_malformed_actions():
    with pytest.raises(ValueError):
        AgentAction.from_dict({"action": "run_shell"})
    with pytest.raises(ValueError):
        AgentAction.from_dict({"action": "navigate_link", "link_index": True})

def test_policy_accepts_only_observed_same_origin_links():
    policy = ActionPolicy(ORIGIN, max_pages=5)
    links = [CandidateLink(0, "About", "http://127.0.0.1:8000/about")]
    assert policy.authorize(AgentAction("navigate_link", 0), links, set(), set(), 0, 1) == links[0]
    with pytest.raises(ValueError, match="exact local origin"):
        policy.authorize(AgentAction("navigate_link", 1), [CandidateLink(1, "Away", "http://127.0.0.1:9000/")], set(), set(), 0, 1)

def test_policy_rejects_unobserved_or_repeated_links():
    policy = ActionPolicy(ORIGIN, max_pages=5)
    link = CandidateLink(0, "About", "http://127.0.0.1:8000/about")
    with pytest.raises(ValueError, match="not observed"):
        policy.authorize(AgentAction("navigate_link", 3), [link], set(), set(), 0, 1)
    with pytest.raises(ValueError, match="already been visited"):
        policy.authorize(AgentAction("navigate_link", 0), [link], {link.href}, set(), 0, 1)

def test_rule_planner_selects_only_unvisited_observed_link():
    link = CandidateLink(4, "Next", "http://127.0.0.1:8000/next")
    action = RuleBasedPlanner().choose("/", "Home", [link], set())
    assert action == AgentAction("navigate_link", 4, "Explore the next unvisited observed link.")
    assert RuleBasedPlanner().choose("/", "Home", [link], {link.href}).action == "stop"

def test_ollama_requires_local_endpoint():
    with pytest.raises(ValueError, match="local HTTP"):
        OllamaPlanner("model", "https://example.com/api/chat")
