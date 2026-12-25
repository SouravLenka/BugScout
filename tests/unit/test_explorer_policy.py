import pytest
from bugscout.agent.explorer import _canonical_url, _same_origin, explore_local_site


def test_same_origin_policy_rejects_other_ports_and_hosts():
    origin = ("http", "127.0.0.1", 8000)
    assert _same_origin("http://127.0.0.1:8000/next", origin)
    assert not _same_origin("http://127.0.0.1:9000/", origin)
    assert not _same_origin("https://example.com/", origin)


def test_canonical_url_adds_root_path_and_drops_fragment():
    assert _canonical_url("http://127.0.0.1:8000#section") == "http://127.0.0.1:8000/"
    assert _canonical_url("http://127.0.0.1:8000/users?id=1#details") == "http://127.0.0.1:8000/users?id=1"


def test_explorer_rejects_external_start_url(tmp_path):
    with pytest.raises(ValueError, match="local application"):
        explore_local_site("https://example.com", tmp_path)


def test_explorer_enforces_page_budget(tmp_path):
    with pytest.raises(ValueError, match="between 1 and 10"):
        explore_local_site("http://127.0.0.1:8000", tmp_path, max_pages=11)
