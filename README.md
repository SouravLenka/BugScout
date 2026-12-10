# BugScout

**Autonomous AI-Powered Software Testing Agent**

> Find Bugs Before Your Users Do.

BugScout is designed to act as an autonomous QA engineer for locally running web applications. A developer selects a local project directory; BugScout analyzes the project, proposes a startup command for approval, launches the application in a controlled local test session, and explores it through browser automation. Its long-term goal is to combine deterministic browser checks, source-aware exploration, and AI reasoning to discover defects and produce reproducible, evidence-backed reports.

## Project status

**Current milestone: Architecture and Phase 1 foundation**

The repository is being organized around a modular Python testing engine, a browser-control layer, project analysis, safety controls, finding validation, and reporting. The first implementation milestone is intentionally non-agentic: prove that BugScout can inspect a local project, launch it with explicit developer approval, open it in Chromium, and collect reliable observations before introducing an LLM.

See:
- [System architecture](docs/architecture.md)
- [Development roadmap](docs/roadmap.md)
- [Safety model](docs/safety-model.md)
- [Architecture decisions](docs/decisions/0001-initial-architecture.md)

## Intended workflow

1. **Select project** — developer chooses a local project directory.
2. **Analyze project** — inspect project metadata, framework indicators, entry points, routes and dependencies without ingesting the entire codebase into an LLM.
3. **Prepare environment** — identify a likely startup command and show it to the developer for approval.
4. **Launch locally** — start the app as a managed process and wait for its local URL to respond.
5. **Observe in browser** — use Playwright to inspect the DOM/accessibility structure, page state, screenshots, console messages and network failures.
6. **Explore intelligently** — in later phases, an agent will select actions using an Observe → Analyze → Plan → Act → Verify loop.
7. **Validate and report** — verify candidate issues, deduplicate findings, attach evidence and produce actionable reports.

## Initial technical direction

| Area | Initial choice |
|---|---|
| Core engine | Python 3.11+ |
| Browser automation | Playwright for Python |
| Initial browser | Chromium |
| Local application startup | Explicitly approved subprocess |
| Project inspection | Filesystem/configuration analysis; AST or syntax-aware parsing later |
| Agent orchestration | Small custom observe–reason–act loop initially |
| LLM | Local-first option under evaluation; no model is required for Phase 1 |
| API/dashboard | Deferred until the core engine is proven |
| Findings and session storage | Structured JSON initially; SQLite when session persistence is introduced |
| Reports | JSON and Markdown initially; HTML later |

These are architecture starting points, not claims that every component is implemented.

## Safety principles

- Never execute a project's startup command without showing the exact command and receiving developer approval.
- Treat the selected project and its scripts as untrusted input.
- Start with local test applications; do not target production systems or production data.
- Do not automatically install dependencies, edit source files, submit sensitive forms, or perform destructive actions.
- Keep browser actions bounded by time, step, navigation and resource budgets.
- Do not expose environment files, credentials, tokens or other secrets in model context or reports.
- Clearly distinguish observed evidence from AI-generated hypotheses.

## Phase 1 scope

- Select and validate a local project folder.
- Inspect basic project metadata and identify likely startup instructions.
- Require approval before launching the project.
- Start the application and wait for a local health response.
- Open Chromium through Playwright.
- Capture an initial page snapshot and screenshot.
- Collect JavaScript console errors, uncaught page errors and failed network requests.
- Save the session evidence locally.

Phase 1 does **not** include autonomous AI exploration, automated form submission, source-code modification, dependency installation, or production testing.

## Repository layout

See the architecture document for the complete proposed layout and module responsibilities. The repository will be populated incrementally; directories are introduced as their corresponding milestone is implemented.

## Development

Implementation instructions will be added with the Phase 1 code. For now, the architecture and roadmap documents define the intended boundaries and development order.

## License

License to be selected before public distribution.
