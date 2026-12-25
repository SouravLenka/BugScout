"""Bounded exploration orchestrated through planner, policy and run memory."""
from __future__ import annotations

import time
from collections import deque
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from bugscout.agent.contracts import AgentAction, CandidateLink, InteractionAction
from bugscout.agent.memory import ExplorationMemory
from bugscout.agent.planner import RuleBasedPlanner
from bugscout.agent.policy import ActionPolicy
from bugscout.browser import BrowserController
from bugscout.browser import BrowserSession
from bugscout.detectors import detect_findings


def _same_origin(candidate: str, origin: tuple[str, str, int]) -> bool:
    parsed = urlparse(candidate)
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return False
    return (parsed.scheme, parsed.hostname or "", port) == origin


def _canonical_url(value: str) -> str:
    """Drop fragments and give an origin-only URL its explicit root path."""
    parsed = urlparse(value)
    return parsed._replace(path=parsed.path or "/", fragment="").geturl()


def explore_local_site(
    start_url: str,
    output_dir: str | Path,
    max_pages: int = 5,
    planner=None,
    max_actions: int = 20,
    max_seconds: float = 120.0,
    on_page: Callable[[dict], None] | None = None,
    interactive: bool = False,
    max_interactions: int = 10,
) -> dict:
    """Explore observed same-origin links with URL/state deduplication and bounded history."""
    if not 1 <= max_pages <= 10:
        raise ValueError("max_pages must be between 1 and 10.")
    if not 1 <= max_actions <= 100:
        raise ValueError("max_actions must be between 1 and 100.")
    if not 1 <= max_seconds <= 900:
        raise ValueError("max_seconds must be between 1 and 900.")
    if not 0 <= max_interactions <= 20:
        raise ValueError("max_interactions must be between 0 and 20.")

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
    start_url = _canonical_url(start_url)
    if interactive:
        return _explore_interactive(
            start_url, output_dir, origin, max_pages, max_actions, max_seconds,
            max_interactions, planner, on_page,
        )
    policy = ActionPolicy(origin, max_pages=max_pages, max_depth=3)
    active_planner = planner or RuleBasedPlanner()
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
            target = _canonical_url(str(item.get("href", ""))) if item.get("href") else ""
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


