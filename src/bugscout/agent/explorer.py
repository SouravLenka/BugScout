"""A conservative same-origin crawler for read-only website exploration."""
from __future__ import annotations
from collections import deque
from pathlib import Path
from urllib.parse import urldefrag, urlparse
from bugscout.browser import BrowserController
from bugscout.detectors import detect_findings


def _same_origin(candidate: str, origin: tuple[str, str, int | None]) -> bool:
    parsed = urlparse(candidate)
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return False
    return (parsed.scheme, parsed.hostname or "", port) == origin


def explore_local_site(start_url: str, output_dir: str | Path, max_pages: int = 5) -> dict:
    """Visit only discovered same-origin GET pages, with a strict page budget."""
    if not 1 <= max_pages <= 10:
        raise ValueError("max_pages must be between 1 and 10.")
    start = urlparse(start_url)
    if start.scheme not in {"http", "https"} or start.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Autonomous exploration is restricted to a local application URL.")
    origin = (start.scheme, start.hostname, start.port or (443 if start.scheme == "https" else 80))
    queue = deque([(urldefrag(start_url)[0], 0)])
    queued = {urldefrag(start_url)[0]}
    visited: set[str] = set()
    pages: list[dict] = []
    findings: dict[str, dict] = {}
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    while queue and len(pages) < max_pages:
        url, depth = queue.popleft()
        if url in visited:
            continue
        visited.add(url)
        page_dir = root / f"page-{len(pages) + 1:02d}"
        observation = BrowserController().inspect(url, page_dir)
        page_findings = detect_findings(observation)
        for finding in page_findings:
            findings.setdefault(finding["id"], finding)
        pages.append({"url": observation["url"], "title": observation["title"], "depth": depth, "screenshot": f"page-{len(pages) + 1:02d}/{observation['screenshot']}", "observation": observation, "finding_ids": [item["id"] for item in page_findings]})
        if depth >= 3:
            continue
        for link in observation.get("page", {}).get("links", []):
            target = urldefrag(str(link.get("href", "")))[0]
            if not target or target in queued or not _same_origin(target, origin):
                continue
            queued.add(target)
            queue.append((target, depth + 1))
    return {"start_url": start_url, "pages_visited": len(pages), "page_budget": max_pages, "pages": pages, "findings": list(findings.values()), "visited_urls": sorted(visited)}
