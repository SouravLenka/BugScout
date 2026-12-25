"""Bounded exploration orchestrated through planner, policy and run memory."""
from __future__ import annotations

import time
from collections import deque
from pathlib import Path
from typing import Callable
from urllib.parse import urldefrag, urlparse

from bugscout.agent.contracts import AgentAction, CandidateLink
from bugscout.agent.memory import ExplorationMemory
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


def explore_local_site(
    start_url: str,
    output_dir: str | Path,
    max_pages: int = 5,
    planner=None,
    max_actions: int = 20,
    max_seconds: float = 120.0,
    on_page: Callable[[dict], None] | None = None,
) -> dict:
    """Explore observed same-origin links with URL/state deduplication and bounded history."""
    if not 1 <= max_pages <= 10:
        raise ValueError("max_pages must be between 1 and 10.")
    if not 1 <= max_actions <= 100:
        raise ValueError("max_actions must be between 1 and 100.")
    if not 1 <= max_seconds <= 900:
        raise ValueError("max_seconds must be between 1 and 900.")

    start = urlparse(start_url)
    if start.scheme not in {"http", "https"} or start.hostname not in {
        "127.0.0.1", "localhost", "::1"
    }:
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
    memory = ExplorationMemory()
    started = time.monotonic()
    stop_reason = "queue_exhausted"
    depth_limit_reached = False
    navigation_failures = 0
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)

    while queue and len(pages) < max_pages:
        if time.monotonic() - started >= max_seconds:
            stop_reason = "time_budget_exhausted"
            break
        if len(decisions) >= max_actions:
            stop_reason = "action_budget_exhausted"
            break

        url, depth = queue.popleft()
        if url in visited:
            continue
        visited.add(url)
        page_index = len(pages) + 1
        page_dir = root / f"page-{page_index:02d}"
        try:
            observation = BrowserController().inspect(url, page_dir)
        except Exception as exc:
            navigation_failures += 1
            message = str(exc).strip() or type(exc).__name__
            observation = {
                "url": url,
                "title": "",
                "http_status": None,
                "navigation_error": message[:1000],
                "page": {"text": "", "links": [], "buttons": [], "images": []},
                "console_errors": [],
                "page_errors": [],
                "failed_requests": [],
                "screenshot": "",
            }
            state = memory.record_page(observation)
            failure = {
                "page": url,
                "action": "inspect_page",
                "policy": "navigation_failed",
                "reason": message[:300],
            }
            decisions.append(failure)
            memory.record_action(failure)
            for finding in detect_findings(observation):
                findings.setdefault(finding["id"], finding)
            pages.append({
                "url": url,
                "title": "",
                "depth": depth,
                "state_fingerprint": state["fingerprint"],
                "duplicate_state": state["duplicate_state"],
                "screenshot": "",
                "observation": observation,
                "finding_ids": [item["id"] for item in detect_findings(observation)],
                "navigation_failed": True,
                "navigation_error": message[:1000],
            })
            if on_page is not None:
                on_page(pages[-1])
            continue
        state = memory.record_page(observation)
        page_findings = detect_findings(observation)
        for finding in page_findings:
            findings.setdefault(finding["id"], finding)

        page_record = {
            "url": observation["url"],
            "title": observation["title"],
            "depth": depth,
            "state_fingerprint": state["fingerprint"],
            "duplicate_state": state["duplicate_state"],
            "screenshot": f"page-{page_index:02d}/{observation['screenshot']}",
            "observation": observation,
            "finding_ids": [item["id"] for item in page_findings],
            "navigation_failed": False,
        }
        pages.append(page_record)
        if on_page is not None:
            on_page(page_record)

        # A repeated visual/structural state is recorded as evidence, but not expanded again.
        if state["duplicate_state"]:
            decision = {
                "page": observation["url"],
                "action": "skip_duplicate_state",
                "policy": "allowed",
                "reason": "Equivalent page state already observed in this run.",
            }
            decisions.append(decision)
            memory.record_action(decision)
            continue

        links: list[CandidateLink] = []
        seen_targets: set[str] = set()
        for index, item in enumerate(observation.get("page", {}).get("links", [])[:150]):
            target = urldefrag(str(item.get("href", "")))[0]
            if target and target not in seen_targets and _same_origin(target, origin):
                seen_targets.add(target)
                links.append(CandidateLink(
                    index=index,
                    text=str(item.get("text", ""))[:180],
                    href=target,
                ))
        page_record["links_considered"] = len(links)

        if depth >= policy.max_depth:
            depth_limit_reached = True
            decision = {
                "page": observation["url"],
                "action": "skip_depth_limit",
                "policy": "depth_limit_reached",
                "reason": f"Maximum navigation depth {policy.max_depth} reached.",
            }
            decisions.append(decision)
            memory.record_action(decision)
            continue

        preferred: CandidateLink | None = None
        try:
            planned = active_planner.choose(
                observation["url"],
                observation["title"],
                links,
                visited | (queued - visited),
            )
            if planned.action == "stop":
                recorded = {
                    "page": observation["url"], "action": "stop",
                    "policy": "allowed_stop", "reason": planned.reason,
                }
                decisions.append(recorded)
                memory.record_action(recorded)
                continue
            preferred = policy.authorize(planned, links, visited, queued, depth, len(pages))
        except (ValueError, RuntimeError) as exc:
            rejected = {
                "page": observation["url"],
                "action": "planner_rejected",
                "policy": "rejected",
                "reason": str(exc)[:300],
            }
            decisions.append(rejected)
            memory.record_action(rejected)

        ordered_links = ([preferred] if preferred is not None else []) + [
            link for link in links if preferred is None or link.href != preferred.href
        ]
        for link in ordered_links:
            if time.monotonic() - started >= max_seconds:
                stop_reason = "time_budget_exhausted"
                break
            if len(decisions) >= max_actions:
                stop_reason = "action_budget_exhausted"
                break
            if len(pages) + len(queued - visited) >= max_pages:
                break
            if link.href in visited or link.href in queued:
                continue
            try:
                selected = policy.authorize(
                    AgentAction("navigate_link", link.index, "Queue observed link"),
                    links,
                    visited,
                    queued,
                    depth,
                    len(pages),
                )
            except ValueError as exc:
                rejected = {
                    "page": observation["url"], "target": link.href,
                    "action": "navigate_link", "policy": "rejected",
                    "reason": str(exc)[:300],
                }
                decisions.append(rejected)
                memory.record_action(rejected)
                continue
            if selected is None:
                continue
            queued.add(selected.href)
            queue.append((selected.href, depth + 1))
            recorded = {
                "page": observation["url"], "action": "navigate_link",
                "link_index": selected.index, "target": selected.href,
                "policy": "allowed", "reason": "Observed same-origin link queued for exploration.",
            }
            decisions.append(recorded)
            memory.record_action(recorded)

    if len(pages) >= max_pages and queue:
        stop_reason = "page_budget_exhausted"
    elif stop_reason == "queue_exhausted" and depth_limit_reached:
        stop_reason = "depth_limit_reached"
    elapsed = round(time.monotonic() - started, 3)
    memory_path = memory.save(root / "memory.json")
    return {
        "start_url": start_url,
        "pages_visited": len(pages),
        "successful_pages": len(pages) - navigation_failures,
        "navigation_failures": navigation_failures,
        "page_budget": max_pages,
        "action_count": len(decisions),
        "action_budget": max_actions,
        "elapsed_seconds": elapsed,
        "time_budget_seconds": max_seconds,
        "stop_reason": stop_reason,
        "memory_file": str(memory_path),
        "memory": memory.to_dict(),
        "pages": pages,
        "findings": list(findings.values()),
        "visited_urls": sorted(visited),
        "decisions": decisions,
    }
