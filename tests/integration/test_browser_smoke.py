from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from bugscout.browser import BrowserController
from bugscout.detectors import detect_findings


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>BugScout browser smoke fixture</title>
<style>
body { margin: 0; }
.wide { width: 720px; height: 20px; }
</style></head>
<body>
<header><h1>Smoke fixture</h1></header>
<main>
<button id="mystery"><svg aria-hidden="true"></svg></button>
<a href="/next"></a>
<img src="/missing-image.png">
<input type="text" name="email">
<div class="wide">intentional mobile overflow</div>
</main>
</body></html>"""
        if self.path == "/missing-image.png":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


def test_real_chromium_inspection_captures_evidence(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/?session=browser-secret"
        observation = BrowserController(timeout_ms=5000).inspect(url, tmp_path)
        findings = detect_findings(observation)

        assert observation["http_status"] == 200
        assert (tmp_path / "page.png").exists()
        assert (tmp_path / "observation.json").exists()
        persisted = (tmp_path / "observation.json").read_text(encoding="utf-8")
        assert "browser-secret" not in persisted
        assert {item["profile"] for item in observation["responsive_checks"]} == {
            "desktop", "tablet", "mobile",
        }
        assert any(item["title"] == "Button has no accessible name" for item in findings)
        assert any(item["title"] == "Image is missing alternative text" for item in findings)
        assert any(item["title"] == "Horizontal overflow at mobile viewport" for item in findings)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
