import pytest
from bugscout.browser.controller import BrowserController


def test_browser_rejects_non_local_targets(tmp_path):
    with pytest.raises(ValueError, match="localhost"):
        BrowserController().inspect("https://example.com", tmp_path)
