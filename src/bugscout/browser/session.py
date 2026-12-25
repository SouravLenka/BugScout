"""Persistent, exact-origin Playwright session for read-only and safe UI actions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from bugscout.findings import sanitize_payload
from bugscout.interaction import build_interaction_inventory

if TYPE_CHECKING:
    from bugscout.agent.contracts import InteractionAction


SNAPSHOT_SCRIPT = r"""() => {
  const visible = e => !!e.getClientRects().length;
  const text = e => (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0,180);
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
  const idCounts = new Map();
  for (const e of document.querySelectorAll('[id]')) idCounts.set(e.id, (idCounts.get(e.id)||0)+1);
  const controls = [...document.querySelectorAll('button,[role=button],[role=tab],input[type=button],input[type=submit],a[href]')]
    .filter(visible).slice(0,200).map(e => {
      const ids = (e.getAttribute('aria-controls')||'').trim().split(/\s+/).filter(Boolean);
      const targetCount = ids.reduce((sum,id)=>sum+(idCounts.get(id)||0),0);
      return {
        tag:e.tagName.toLowerCase(), role:e.getAttribute('role')||'', type:e.type||'',
        text:text(e), aria_label:e.getAttribute('aria-label')||'', title:e.getAttribute('title')||'',
        href:e.tagName==='A'?e.href:'', selector:selector(e), disabled:!!e.disabled,
        form_owner:!!e.form, aria_expanded:e.getAttribute('aria-expanded')||'',
        aria_controls:e.getAttribute('aria-controls')||'', aria_selected:e.getAttribute('aria-selected')||'',
        controls_target_exists:ids.length===1 && targetCount===1,
        controls_target_count:targetCount
      };
    });
  const images = [...document.images].filter(visible).slice(0,150).map(e => ({
    src:(e.currentSrc||e.src||'').split('?')[0].split('#')[0].slice(0,500),
    alt_present:e.hasAttribute('alt'), alt_empty:e.getAttribute('alt')==='',
    selector:selector(e), width:e.naturalWidth, height:e.naturalHeight,
    loaded:e.complete && e.naturalWidth > 0
  }));
  const fields = [...document.querySelectorAll('input,select,textarea')].filter(visible).slice(0,150).map(e => ({
    tag:e.tagName.toLowerCase(), type:e.type||'', name:e.name||'', id:e.id||'', required:!!e.required,
    form_owner:!!e.form, has_associated_label:!!(e.labels && e.labels.length),
    aria_label:e.getAttribute('aria-label')||'', aria_labelledby:e.getAttribute('aria-labelledby')||'',
    selector:selector(e)
  }));
  const nav = performance.getEntriesByType('navigation')[0];
  const resources = performance.getEntriesByType('resource');
  const duplicateIds = [...document.querySelectorAll('[id]')].map(e=>e.id)
    .filter((id,index,all)=>all.indexOf(id)!==index).slice(0,50);
  return {
    url:location.href, title:document.title, text:(document.body?.innerText||'').slice(0,12000),
    links:controls.filter(e=>e.tag==='a').map(e=>({text:e.text,href:e.href,selector:e.selector})).slice(0,150),
    buttons:controls.filter(e=>e.tag!=='a').slice(0,150), controls, fields, images,
    forms:[...document.forms].slice(0,50).map(f=>({
      method:(f.method||'get').toLowerCase(), action:f.action.split('?')[0].split('#')[0],
      fields:[...f.elements].slice(0,50).map(e=>({tag:e.tagName.toLowerCase(),type:e.type||'',name:e.name||'',required:!!e.required,has_associated_label:!!(e.labels&&e.labels.length)}))
    })),
    headings:[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(visible).slice(0,100).map(e=>({level:Number(e.tagName.substring(1)),text:text(e),selector:selector(e)})),
    landmarks:[...document.querySelectorAll('main,nav,header,footer,aside,[role=main],[role=navigation]')].filter(visible).map(e=>e.tagName.toLowerCase()),
    duplicate_ids:duplicateIds,
    viewport:{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,documentHeight:document.documentElement.scrollHeight},
    horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
    performance:nav?{
      dom_content_loaded_ms:Math.round(nav.domContentLoadedEventEnd),load_event_ms:Math.round(nav.loadEventEnd),
      response_start_ms:Math.round(nav.responseStart),
      transfer_size_bytes:resources.reduce((sum,e)=>sum+(e.transferSize||0),0),resource_count:resources.length
    }:null
  };
}"""


class BrowserSession:
    """Own one Chromium page and apply exact-origin, GET-only request policy."""

    def __init__(self, base_url: str, timeout_ms: int = 15000):
        parsed = urlparse(base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("Browser session is restricted to localhost URLs.")
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ValueError("Invalid local application port.") from exc
        self.base_url = base_url
        self.allowed_origin = (parsed.scheme, parsed.hostname, port)
        self.timeout_ms = timeout_ms
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._last_http_status: int | None = None
        self._console_errors: list[dict] = []
        self._page_errors: list[str] = []
        self._failed_requests: list[dict] = []
        self._blocked_external_requests: list[dict] = []
        self._blocked_non_get_requests: list[dict] = []
        self._blocked_keys: set[tuple[str, str]] = set()

    def __enter__(self) -> "BrowserSession":
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Playwright is not installed. Run: pip install -e '.[browser]' "
                "and then: playwright install chromium"
            ) from exc
        self._playwright = sync_playwright().start()
        try:
            self._browser = self._playwright.chromium.launch(headless=True)
            self._context = self._browser.new_context(
                viewport={"width": 1365, "height": 900}, accept_downloads=False,
            )
            self._page = self._context.new_page()
            self._page.set_default_timeout(self.timeout_ms)
            self._install_request_policy()
            self._page.on("console", self._on_console)
            self._page.on("pageerror", lambda error: self._page_errors.append(str(error)[:1000]))
            self._page.on("requestfailed", self._on_failed_request)
        except Exception as exc:
            self.__exit__(None, None, None)
            raise RuntimeError("Could not initialize the Chromium browser session.") from exc
        return self

    def __exit__(self, *_args) -> None:
        try:
            if self._context is not None:
                self._context.close()
        finally:
            try:
                if self._browser is not None:
                    self._browser.close()
            finally:
                if self._playwright is not None:
                    self._playwright.stop()
        self._page = self._context = self._browser = self._playwright = None

    def _on_console(self, message) -> None:
        if message.type != "error":
            return
        text = message.text[:1000]
        if (
            "Failed to load resource: net::ERR_FAILED" in text
            and self._blocked_external_requests
        ):
            return
        self._console_errors.append({"type": message.type, "text": text})

    def _require_page(self):
        if self._page is None:
            raise RuntimeError("Browser session is not open.")
        return self._page

    @staticmethod
    def _url_parts(url: str) -> tuple[str, str, int]:
        parsed = urlparse(url)
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ValueError("Invalid local application port.") from exc
        return parsed.scheme, parsed.hostname or "", port

    def _is_same_origin(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
            return (
                self._url_parts(url) == self.allowed_origin
                and parsed.username is None
                and parsed.password is None
            )
        except ValueError:
            return False

    @staticmethod
    def _clean_url(url: str) -> str:
        parsed = urlparse(url)
        return parsed._replace(query="", fragment="").geturl()[:1000]

    def _install_request_policy(self) -> None:
        self._require_page()

        def local_get_only(route) -> None:
            request = route.request
            clean_url = self._clean_url(request.url)
            if not self._is_same_origin(request.url):
                self._blocked_external_requests.append({
                    "url": clean_url,
                    "method": request.method,
                    "reason": "outside_allowed_local_origin",
                })
                self._blocked_keys.add((clean_url, request.method.upper()))
                route.abort()
                return
            if request.method.upper() != "GET":
                self._blocked_non_get_requests.append({
                    "url": clean_url,
                    "method": request.method.upper(),
                    "reason": "non_get_request_blocked",
                })
                self._blocked_keys.add((clean_url, request.method.upper()))
                route.abort()
                return
            route.continue_()

        self._context.route("**/*", local_get_only)
        self._context.on("page", lambda popup: popup.close())

    def _on_failed_request(self, request) -> None:
        clean_url = self._clean_url(request.url)
        method = request.method.upper()
        if (clean_url, method) in self._blocked_keys:
            return
        failure = (request.failure or "")[:500]
        if any(marker in failure.casefold() for marker in ("err_aborted", "aborterror", "request was aborted")):
            return
        self._failed_requests.append({
            "url": clean_url,
            "method": method,
            "failure": failure,
        })

    def navigate(self, url: str) -> None:
        if not self._is_same_origin(url):
            raise ValueError("Browser navigation is restricted to the exact selected local origin.")
        page = self._require_page()
        self._console_errors.clear()
        self._page_errors.clear()
        self._failed_requests.clear()
        self._blocked_external_requests.clear()
        self._blocked_non_get_requests.clear()
        self._blocked_keys.clear()
        response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        self._last_http_status = response.status if response else None
        page.wait_for_timeout(250)

    def observe(
        self,
        output_dir: str | Path,
        filename: str = "page.png",
        capture_responsive: bool = True,
    ) -> dict[str, Any]:
        page = self._require_page()
        out = Path(output_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out / filename), full_page=True, animations="disabled")
        snapshot = page.evaluate(SNAPSHOT_SCRIPT)
        responsive_checks = []
        if capture_responsive:
            for width, height, label in (
                (1365, 900, "desktop"), (768, 1024, "tablet"), (390, 844, "mobile"),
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
        inventory = build_interaction_inventory(snapshot, self.allowed_origin)
        result = {
            "interaction_inventory": inventory,
            "authentication_boundary": (
                any(str(field.get("type", "")).casefold() == "password"
                    for field in snapshot.get("fields", []))
                or any("Authentication controls" in str(item.get("reason", ""))
                       for item in inventory)
            ),
            "url": snapshot["url"],
            "http_status": self._last_http_status,
            "title": snapshot["title"],
            "page": snapshot,
            "responsive_checks": responsive_checks,
            "performance": snapshot.get("performance"),
            "console_errors": list(self._console_errors),
            "page_errors": list(self._page_errors),
            "failed_requests": list(self._failed_requests),
            "blocked_external_requests": list(self._blocked_external_requests),
            "blocked_non_get_requests": list(self._blocked_non_get_requests),
            "screenshot": filename,
        }
        (out / "observation.json").write_text(
            json.dumps(sanitize_payload(result), indent=2, ensure_ascii=False), encoding="utf-8",
        )
        return result

    def inspect(self, url: str, output_dir: str | Path) -> dict[str, Any]:
        self.navigate(url)
        return self.observe(output_dir)

    def execute(self, action: "InteractionAction", element: dict[str, Any]) -> dict[str, Any]:
        """Execute only a policy-authorized disclosure or tab action."""
        page = self._require_page()
        before_url = page.url
        selector = str(element.get("selector", ""))
        if not selector:
            return {"executed": False, "error": "Missing observed selector.", "url_changed": False}
        locator = page.locator(selector)
        try:
            if locator.count() != 1 or not locator.is_visible() or not locator.is_enabled():
                return {"executed": False, "error": "Interaction target is stale, hidden, or disabled.", "url_changed": False}
            valid = locator.evaluate("""(el, expected) => {
              const ids=(el.getAttribute('aria-controls')||'').trim().split(/\\s+/).filter(Boolean);
              const targetCount=ids.reduce((n,id)=>n+[...document.querySelectorAll('[id]')].filter(x=>x.id===id).length,0);
              if (el.form || el.disabled || ids.length!==1 || targetCount!==1) return false;
              if (expected.action==='toggle_disclosure') {
                return el.tagName==='BUTTON' && el.type==='button' &&
                  el.getAttribute('aria-controls')===expected.controls &&
                  el.getAttribute('aria-expanded')===expected.expanded;
              }
              if (expected.action==='select_tab') {
                return el.getAttribute('role')==='tab' &&
                  (el.tagName!=='BUTTON' || el.type==='button') &&
                  el.getAttribute('aria-controls')===expected.controls &&
                  el.getAttribute('aria-selected')===expected.selected;
              }
              return false;
            }""", {
                "action": action.action,
                "controls": element.get("aria_controls", ""),
                "expanded": element.get("aria_expanded", ""),
                "selected": element.get("aria_selected", ""),
            })
            if not valid:
                return {"executed": False, "error": "Interaction semantics changed after observation.", "url_changed": False}
            locator.click(timeout=min(self.timeout_ms, 3000))
            page.wait_for_timeout(150)
        except Exception as exc:
            return {
                "executed": False,
                "error": f"{type(exc).__name__}: {str(exc)[:300]}",
                "url_changed": page.url != before_url,
            }
        if not self._is_same_origin(page.url):
            return {
                "executed": False,
                "error": "Interaction navigated outside the selected origin.",
                "url_changed": False,
            }
        return {
            "executed": True,
            "url_changed": page.url != before_url,
            "blocked_external_requests": list(self._blocked_external_requests),
            "blocked_non_get_requests": list(self._blocked_non_get_requests),
            "failed_requests": list(self._failed_requests),
            "console_errors": list(self._console_errors),
            "page_errors": list(self._page_errors),
        }
