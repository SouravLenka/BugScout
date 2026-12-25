# BugScout Development Roadmap

## Phase 1 — The Hands: Local Launch and Browser Inspection

**Status:** Implemented and exercised by the Windows/Linux CI matrix, including a real Chromium smoke test. Reliability fixes and a report-scoring benchmark harness are included on the Phase 1 work branch; CI results are still required for branch acceptance.

- [x] Bounded project metadata scanning and conservative startup proposals.
- [x] Exact-command approval gate in the CLI.
- [x] Managed process launch, output capture, readiness polling and cleanup.
- [x] Loopback-only URL validation.
- [x] Playwright Chromium initial navigation and read-only observation.
- [x] Screenshot, page structure and browser telemetry JSON evidence.
- [x] Unit test coverage for approval and local-target policy.
- [x] CI workflow for pytest and Ruff.
- [x] Run the suite on Windows and Linux and resolve platform-specific issues.
- [x] Add an intentionally buggy local fixture and static-project launch proposal.
- [x] Add an end-to-end browser smoke test that runs with installed Chromium.
- [x] Queue every eligible observed same-origin link deterministically, subject to budgets.
- [x] Record depth limits and continue the remaining queued pages.
- [x] Record failed page navigations and continue the remaining queue.
- [x] Use stable evidence-specific finding identities and normalize page whitespace in memory fingerprints.
- [x] Add a controlled report benchmark with explicit expected defects and clean-page controls.
- [ ] Further harden process-tree cleanup and readiness diagnostics on Windows.

**Acceptance:** a supported fixture launches only after approval, becomes ready, is inspected locally, produces evidence, is stopped even when inspection fails, and can be scored against a case file without claiming unmeasured accuracy.

## Phase 2 — The Brain: Constrained Autonomous Exploration

**Status:** Bounded same-origin exploration and local Ollama planning implemented. Phase 2 developer experience updates now add environment checks, page progress, and richer report summaries; broader interactive actions remain in Phase 7.

- [x] CLI checks for Python, Playwright, Chromium, and local Ollama/model availability.
- [x] Per-page terminal progress and explicit session completion details.
- [x] HTML and Markdown project/session summaries, severity/category counts and affected URLs.
- [x] Show evidence-backed reproduction sequences and recommendations when findings supply them.
- [x] Typed page observations and bounded same-origin link exploration (rule-based first planner).
- [x] Typed model decision and browser action contracts.
- [x] Local Ollama planner adapter with strict JSON output.
- [ ] Allowlisted actions: inspect, click safe internal link, open menu, select non-destructive control, scroll.
- [ ] Configurable local model adapter and structured planner output.
- [ ] Observe → Analyze → Plan → Act → Verify loop for interactive actions.
- [x] Deterministic policy validates every navigation against observed links, exact origin, depth and page budgets.
- [x] Explicit planner-decision and exploration-time budgets with stop reasons.
- [ ] Robust model retry and fallback policy.
- [x] Browser distinguishes policy-blocked external requests from genuine failed requests.
- [x] Every accepted navigation is followed by a fresh page observation.
- [ ] Interactive menu, safe control and scroll action adapters.
- [x] Local model output is treated as untrusted; external redirects from local planner endpoint are blocked.

**Acceptance:** the planner can choose only permitted actions, invalid plans are rejected, and the agent stops safely when uncertain or out of budget.

## Phase 3 — Memory and Controlled Exploration

**Status:** Initial per-run state memory and deduplication implemented; risk-aware pause gates remain.

- [x] Page-state fingerprints based on normalized visible content and observed controls.
- [x] Per-run visited URLs, explored element keys and action history.
- [x] Duplicate-state detection and loop prevention.
- [x] Navigation depth limits.
- [ ] Synthetic form values with submission disabled by default.
- [ ] Pause on authentication, external navigation and risky actions.
- [ ] Persist and resume sessions across separate runs with explicit user control.
- [x] Redact query values and fragments from persisted memory URLs.

**Acceptance:** equivalent states are not repeatedly explored, the run has an auditable action history, and authentication or risky operations cannot be crossed without an explicit safe pause/approval design.

## Phase 4 — Source-Aware Project Understanding

**Status:** Source-map extraction and route correlation hardened; broader adapters and import-graph analysis remain.

- [x] Bounded source inspection with file-count and byte limits.
- [x] Extract route hints from React Router-style declarations, route config, Flask/FastAPI decorators and Django URL declarations.
- [x] Infer Next.js App Router and Pages Router routes from file paths.
- [x] Extract HTML form actions, methods and field metadata without retaining entered values.
- [x] Extract relative API endpoint paths from common fetch/axios/requests patterns.
- [x] Extract component name hints from JSX/TSX/Vue/Svelte source.
- [x] Correlate observed browser URLs with static and dynamic source routes.
- [x] Include source map and browser-to-source references in JSON and Markdown reports.
- [x] Keep source snippets and literal values out of the project manifest and report.
- [x] Add Laravel route extraction and Angular-style route-config path hints; recognize common dynamic route parameter syntaxes.
- [ ] Improve component-to-route dependency mapping and import graph resolution.
- [x] Add secret-canary tests and exclude sensitive/credential-named source files from source-map extraction.
- [x] Bound form metadata values and reject malformed or non-local route candidates.
- [ ] Add fixture repositories for React, Next.js, Vue, Flask and Django.

**Acceptance:** project analysis produces a bounded source map without executing project code or retaining source snippets/secrets, and browser pages can be linked to likely route definitions with file and line references.

