# BugScout Development Roadmap

## Phase 1 — The Hands: Local Launch and Browser Inspection

**Status:** Core foundation implemented; local execution tests and cross-platform validation still required.

- [x] Bounded project metadata scanning and conservative startup proposals.
- [x] Exact-command approval gate in the CLI.
- [x] Managed process launch, output capture, readiness polling and cleanup.
- [x] Loopback-only URL validation.
- [x] Playwright Chromium initial navigation and read-only observation.
- [x] Screenshot, page structure and browser telemetry JSON evidence.
- [x] Unit test coverage for approval and local-target policy.
- [x] CI workflow for pytest and Ruff.
- [ ] Run the suite on Windows and Linux and resolve platform-specific issues.
- [ ] Add an intentionally buggy local fixture and end-to-end smoke test.
- [ ] Improve process-tree cleanup and readiness diagnostics on Windows.

**Acceptance:** a supported fixture launches only after approval, becomes ready, is inspected locally, produces evidence, and is stopped even when inspection fails.

## Phase 2 — The Brain: Constrained Autonomous Exploration

- [ ] Typed observation, action and decision contracts.
- [ ] Allowlisted actions: inspect, click safe internal link, open menu, select non-destructive control, scroll.
- [ ] Configurable local model adapter and structured planner output.
- [ ] Observe → Analyze → Plan → Act → Verify loop.
- [ ] Policy checks before every action; strict step and time budgets.
- [ ] Every action followed by a fresh observation.

**Acceptance:** the planner can choose only permitted actions, invalid plans are rejected, and the agent stops safely when uncertain or out of budget.

## Phase 3 — Memory and Controlled Exploration

- [ ] URL and page-state fingerprints.
- [ ] Visited pages, explored elements and action history.
- [ ] Loop prevention, deduplication and navigation depth limits.
- [ ] Synthetic form values with submission disabled by default.
- [ ] Pause on authentication, external navigation and risky actions.

## Phase 4 — Source-Aware Project Understanding

- [ ] Framework adapters for route and component hints.
- [ ] Form, API endpoint and navigation map extraction.
- [ ] Source-to-browser page correlation.
- [ ] Secret exclusion and redaction tests.

## Phase 5 — Finding Validation and Reporting

- [ ] Normalized finding schema, severity and confidence.
- [ ] Deterministic console, network, broken-link and layout checks.
- [ ] Candidate validation and duplicate grouping.
- [ ] JSON and Markdown reports with reproduction steps.
- [ ] Evidence attachments and finding-to-evidence links.

## Phase 6 — Advanced QA

- [ ] Accessibility scans with axe-core.
- [ ] Responsive viewport checks and visual regression.
- [ ] Performance audits.
- [ ] Additional browser engines.
- [ ] Authorized test-account workflows.
- [ ] Playwright test generation for validated findings.
- [ ] Benchmark suite with seeded defects and measurable recall/false-positive rates.

Features advance only when the previous milestone has repeatable tests and measurable reliability.
