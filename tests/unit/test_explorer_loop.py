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
    assert result["pages_visited"] == 2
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


def test_explorer_queues_every_unique_observed_same_origin_link(tmp_path, monkeypatch):
    class MultiLinkBrowser:
        def inspect(self, url, output_dir):
            output_dir.mkdir(parents=True, exist_ok=True)
            path = url.rsplit("/", 1)[-1] or "home"
            links = [] if path in {"a", "b", "c"} else [
                {"text": "A", "href": "http://127.0.0.1:8000/a"},
                {"text": "B", "href": "http://127.0.0.1:8000/b"},
                {"text": "A duplicate", "href": "http://127.0.0.1:8000/a#top"},
                {"text": "External", "href": "https://example.com/"},
                {"text": "C", "href": "http://127.0.0.1:8000/c"},
            ]
            return {
                "url": url, "title": path, "http_status": 200,
                "page": {"text": path, "links": links, "buttons": [], "images": []},
                "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": "page.png",
            }

    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", MultiLinkBrowser)
    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, max_pages=5)

    assert result["pages_visited"] == 4
    assert {page["url"] for page in result["pages"]} == {
        "http://127.0.0.1:8000/",
        "http://127.0.0.1:8000/a",
        "http://127.0.0.1:8000/b",
        "http://127.0.0.1:8000/c",
    }
    assert result["stop_reason"] == "queue_exhausted"


def test_explorer_records_depth_limit_and_continues_queued_pages(tmp_path, monkeypatch):
    class DepthBrowser:
        def inspect(self, url, output_dir):
            output_dir.mkdir(parents=True, exist_ok=True)
            segment = url.rsplit("/", 1)[-1]
            path = f"/{segment}" if segment else "/"
            depth = int(path[2:]) if path.startswith("/d") and path[2:].isdigit() else 0
            links = []
            if depth < 4:
                links.append({"text": f"Next {depth}", "href": f"http://127.0.0.1:8000/d{depth + 1}"})
            if url.endswith("/d1"):
                links.append({"text": "Side", "href": "http://127.0.0.1:8000/side"})
            return {
                "url": url, "title": url, "http_status": 200,
                "page": {"text": url, "links": links, "buttons": [], "images": []},
                "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": "page.png",
            }

    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", DepthBrowser)
    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, max_pages=10)

    assert "http://127.0.0.1:8000/side" in result["visited_urls"]
    assert result["stop_reason"] == "depth_limit_reached"
    assert any(item["policy"] == "depth_limit_reached" for item in result["decisions"])


def test_navigation_failure_is_reported_and_other_queued_pages_continue(tmp_path, monkeypatch):
    class FlakyBrowser:
        def inspect(self, url, output_dir):
            if url.endswith("/bad"):
                raise TimeoutError("navigation timeout")
            output_dir.mkdir(parents=True, exist_ok=True)
            links = [] if url.endswith("/good") else [
                {"text": "Bad", "href": "http://127.0.0.1:8000/bad"},
                {"text": "Good", "href": "http://127.0.0.1:8000/good"},
            ]
            return {
                "url": url, "title": "Page", "http_status": 200,
                "page": {"text": url, "links": links, "buttons": [], "images": []},
                "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": "page.png",
            }

    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", FlakyBrowser)
    result = explore_local_site("http://127.0.0.1:8000/", tmp_path, max_pages=5)

    assert result["navigation_failures"] == 1
    assert "http://127.0.0.1:8000/good" in result["visited_urls"]
    assert any(item["category"] == "navigation" for item in result["findings"])


def test_page_progress_callback_receives_successful_and_failed_pages(tmp_path, monkeypatch):
    class CallbackBrowser:
        def inspect(self, url, output_dir):
            if url.endswith("/bad"):
                raise TimeoutError("not available")
            output_dir.mkdir(parents=True, exist_ok=True)
            return {
                "url": url, "title": "Home", "http_status": 200,
                "page": {"text": "Home", "links": [
                    {"text": "Bad", "href": "http://127.0.0.1:8000/bad"}
                ], "buttons": [], "images": []},
                "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": "page.png",
            }

    monkeypatch.setattr("bugscout.agent.explorer.BrowserController", CallbackBrowser)
    reported = []
    explore_local_site(
        "http://127.0.0.1:8000/", tmp_path, on_page=reported.append,
    )

    assert len(reported) == 2
    assert reported[0]["navigation_failed"] is False
    assert reported[1]["navigation_failed"] is True