## Phase 5 — Finding Validation and Reporting

**Status:** Initial normalized finding pipeline and sanitized multi-format reporting implemented; reproduction-based confirmation and richer evidence capture remain.

- [x] Normalized finding schema, severity and confidence.
- [x] Deterministic console, network, broken-link (via inspected HTTP responses) and layout checks.
- [x] Candidate structure validation, duplicate grouping and stable finding IDs.
- [x] JSON and Markdown reports with evidence-backed observations.
- [x] Standalone HTML report with finding details and screenshot links.
- [x] Redact credentials, bearer tokens, URL query values and fragments from persisted report evidence.
- [ ] Full reproduction sequences and explicit reproduction status after safe replay.
- [ ] Evidence attachments and finding-to-evidence links for DOM elements and source locations.

**Acceptance:** every reported item has a normalized schema, local URL, bounded evidence, stable identity and an explicit unverified status; duplicates are grouped and persisted evidence is sanitized.

## Phase 6 — Release Readiness and Advanced QA

**Status:** First-release QA coverage implemented; advanced authenticated, visual and multi-engine testing remains out of scope for the first release.

- [x] Accessibility heuristics for unnamed buttons/links, missing image alternatives, unlabeled form controls, duplicate IDs and heading hierarchy.
- [x] Responsive overflow checks at desktop, tablet and mobile viewport sizes.
- [x] Basic navigation timing and resource-transfer observations.
- [x] Attach element selectors, page screenshots and source file/line hints to finding evidence where available.
- [x] Sanitize browser observation JSON before persistence.
- [x] Add a real Chromium browser smoke test against an intentionally defective local fixture.
- [x] Run browser integration and unit tests on Linux and Windows CI.
- [ ] Add axe-core integration for a broader WCAG rule set.
- [ ] Add visual regression baselines and image-diff triage.
- [ ] Add stable performance budgets and repeat-run variance reporting.
- [ ] Add Firefox and WebKit test coverage.
- [ ] Add authorized test-account workflows and synthetic form values with submission disabled by default.
- [ ] Add safe reproduction/replay sequences and generated Playwright tests for validated findings.
- [ ] Add a benchmark suite with seeded defects and measured recall/false-positive rates.

**First-release acceptance:** a developer-approved local app can be inspected with bounded Chromium navigation, receive deterministic runtime/accessibility/responsive observations, and produce sanitized JSON/Markdown/HTML reports with screenshot and source references. CI exercises the browser path on Windows and Linux.

**Release boundary:** BugScout does not claim comprehensive WCAG conformance, visual regression coverage, authenticated workflow testing, or confirmed reproduction of every finding. Those remain explicit follow-on milestones.

## Phase 7 — Safe Interactive Testing

**Status:** Safe disclosure and ARIA tab interaction is implemented behind explicit `--interactive` opt-in. Generic and consequential controls remain unavailable.

The approved architecture and implementation boundary are documented in [Phase 3 Safe Interaction Design](designs/phase3-safe-interactions.md).

- [x] Discover visible links, buttons, form fields and control metadata from the DOM.
- [x] Build a bounded, deduplicated interaction inventory with selectors and accessible labels where available.
- [x] Classify controls as navigation candidates, approval required, blocked, or observe only.
- [x] Keep destructive and externally consequential label patterns blocked.
- [x] Add deterministic unit tests for classification and inventory bounds.
- [x] Add a policy-authorized disclosure/tab interaction adapter with fresh observation after each action.
- [x] Keep the startup approval gate and block interaction at detected authentication boundaries.
- [ ] Add synthetic form values with submission disabled by default.
- [x] Extend memory and reports with interaction decisions and outcome events.
- [ ] Add deterministic and local Ollama action planning with strict typed contracts and fallback.
- [x] Add a local browser safety regression test for disclosure interaction and blocked POST requests.

**Phase 3 boundary:** only well-classified disclosure and ARIA tab controls can be activated. No field entry, form submission, generic clicking, authentication, upload, download or remote navigation is performed.

## Local Ollama explanations (master prompt Phase 4)

**Status:** Implementation in review on `feature/phase4-local-ollama`.

- [x] Keep model use optional and local to loopback Ollama.
- [x] Validate a strict six-field explanation contract and bound each field.
- [x] Keep model prose separate from deterministic evidence, severity and status.
- [x] Preserve deterministic findings when a model request fails or returns invalid output.
- [x] Add report rendering and tests for output escaping and fallback behavior.

## Architecture cleanup (master prompt Phase 5)

**Status:** Complete; shared local Ollama transport was reviewed and merged.

- [x] Consolidate chat, model-list, local endpoint, redirect and timeout handling in one client.
- [x] Keep planner and explanation contracts separate from HTTP transport.
- [x] Review remaining modules for duplicated responsibilities and improve only where measurable.
- [x] Run the complete unit and browser integration suites on supported CI platforms.

## Final validation (master prompt Phase 6)

**Status:** End-to-end demo validation completed; release limitations are documented in [Phase 6 Release Validation](release-validation.md).

- [x] Inspect the designated demo project without executing it.
- [x] Show and receive typed approval for its exact local startup command.
- [x] Run bounded Chromium exploration and generate JSON, Markdown, and HTML evidence.
- [x] Verify seeded accessibility, resource, responsive, and SPA not-found signals.
- [x] Verify external requests remain blocked and the managed app process is cleaned up.
- [x] Run unit, browser integration, Ruff, and the Windows/Linux CI matrix on the final Phase 6 commit.
- [ ] Validate live Ollama serving on a machine with a local model installed.
