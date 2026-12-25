"""Read-only first-pass browser inspection using Playwright."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from bugscout.findings import sanitize_payload
from bugscout.agent.interaction import build_interaction_inventory


class BrowserController:
    def __init__(self, timeout_ms: int = 15000):
        self.timeout_ms = timeout_ms

    def inspect(self, url: str, output_dir: str | Path) -> dict:
        parsed = urlparse(url)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("Browser inspection is restricted to localhost URLs.")
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ValueError("Invalid local application port.") from exc
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Playwright is not installed. Run: pip install -e '.[browser]' "
                "and then: playwright install chromium"
            ) from exc

        out = Path(output_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        console: list[dict] = []
        page_errors: list[str] = []
        failed_requests: list[dict] = []
        blocked_external_requests: list[dict] = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1365, "height": 900},
                accept_downloads=False,
            )
            page = context.new_page()
            page.set_default_timeout(self.timeout_ms)
            allowed_origin = (parsed.scheme, parsed.hostname, port)

            def local_only(route):
                request_url = urlparse(route.request.url)
                try:
                    request_port = request_url.port or (
                        443 if request_url.scheme == "https" else 80
                    )
                except ValueError:
                    request_port = -1
                request_origin = (request_url.scheme, request_url.hostname, request_port)
                if request_origin == allowed_origin:
                    route.continue_()
                else:
                    blocked_external_requests.append({
                        "url": request_url._replace(query="", fragment="").geturl()[:1000],
                        "reason": "outside_allowed_local_origin",
                    })
                    route.abort()

            page.route("**/*", local_only)
            page.on(
                "console",
                lambda msg: console.append({
                    "type": msg.type, "text": msg.text[:1000]
                }) if msg.type == "error" else None,
            )
            page.on("pageerror", lambda error: page_errors.append(str(error)[:1000]))

            def on_failed_request(request):
                clean_url = request.url.split("?", 1)[0].split("#", 1)[0][:1000]
                if not any(item["url"] == clean_url for item in blocked_external_requests):
                    failed_requests.append({
                        "url": clean_url,
                        "method": request.method,
                        "failure": (request.failure or "")[:500],
                    })

            page.on("requestfailed", on_failed_request)
            response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            page.wait_for_timeout(500)
            screenshot = out / "page.png"
            page.screenshot(path=str(screenshot), full_page=True, animations="disabled")
            snapshot = page.evaluate("""() => {
              const visible = e => !!e.getClientRects().length;
              const text = e => (e.innerText || e.value || e.getAttribute('aria-label') || '').trim().slice(0,180);
              const selector = e => {
                if (e.id) return '#' + CSS.escape(e.id);
                const parts = [];
                let node = e;
                while (node && node.nodeType === Node.ELEMENT_NODE && parts.length < 5) {
                  let part = node.tagName.toLowerCase();
                  if (node.parentElement) {
                    const same = [...node.parentElement.children].filter(x => x.tagName === node.tagName);
                    if (same.length > 1) part += ':nth-of-type(' + (same.indexOf(node) + 1) + ')';
                  }
                  parts.unshift(part);
                  node = node.parentElement;
                }
                return parts.join(' > ');
              };
              const controls = [...document.querySelectorAll('button,[role=button],input[type=button],input[type=submit],a[href]')]
                .filter(visible).slice(0,200).map(e => ({
                  tag:e.tagName.toLowerCase(), role:e.getAttribute('role')||'',
                  text:text(e), aria_label:e.getAttribute('aria-label')||'',
                  title:e.getAttribute('title')||'', href:e.tagName==='A'?e.href:'',
                  selector:selector(e), disabled:!!e.disabled
                }));
              const images = [...document.images].filter(visible).slice(0,150).map(e => ({
                src:(e.currentSrc||e.src||'').split('?')[0].split('#')[0].slice(0,500),
                alt_present:e.hasAttribute('alt'), alt_empty:e.getAttribute('alt')==='',
                selector:selector(e), width:e.naturalWidth, height:e.naturalHeight,
                loaded:e.complete && e.naturalWidth > 0
              }));
              const fields = [...document.querySelectorAll('input,select,textarea')].filter(visible).slice(0,150).map(e => ({
                tag:e.tagName.toLowerCase(), type:e.type||'', name:e.name||'',
                id:e.id||'', required:!!e.required,
                has_associated_label:!!(e.labels && e.labels.length),
                aria_label:e.getAttribute('aria-label')||'',
                aria_labelledby:e.getAttribute('aria-labelledby')||'',
                selector:selector(e)
              }));
              const nav = performance.getEntriesByType('navigation')[0];
              const resources = performance.getEntriesByType('resource');
              const duplicateIds = [...document.querySelectorAll('[id]')].map(e=>e.id)
                .filter((id,index,all)=>all.indexOf(id)!==index).slice(0,50);
              return {
                url:location.href, title:document.title,
                text:(document.body?.innerText||'').slice(0,12000),
                links:controls.filter(e=>e.tag==='a').map(e=>({text:e.text,href:e.href,selector:e.selector})).slice(0,150),
                buttons:controls.filter(e=>e.tag!=='a').slice(0,150),
                controls, fields, images,
                forms:[...document.forms].slice(0,50).map(f=>({
                  method:(f.method||'get').toLowerCase(),
                  action:f.action.split('?')[0].split('#')[0],
                  fields:[...f.elements].slice(0,50).map(e=>({
                    tag:e.tagName.toLowerCase(),type:e.type||'',name:e.name||'',
                    required:!!e.required,has_associated_label:!!(e.labels&&e.labels.length)
                  }))
                })),
                headings:[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(visible).slice(0,100).map(e=>({
                  level:Number(e.tagName.substring(1)),text:text(e),selector:selector(e)
                })),
                landmarks:[...document.querySelectorAll('main,nav,header,footer,aside,[role=main],[role=navigation]')].filter(visible).map(e=>e.tagName.toLowerCase()),
                duplicate_ids:duplicateIds,
                viewport:{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,documentHeight:document.documentElement.scrollHeight},
                horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
                performance:nav?{
                  dom_content_loaded_ms:Math.round(nav.domContentLoadedEventEnd),
                  load_event_ms:Math.round(nav.loadEventEnd),
                  response_start_ms:Math.round(nav.responseStart),
                  transfer_size_bytes:resources.reduce((sum,e)=>sum+(e.transferSize||0),0),
                  resource_count:resources.length
                }:null
              };
            }""")
            responsive_checks = []
            for width, height, label in (
                (1365, 900, "desktop"),
                (768, 1024, "tablet"),
                (390, 844, "mobile"),
            ):
                page.set_viewport_size({"width": width, "height": height})
                dimensions = page.evaluate("""() => ({
                    width:innerWidth,
                    document_width:document.documentElement.scrollWidth,
                    document_height:document.documentElement.scrollHeight,
                    horizontal_overflow:document.documentElement.scrollWidth>innerWidth
                })""")
                responsive_checks.append({"profile": label, **dimensions})
            page.set_viewport_size({"width": 1365, "height": 900})
            result = {
                "interaction_inventory": build_interaction_inventory(snapshot),
                "url": snapshot["url"],
                "http_status": response.status if response else None,
                "title": snapshot["title"],
                "page": snapshot,
                "responsive_checks": responsive_checks,
                "performance": snapshot.get("performance"),
                "console_errors": console,
                "page_errors": page_errors,
                "failed_requests": failed_requests,
                "blocked_external_requests": blocked_external_requests,
                "screenshot": screenshot.name,
            }
            context.close()
            browser.close()
        (out / "observation.json").write_text(
            json.dumps(sanitize_payload(result), indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return result
