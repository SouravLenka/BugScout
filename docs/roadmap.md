# BugScout Development Roadmap

## Phase 1 — The Hands: Local Launch and Browser Inspection

**Goal:** Prove that BugScout can safely start and inspect a developer-selected local web application.

**Progress:** The metadata-only Project Analyzer and CLI foundation are implemented. Local process management, readiness checks, Playwright inspection and evidence output remain outstanding.

Deliverables:
- [x] Bounded project metadata scanning, framework/language detection and conservative startup proposals (`project_analyzer`).
- [ ] Local project folder selection and path validation.
- Startup command proposal with explicit approval.
- Managed process launch, logs, readiness polling and cleanup.
- Playwright Chromium launch and initial navigation.
- Initial page snapshot, screenshot, visible links/buttons.
- Console errors, uncaught page exceptions and failed-request collection.
- Local JSON evidence output.

Acceptance criteria:
- A supported sample project can be selected and identified.
- The exact startup command is displayed before execution.
- No startup command runs without explicit approval.
- A ready local app is opened in Chromium.
- Snapshot, screenshot and telemetry files are written.
- Process cleanup works after normal completion and handled failures.

Out of scope: LLM reasoning, autonomous clicks, automatic dependency installation, form submission, source edits, production URLs.

## Phase 2 — The Brain: First Autonomous Agent Loop

**Goal:** Add a local or configurable LLM that can choose the next safe browser action.

Deliverables:
- Model adapter and structured response schema.
- Small allowlisted browser tool registry.
- Observe–Analyze–Plan–Act–Verify loop.
- One-page exploration with a strict action budget.
- Reasoning trace that records action intent and verification outcome.

Acceptance criteria:
- The model selects from allowed tools only.
- Invalid tool arguments are rejected before execution.
- Every action is followed by a fresh observation.
- The agent can stop when it has no safe or useful next action.

## Phase 3 — Memory and Controlled Exploration

**Goal:** Explore multiple pages and UI states without repeatedly taking the same actions.

Deliverables:
- URL and page-state fingerprints.
- Visited-page and explored-element tracking.
- Loop and duplicate-action detection.
- Maximum steps, time, depth and page budgets.
- Safe form exploration using synthetic values only.
- Pause/approval for authentication, external navigation and risky actions.

Acceptance criteria:
- Repeated states are detected and not explored indefinitely.
- Session budgets always terminate exploration.
- Risky actions are blocked or require explicit approval.

## Phase 4 — Source-Aware Project Understanding

**Goal:** Use source metadata to guide exploration without sending the whole repository to the model.

Deliverables:
- Framework-specific project adapters.
- Route, form, link and API endpoint extraction.
- Component and entry-point hints.
- Source map linked to browser-discovered pages.
- Secret and sensitive-file exclusion tests.

Acceptance criteria:
- Project map identifies supported routes and forms on fixture projects.
- Extracted metadata is traceable to source paths.
- Secret-like values are redacted and excluded from model context.

## Phase 5 — Finding Validation and Reporting

**Goal:** Turn raw observations into actionable, reproducible bug reports.

Deliverables:
- Finding schema and severity taxonomy.
- Deterministic checks for broken interactions, console errors and failed requests.
- Candidate validation and deduplication.
- JSON and Markdown reports; HTML report later.
- Evidence capture and reproduction sequence.

Acceptance criteria:
- Every finding links to evidence.
- Duplicate symptoms are grouped.
- Observations and inferred explanations are clearly distinguished.
- Reports contain enough steps to reproduce supported defects.

## Phase 6 — Advanced QA Capabilities

Potential extensions:
- Accessibility scans (axe-core).
- Responsive viewport checks.
- Visual layout and regression comparisons.
- Performance audits (for example, Lighthouse).
- Multiple browser engines.
- Authorized test-account workflows.
- Playwright test generation for validated defects.
- Coverage metrics and a deliberately buggy benchmark application.

These extensions should be prioritized only after the earlier phases have measurable reliability.
