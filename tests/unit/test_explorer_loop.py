from bugscout.agent.contracts import AgentAction
from bugscout.agent.explorer import explore_local_site


class FakeBrowser:
    observations = []

    def inspect(self, url, output_dir):
        output_dir.mkdir(parents=True, exist_ok=True)
        self.observations = getattr(self, "observations", [])
        self.observations.append(url)
        if url.endswith("/about"):
            links = [{"text": "Home", "href": "http://127.0.0.1:8000/"}]
            title = "About"
        else:
            links = [
                {"text": "About", "href": "http://127.0.0.1:8000/about"},
                {"text": "Contact", "href": "http://127.0.0.1:8000/contact"},
                {"text": "External", "href": "https://example.com/"},
            ]
            title = "Home"
        return {
            "url": url,
            "title": title,
            "http_status": 200,
            "page": {"links": links, "buttons": [], "images": [], "horizontalOverflow": False},
            "console_errors": [],
            "page_errors": [],
            "failed_requests": [],
            "screenshot": "page.png",
        }


class ChoosingPlanner:
    def __init__(self):
        self.calls = []

    def choose(self, url, title, links, visited):
        self.calls.append((url, set(visited)))
        for link in links:
            if link.href not in visited:
                return AgentAction("navigate_link", link.index, "test choice")
        return AgentAction("stop", reason="done")


def test_explorer_reobserves_after_each_single_navigation(tmp_path, monkeypatch):
    browser = FakeBrowser()
    planner = ChoosingPlanner()
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", lambda: browser)

    result = explore_local_site(
        "http://127.0.0.1:8000/", tmp_path, max_pages=5, planner=planner
    )

    assert result["pages_visited"] == 3
    assert [call[0] for call in planner.calls] == [
        "http://127.0.0.1:8000/",
        "http://127.0.0.1:8000/about",
        "http://127.0.0.1:8000/contact",
    ]
    assert len(result["decisions"]) == 3
    assert all(item["policy"] == "allowed" for item in result["decisions"])
    assert all("example.com" not in url for url in result["visited_urls"])


def test_rule_planner_does_not_queue_every_link_from_one_snapshot(tmp_path, monkeypatch):
    browser = FakeBrowser()
    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", lambda: browser)

    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, max_pages=2)

    assert result["pages_visited"] == 2
    assert result["visited_urls"] == [
        "http://127.0.0.1:8000/",
        "http://127.0.0.1:8000/about",
    ]
    assert len(result["decisions"]) == 2
