"""Read-only first-pass browser inspection using Playwright."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse


class BrowserController:
    def __init__(self, timeout_ms: int = 15000):
        self.timeout_ms = timeout_ms

    def inspect(self, url: str, output_dir: str | Path) -> dict:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Browser inspection is restricted to localhost URLs.")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("Playwright is not installed. Run: pip install -e '.[browser]' and then: playwright install chromium") from exc

        out = Path(output_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        console: list[dict] = []
        page_errors: list[str] = []
        failed_requests: list[dict] = []
        blocked_external_requests: list[dict] = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1365, "height": 900}, accept_downloads=False)
            page = context.new_page()
            page.set_default_timeout(self.timeout_ms)
            allowed_origin = (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            def local_only(route):
                request_url = urlparse(route.request.url)
                request_origin = (request_url.scheme, request_url.hostname, request_url.port or (443 if request_url.scheme == "https" else 80))
                if request_origin == allowed_origin:
                    route.continue_()
                else:
                    blocked_external_requests.append({"url": route.request.url[:1000], "reason": "outside_allowed_local_origin"})
                    route.abort()
            page.route("**/*", local_only)
            page.on("console", lambda msg: console.append({"type": msg.type, "text": msg.text[:1000]}) if msg.type == "error" else None)
            page.on("pageerror", lambda error: page_errors.append(str(error)[:1000]))
            page.on("requestfailed", lambda request: failed_requests.append({"url": request.url[:1000], "method": request.method, "failure": (request.failure or "")[:500]}) if not any(item["url"] == request.url[:1000] for item in blocked_external_requests) else None)
            response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            page.wait_for_timeout(700)
            screenshot = out / "page.png"
            page.screenshot(path=str(screenshot), full_page=True, animations="disabled")
            snapshot = page.evaluate("""() => ({
              url: location.href,
              title: document.title,
              text: (document.body?.innerText || '').slice(0, 12000),
              links: [...document.querySelectorAll('a[href]')].filter(e => e.getClientRects().length).slice(0, 150).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,180), href:e.href})),
              buttons: [...document.querySelectorAll('button,[role=button],input[type=button],input[type=submit]')].filter(e => e.getClientRects().length).slice(0, 150).map(e => ({text:(e.innerText||e.value||e.getAttribute('aria-label')||'').trim().slice(0,180), disabled:!!e.disabled, type:e.getAttribute('type'), aria_label:e.getAttribute('aria-label')||''})),
              forms: [...document.forms].slice(0, 50).map(f => ({method:(f.method||'get').toLowerCase(), action:f.action, fields:[...f.elements].slice(0,50).map(e=>({tag:e.tagName.toLowerCase(),type:e.type||'',name:e.name||'',required:!!e.required}))})),
              viewport: {width: innerWidth, height: innerHeight, documentWidth: document.documentElement.scrollWidth, documentHeight: document.documentElement.scrollHeight},
              horizontalOverflow: document.documentElement.scrollWidth > innerWidth,
              images: [...document.images].filter(e => e.getClientRects().length).slice(0,100).map(e => ({src:e.currentSrc||e.src, alt_present:e.hasAttribute('alt')}))
            })""")
            result = {
                "url": snapshot["url"], "http_status": response.status if response else None,
                "title": snapshot["title"], "page": snapshot, "console_errors": console,
                "page_errors": page_errors, "failed_requests": failed_requests,
                "blocked_external_requests": blocked_external_requests,
                "screenshot": screenshot.name,
            }
            context.close()
            browser.close()
        (out / "observation.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        return result