def _explore_interactive(start_url, output_dir, origin, max_pages, max_actions,
                         max_seconds, max_interactions, planner, on_page) -> dict:
    """Explore pages in one browser context and perform policy-approved controls."""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    active_planner = planner or RuleBasedPlanner()
    policy = ActionPolicy(origin, max_pages=max_pages, max_depth=3)
    queue = deque([(start_url, 0)])
    queued = {start_url}
    visited: set[str] = set()
    pages: list[dict] = []
    findings: dict[str, dict] = {}
    decisions: list[dict] = []
    events: list[dict] = []
    memory = ExplorationMemory()
    started = time.monotonic()
    stop_reason = "queue_exhausted"
    interactions_used = 0
    navigation_failures = 0

    with BrowserSession(start_url) as session:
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
            index = len(pages) + 1
            page_dir = root / f"page-{index:02d}"
            try:
                observation = session.inspect(url, page_dir)
            except Exception as exc:
                navigation_failures += 1
                message = str(exc).strip() or type(exc).__name__
                observation = {"url": url, "title": "", "http_status": None,
                    "navigation_error": message[:500], "page": {"text": "", "links": [], "buttons": [], "images": []},
                    "console_errors": [], "page_errors": [], "failed_requests": [], "screenshot": ""}
            state = memory.record_page(observation)
            page_findings = detect_findings(observation)
            for finding in page_findings:
                findings.setdefault(finding["id"], finding)
            record = {"url": observation["url"], "title": observation["title"], "depth": depth,
                "state_fingerprint": state["fingerprint"], "duplicate_state": state["duplicate_state"],
                "screenshot": f"page-{index:02d}/{observation.get('screenshot', '')}",
                "observation": observation, "finding_ids": [f["id"] for f in page_findings],
                "navigation_failed": bool(observation.get("navigation_error"))}
            pages.append(record)

            attempted: set[str] = set()
            if not observation.get("authentication_boundary") and not record["navigation_failed"]:
                while True:
                    candidate = next((x for x in observation.get("interaction_inventory", [])
                                      if x.get("risk") == "safe_interaction_candidate"
                                      and x.get("element_id") not in attempted), None)
                    if candidate is None:
                        break
                    if interactions_used >= max_interactions:
                        stop_reason = "interaction_budget_exhausted"
                        break
                    if time.monotonic() - started >= max_seconds:
                        stop_reason = "time_budget_exhausted"
                        break
                    action = InteractionAction(candidate["interaction_kind"], candidate["element_id"],
                                               "Activate observed safe control")
                    event = {"page": observation["url"], "element_id": action.element_id,
                             "action": action.action, "label": candidate.get("label", ""), "status": "proposed"}
                    try:
                        element = policy.authorize_interaction(action, observation["interaction_inventory"],
                            attempted, interactions_used, max_interactions, False)
                    except ValueError as exc:
                        event.update(status="blocked", reason=str(exc)[:200])
                        events.append(event)
                        continue
                    attempted.add(action.element_id)
                    memory.record_action({**event, "status": "allowed"})
                    result = session.execute(action, element)
                    interactions_used += 1
                    event.update(status="executed" if result.get("executed") else "failed",
                                 blocked_non_get_requests=result.get("blocked_non_get_requests", []),
                                 blocked_external_requests=result.get("blocked_external_requests", []))
                    if result.get("error"):
                        event["reason"] = result["error"][:200]
                    try:
                        observation = session.observe(page_dir, filename=f"interaction-{interactions_used:02d}.png",
                                                      capture_responsive=False)
                        event["state_changed"] = memory.fingerprint(observation) != record["state_fingerprint"]
                        for finding in detect_findings(observation):
                            findings.setdefault(finding["id"], finding)
                        record["observation"] = observation
                        record["state_fingerprint"] = memory.fingerprint(observation)
                        memory.state_fingerprints.add(record["state_fingerprint"])
                        record["finding_ids"] = sorted(set(record["finding_ids"]) | {
                            finding["id"] for finding in detect_findings(observation)
                        })
                        event["status"] = ("state_changed" if event["status"] == "executed" and event["state_changed"]
                                            else "no_change" if event["status"] == "executed" else event["status"])
                    except Exception as exc:
                        event["status"] = "failed"
                        event["reason"] = (str(exc) or type(exc).__name__)[:200]
                    events.append(event)
                    memory.record_action(event)
                if stop_reason in {"interaction_budget_exhausted", "time_budget_exhausted"}:
                    break

            if on_page is not None:
                on_page(record)
            links = []
            for i, item in enumerate(record["observation"].get("page", {}).get("links", [])[:150]):
                target = _canonical_url(str(item.get("href", ""))) if item.get("href") else ""
                if target and _same_origin(target, origin) and target not in {x.href for x in links}:
                    links.append(CandidateLink(i, str(item.get("text", ""))[:180], target))
            if depth >= policy.max_depth:
                continue
            try:
                planned = active_planner.choose(record["url"], record["title"], links, visited | (queued - visited))
                preferred = policy.authorize(planned, links, visited, queued, depth, len(pages)) if planned.action != "stop" else None
            except (ValueError, RuntimeError):
                preferred = None
            ordered = ([preferred] if preferred else []) + [x for x in links if preferred is None or x.href != preferred.href]
            for link in ordered:
                if len(pages) + len(queued - visited) >= max_pages:
                    break
                if link.href in queued or link.href in visited:
                    continue
                queued.add(link.href)
                queue.append((link.href, depth + 1))
                decisions.append({"page": record["url"], "action": "navigate_link", "target": link.href,
                                  "policy": "allowed", "reason": "Observed same-origin link queued."})

    memory_path = memory.save(root / "memory.json")
    if len(pages) >= max_pages and queue:
        stop_reason = "page_budget_exhausted"
    return {"start_url": start_url, "pages_visited": len(pages),
        "successful_pages": len(pages) - navigation_failures, "navigation_failures": navigation_failures,
        "page_budget": max_pages, "action_count": len(decisions), "action_budget": max_actions,
        "elapsed_seconds": round(time.monotonic() - started, 3), "time_budget_seconds": max_seconds,
        "stop_reason": stop_reason, "memory_file": str(memory_path), "memory": memory.to_dict(),
        "pages": pages, "findings": list(findings.values()), "visited_urls": sorted(visited),
        "decisions": decisions, "interactive": True, "interaction_budget": max_interactions,
        "interaction_events": events, "elements_tested": len(events),
        "successful_interactions": sum(x["status"] in {"state_changed", "no_change"} for x in events),
        "failed_interactions": sum(x["status"] == "failed" for x in events),
        "blocked_interactions": sum(x["status"] == "blocked" for x in events)}
