"""Bounded exploration orchestrated through planner and deterministic policy."""
from __future__ import annotations
from collections import deque
from pathlib import Path
from urllib.parse import urldefrag, urlparse
from bugscout.agent.contracts import CandidateLink
from bugscout.agent.planner import RuleBasedPlanner
from bugscout.agent.policy import ActionPolicy
from bugscout.browser import BrowserController
from bugscout.detectors import detect_findings


def _same_origin(candidate: str, origin: tuple[str, str, int]) -> bool:
    parsed = urlparse(candidate)
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return False
    return (parsed.scheme, parsed.hostname or "", port) == origin


def explore_local_site(start_url: str, output_dir: str | Path, max_pages: int = 5, planner=None) -> dict:
    """Explore only observed same-origin links; the policy authorizes every navigation."""
    if not 1 <= max_pages <= 10:
        raise ValueError("max_pages must be between 1 and 10.")
    start = urlparse(start_url)
    if start.scheme not in {"http", "https"} or start.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Autonomous exploration is restricted to a local application URL.")
    try:
        start_port = start.port or (443 if start.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Invalid local application port.") from exc
    origin = (start.scheme, start.hostname, start_port)
    policy = ActionPolicy(origin, max_pages=max_pages, max_depth=3)
    active_planner = planner or RuleBasedPlanner()
    start_url = urldefrag(start_url)[0]
    queue = deque([(start_url, 0)])
    queued = {start_url}
    visited: set[str] = set()
    pages: list[dict] = []
    findings: dict[str, dict] = {}
    decisions: list[dict] = []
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
        page_record = {"url": observation["url"], "title": observation["title"], "depth": depth, "screenshot": f"page-{len(pages) + 1:02d}/{observation['screenshot']}", "observation": observation, "finding_ids": [item["id"] for item in page_findings]}
        pages.append(page_record)

        links = []
        for index, item in enumerate(observation.get("page", {}).get("links", [])):
            target = urldefrag(str(item.get("href", "")))[0]
            if target and _same_origin(target, origin):
                links.append(CandidateLink(index=index, text=str(item.get("text", ""))[:180], href=target))

        # Ask for one navigation at a time. Every proposed action is checked before queueing.
        for _ in range(min(len(links), 80)):
            try:
                action = active_planner.choose(observation["url"], observation["title"], links, visited | (queued - visited))
                decision = {"page": observation["url"], "action": action.action, "link_index": action.link_index, "reason": action.reason}
                if action.action == "stop":
                    decisions.append({**decision, "policy": "allowed_stop"})
                    break
                selected = policy.authorize(action, links, visited, queued, depth, len(pages))
                if selected is None:
                    break
                queued.add(selected.href)
                if selected.href not in visited:
                    queue.append((selected.href, depth + 1))
                decisions.append({**decision, "target": selected.href, "policy": "allowed"})
            except (ValueError, RuntimeError) as exc:
                decisions.append({"page": observation["url"], "policy": "rejected", "reason": str(exc)[:300]})
                break
            if isinstance(active_planner, RuleBasedPlanner):
                continue
        page_record["links_considered"] = len(links)
    return {"start_url": start_url, "pages_visited": len(pages), "page_budget": max_pages, "pages": pages, "findings": list(findings.values()), "visited_urls": sorted(visited), "decisions": decisions}
