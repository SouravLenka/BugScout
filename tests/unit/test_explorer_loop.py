from bugscout.agent.contracts import AgentAction
from bugscout.agent.explorer import explore_local_site


class FakeBrowser:
    def inspect(self, url, output_dir):
        output_dir.mkdir(parents=True, exist_ok=True)
        if url.endswith("/about"):
            links = [{"text": "Home", "href": "http://127.0.0.1:8000/"}]
            title = "About"
        else:
            links = [
                {"text": "About", "href": "http://127.0.0.1:8000/about"},
                {"text": "External", "href": "https://example.com/"},
            ]
            title = "Home"
        return {
            "url": url, "title": title, "http_status": 200,
            "page": {"links": links, "buttons": [], "images": [], "horizontalOverflow": False},
            "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": "page.png",
        }


class ChoosingPlanner:
    def choose(self, url, title, links, visited):
        for link in links:
            if link.href not in visited:
                return AgentAction("navigate_link", link.index, "test choice")
        return AgentAction("stop", reason="done")


def test_explorer_uses_planner_and_never_follows_external_links(tmp_path, monkeypatch):
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", FakeBrowser)
    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, max_pages=5, planner=ChoosingPlanner())
    assert result["pages_visited"] == 2
    assert {page["title"] for page in result["pages"]} == {"Home", "About"}
    assert all("example.com" not in url for url in result["visited_urls"])
    assert any(decision["policy"] == "allowed" for decision in result["decisions"])


def test_explorer_records_and_rejects_invalid_planner_target(tmp_path, monkeypatch):
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", FakeBrowser)

    class InvalidPlanner:
        def choose(self, url, title, links, visited):
            return AgentAction("navigate_link", 99, "invented index")

    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, planner=InvalidPlanner())
    assert result["pages_visited"] == 1
    assert result["decisions"][0]["policy"] == "rejected"
    assert "not observed" in result["decisions"][0]["reason"]


def test_explorer_stops_at_action_budget(tmp_path, monkeypatch):
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", FakeBrowser)
    result = explore_local_site(
        "http://127.0.0.1:8000/",
        tmp_path,
        max_pages=5,
        planner=ChoosingPlanner(),
        max_actions=1,
    )
    assert result["action_count"] == 1
    assert result["action_budget"] == 1
    assert result["stop_reason"] == "action_budget_exhausted"
    assert result["pages_visited"] == 1


def test_explorer_rejects_invalid_action_budget(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="max_actions"):
        explore_local_site("http://127.0.0.1:8000/", tmp_path, max_actions=101)


def test_explorer_writes_per_run_memory(tmp_path, monkeypatch):
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", FakeBrowser)
    result = explore_local_site(
        "http://127.0.0.1:8000/",
        tmp_path,
        max_pages=5,
        planner=ChoosingPlanner(),
    )

    memory_file = tmp_path / "memory.json"
    assert result["memory_file"] == str(memory_file)
    assert memory_file.exists()
    assert len(result["memory"]["visited_urls"]) == 2
    assert len(result["memory"]["action_history"]) >= 1
