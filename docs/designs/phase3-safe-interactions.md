# Phase 3 Design: Safe Interactive Testing

**Status: approved and implemented in Phase 3.**

## Goal

Allow BugScout to test a small set of clearly non-destructive page-state controls while keeping navigation, action authorization, browser execution, and evidence collection deterministic. Forms and consequential controls remain unavailable for autonomous action.

## Current implementation

- `interaction.py` builds a bounded inventory and classifies controls as `navigation_candidate`, `approval_required`, `blocked`, or `observe_only`. It does not execute controls.
- `BrowserController.inspect()` opens a short-lived Chromium browser, captures a page, and closes the browser. The inspection route handler enforces the exact loopback origin but currently permits all HTTP methods to that origin.
- `ActionPolicy` authorizes observed same-origin link navigation and page/depth budgets. It has no interaction authorization contract.
- `ExplorationMemory` records page fingerprints and navigation history, not UI control transitions.
- The snapshot contains selectors and some accessible names, but it does not consistently capture form ownership, explicit button type, expanded/selected state, and controlled-region relationships needed to prove a control is safe.

## Proposed control classes

| Class | Initial behavior |
|---|---|
| `navigation_candidate` | Queue only observed same-origin links under existing URL and page policies. Do not use a control click as a navigation shortcut. |
| `safe_interaction_candidate` | Eligible only for explicitly enabled disclosure toggles and ARIA tabs whose target relationship and current state were observed. |
| `approval_required` | Record and skip. Session opt-in does not authorize generic state-changing controls. |
| `observe_only` | Record metadata without an action. This includes form fields and controls whose semantics cannot be established. |
| `blocked` | Never execute. Includes submit controls, file controls, external links, authentication controls, and destructive or consequential actions. |

Classification is conservative. Unknown or incomplete metadata maps to `observe_only` or `blocked`, never to a safe candidate.

## Session opt-in

Add an explicit `--interactive` flag. Without it, the run remains inspection and observed-link navigation only. With it, BugScout may execute only `safe_interaction_candidate` disclosure and tab actions. It does not enable generic button activation, field entry, form submission, upload, download, authentication, or any `approval_required` action. No per-action prompt is needed for this deliberately narrow allowlist; consequential controls stay disabled.

The CLI must repeat the mode and action limits before startup approval. The typed startup approval remains required and covers the exact startup command and target URL.

## Action contract and policy flow

Introduce typed actions such as `toggle_disclosure(element_id)` and `select_tab(element_id)`. Planner output may propose only an action type and a current observation element ID; it cannot provide a selector, URL, script, or arbitrary value.

For every proposed action:

1. Build a fresh, bounded DOM snapshot and inventory.
2. Resolve the element ID against that inventory and reclassify the current attributes.
3. Require `--interactive`, an allowed action/class pair, a unique selector, a visible and enabled element, and no form owner.
4. For a disclosure, require an observed `aria-expanded` state and a valid `aria-controls` target. For a tab, require `role=tab`, an observed `aria-selected` state, and a valid controlled panel.
5. Enforce exact origin, action budget, per-element repeat limit, and total interaction limit.
6. Record the proposal and deterministic policy decision before execution.
7. Execute one action, then take a fresh observation and compare state fingerprints.
8. Record success, no-change, timeout, stale-target, or blocked-request evidence. Stop the current interaction loop on ambiguity or policy rejection; continue unrelated queued pages when budgets allow.

Selectors remain internal to the browser adapter. Before execution, the adapter must verify that the locator resolves exactly once. A missing or changed target is stale and is not retried against a different element.

## Browser and network guardrails

- Keep the exact loopback origin check on every request and redirect.
- Permit only same-origin `GET` requests during interaction runs. Abort all non-GET requests before they reach the application, and record the blocked method and sanitized URL.
- Continue to block external origins and disable downloads. Never invoke file chooser, upload, submit, or arbitrary dialog actions.
- Use a persistent `BrowserSession` for one run so each action uses the page that was freshly observed. Keep Playwright objects inside the browser package.
- Treat an attempted external navigation or non-GET request as blocked evidence; do not count it as a failed application request.
- Restrict observation fields to labels, roles, types, state flags, and relationship identifiers. Do not read field values or clipboard contents.

HTTP method filtering is defense in depth, not proof that an arbitrary GET endpoint is free of side effects. The safe action allowlist therefore excludes controls that trigger application operations even when they appear to use GET.

## Authentication and consequential-action boundaries

Detect password fields and common sign-in, account, payment, publishing, destructive, and messaging labels. Mark the page as an authentication or consequential-action boundary and skip interactive actions on it. Do not infer credentials, request real credentials, or attempt to cross that boundary. Future test-account support needs its own design and approval.

## Memory, evidence, and reports

Record an interaction event with a stable element key, action type, sanitized page URL, policy result, timestamp relative to the run, before/after fingerprints, state-change result, and any blocked request details. Never persist typed values, cookies, headers, or URL query values.

Reports should distinguish `proposed`, `allowed`, `blocked`, `executed`, `state_changed`, and `no_change`. A successful click is not a verified defect or proof that an intended feature works. Attach screenshots and a bounded action sequence when available.

## Failure recovery and limits

- Keep existing page, depth, action, and time limits.
- Add a configurable interaction ceiling and at most one attempt per element by default.
- Use a short action timeout. Do not repeat a timed-out or stale action automatically.
- A browser exception records the current action outcome and permits cleanup in `finally`.
- Non-GET and external requests are blocked and logged separately from genuine failed requests.
- Stop interacting on auth detection, ambiguous classification, unexpected navigation, or inability to verify the target state.

## Test plan

- Unit-test every class boundary, especially unknown controls, form-owned buttons, submit/file controls, auth labels, external links, and missing ARIA relationships.
- Unit-test action contracts, stale/unknown element IDs, repeat limits, and page/action/time/interaction budgets.
- Add a local synthetic browser fixture with an expandable disclosure and tab plus buttons labeled for destructive, submit, authentication, and external actions.
- Assert only the disclosure/tab state changes occur with `--interactive`; assert no action occurs without the flag.
- Add a local request recorder and verify POST/PUT/PATCH/DELETE are aborted before the server receives them.
- Verify external navigation, downloads, file choosers, and form submissions stay blocked; verify unrelated safe pages remain explorable.
- Verify each permitted action produces a fresh observation and sanitized event evidence.
- Run the full unit, Chromium integration, and Ruff checks on Windows and Linux CI.

## Acceptance boundary

The first implementation may activate only well-classified disclosure toggles and ARIA tabs behind `--interactive`. It must preserve all current navigation and startup protections. No form entry or submission, generic clicking, authentication, destructive action, upload, download, or remote navigation is part of this design.

## Implemented behavior

- `BrowserSession` keeps one Chromium context open for an interactive exploration and filters requests to exact-origin GET only.
- `--interactive` enables only observed disclosure and ARIA tab candidates. `--max-interactions` bounds attempts from 0 to 20; each element is attempted at most once per page.
- Each action is authorized from the current inventory, revalidated in the live DOM, executed, then followed by a fresh observation.
- JSON and Markdown reports record interaction counts and outcomes, plus blocked request details. Default runs remain read-only with respect to UI controls.
- Local Chromium integration verifies a disclosure click can reveal content while a POST triggered by that click is stopped before reaching the local server.
