from bugscout.agent.memory import ExplorationMemory


def _observation(url, title, text="Shared page body"):
    return {
        "url": url,
        "title": title,
        "page": {
            "text": text,
            "links": [{"text": "Home", "href": "http://127.0.0.1:8000/?session=secret"}],
            "buttons": [{"text": "Open menu"}],
        },
    }


def test_memory_fingerprints_equivalent_page_states_across_urls():
    memory = ExplorationMemory()
    first = memory.record_page(_observation("http://127.0.0.1:8000/one", "Same"))
    second = memory.record_page(_observation("http://127.0.0.1:8000/two", "Same"))

    assert first["duplicate_state"] is False
    assert second["duplicate_state"] is True
    assert first["fingerprint"] == second["fingerprint"]


def test_memory_records_action_history_and_redacts_query_values(tmp_path):
    memory = ExplorationMemory()
    memory.record_page(_observation("http://127.0.0.1:8000/?token=private", "Home"))
    memory.record_action({
        "page": "http://127.0.0.1:8000/?token=private",
        "target": "http://127.0.0.1:8000/about?session=secret",
        "action": "navigate_link",
    })

    path = memory.save(tmp_path / "memory.json")
    content = path.read_text(encoding="utf-8")

    assert "private" not in content
    assert "secret" not in content
    assert len(memory.to_dict()["action_history"]) == 1
    assert memory.to_dict()["explored_element_count"] == 2


def test_memory_normalizes_equivalent_whitespace():
    memory = ExplorationMemory()
    first = memory.record_page(_observation("http://127.0.0.1:8000/a", "Same", "One  two\nthree"))
    second = memory.record_page(_observation("http://127.0.0.1:8000/b", "Same", "One\ttwo three"))

    assert first["fingerprint"] == second["fingerprint"]
    assert second["duplicate_state"] is True
