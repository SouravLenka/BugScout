# BugScout System Architecture

## 1. Architectural objective

BugScout is a local-first autonomous QA system for web applications. The architecture separates project understanding, environment management, browser observation, action execution, reasoning, issue validation and reporting. This separation is important: browser actions and technical checks should remain deterministic and auditable, while an LLM should be responsible for choosing useful next steps and interpreting ambiguous behaviour.

The system should not send an entire repository to a model. It should extract a compact project map (framework, startup metadata, routes, forms, API references and relevant component hints) and provide only the observations needed for the current decision.

## 2. High-level component view

```mermaid
flowchart TD
    DEV[Developer] --> UI[Local CLI / Desktop Entry]
    UI --> COORD[Session Coordinator]
    COORD --> PA[Project Analyzer]
    PA --> PM[Project Map]
    COORD --> SAFE[Policy & Approval Gate]
    SAFE --> ER[Environment Runner]
    ER --> APP[Local Web Application]
    COORD --> BC[Browser Controller]
    BC <--> APP
    BC --> OBS[Observation Collector]
    OBS --> STATE[Session State & Memory]
    OBS --> DET[Deterministic Detectors]
    PM --> AGENT[Autonomous Explorer]
    STATE --> AGENT
    DET --> FIND[Finding Validator & Deduplicator]
    AGENT <--> BC
    AGENT --> FIND
    FIND --> REPORT[Report Generator]
    REPORT --> DEV
```

The diagram describes the target architecture. Phase 1 implements only the project inspection, approval, process runner, browser controller, basic observations and local evidence output.

## 3. Runtime flow

### A. Project intake and analysis
- Accept a developer-selected local project root.
- Canonicalize and validate the path.
- Exclude generated and dependency directories such as `.git`, `node_modules`, virtual environments, caches and build output.
- Detect supported project metadata and likely framework.
- Identify entry points and candidate start scripts.
- Build a compact project manifest; do not recursively load all source into an LLM.\n- Extract bounded route, form, API-path and component hints from allowlisted source file types.\n- Persist only identifiers, route paths and source file/line references; never persist source snippets or literal values.\n- Correlate observed browser URLs to static/dynamic route patterns where possible.

### B. Environment preparation
- Determine whether required runtimes appear to be installed.
- Propose a startup command based on project metadata.
- Display the exact working directory and command.
- Require explicit developer approval before execution.
- Run the process with captured logs and a bounded startup timeout.
- Poll only an approved local URL for readiness.
- Provide a clear stop/cleanup path.

Dependency installation is not automatic in the initial design. If dependencies are missing, explain the issue and let the developer install them manually.

### C. Browser control and observation
Playwright is the browser automation boundary. The browser controller should expose a narrow set of typed operations rather than arbitrary browser scripting.

Observation should prioritize:
1. Accessibility tree / semantic DOM information.
2. Visible interactive elements and their attributes.
3. Current URL, title and page state.
4. Console errors, uncaught page exceptions and failed requests.
5. Screenshots for visual inspection and evidence.

Screenshots complement structured DOM observations; they should not be the only source of truth.

### D. Autonomous exploration (later phase)
The agent loop is:

`Observe → Analyze → Plan → Act → Verify → Repeat`

- **Observe:** obtain a fresh page snapshot and browser telemetry.
- **Analyze:** summarize state and compare it with the project map and prior visits.
- **Plan:** select one bounded, low-risk next action and state its purpose.
- **Act:** call an allowlisted browser tool.
- **Verify:** inspect the resulting state and check whether the expected transition occurred.
- **Repeat / finish:** update memory, stop on budgets, completion or uncertainty.

The model proposes actions; a deterministic policy layer validates and executes them. The model must not receive unrestricted shell access.

### E. Finding pipeline
Candidate signals come from deterministic detectors and agent observations. A finding should be normalized, checked for duplicates, and validated where possible before it is reported.

Each finding should eventually include:
- Stable finding identifier.
- Title and category.
- Severity and confidence.
- Affected URL and optional selector/component.
- Expected and observed behaviour.
- Reproduction steps.
- Evidence references (screenshot, console, network or accessibility output).
- First-seen and last-seen timestamps.
- Validation status and suggested next step.

An AI explanation is not proof. Reports must preserve the raw evidence behind each claim.

## 4. Logical modules and responsibilities

| Module | Responsibility | Phase |
|---|---|---|
| `project_analyzer` | Scan project metadata, detect framework, extract routes/forms/API/component hints and correlate browser URLs | 1, 4 |
| `environment` | Runtime checks, approved startup, readiness polling and cleanup | 1 |
| `browser` | Playwright lifecycle, navigation and safe interaction primitives | 1–3 |
| `observability` | DOM/page snapshots, console, page errors, network telemetry, screenshots | 1 |
| `agent` | State-aware planner and observe–reason–act loop | 2–3 |
| `policy` | Approval, action allowlist, URL boundaries, budgets and risk checks | 1–3 |
| `detectors` | Functional, runtime, accessibility, visual and performance checks | 1, 5, 6 |
| `findings` | Normalize, validate, deduplicate and score findings | 5 |
| `reporting` | JSON/Markdown/HTML output and evidence links | 1, 5 |
| `storage` | Session state and finding persistence | 1, 3, 5 |
| `api` / `dashboard` | Optional local UI and session management | Later |

## 5. Proposed repository structure

```text
BugScout/
├── docs/
│   ├── architecture.md
│   ├── roadmap.md
│   ├── safety-model.md
│   └── decisions/
│       └── 0001-initial-architecture.md
├── src/
│   └── bugscout/
│       ├── __init__.py
│       ├── cli/
│       ├── config/
│       ├── project_analyzer/
│       ├── environment/
│       ├── browser/
│       ├── observability/
│       ├── policy/
│       ├── agent/
│       ├── detectors/
│       ├── findings/
│       ├── reporting/
│       └── storage/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
│       └── intentionally_buggy_app/
├── examples/
├── reports/                 # generated locally; ignored by Git
├── .github/
│   └── workflows/
├── .gitignore
├── pyproject.toml
├── README.md
└── LICENSE                 # add after license choice
```

This is the target layout, not a requirement to create empty modules immediately. Each package should be added when its implementation begins.

## 6. Key interfaces (proposed)

The first implementation should use small interfaces and typed data contracts. Names may evolve during implementation.

- `ProjectAnalyzer.inspect(root) -> ProjectManifest`
- `EnvironmentRunner.start(manifest, approved_command) -> RunningApplication`
- `EnvironmentRunner.wait_until_ready(app, local_url, timeout) -> ReadinessResult`
- `BrowserController.open(url) -> BrowserSession`
- `BrowserObserver.capture(session) -> PageObservation`
- `TelemetryCollector.collect(session) -> BrowserTelemetry`
- `PolicyEngine.authorize(action, context) -> PolicyDecision`
- `FindingValidator.validate(candidate, evidence) -> ValidationResult`
- `ReportWriter.write(session, findings, output_dir) -> ReportArtifacts`

Use Pydantic models or dataclasses for contracts. Avoid passing raw Playwright objects across unrelated modules.

## 7. State and memory

A testing session should track:
- Project root and sanitized project manifest.
- Application process metadata and local base URL.
- Browser/session identifier.
- Visited URLs and normalized page-state fingerprints.
- Explored interactive elements and attempted actions.
- Candidate findings and evidence references.
- Step count, elapsed time and navigation depth.

A page URL alone is not a sufficient state key. The same URL may represent different states (modal open, tab selected, logged-in state). State fingerprints should combine URL, relevant visible structure and selected state indicators.

## 8. Non-functional requirements

- **Local-first:** source code and browser data remain local by default.
- **Auditable:** commands, approvals, actions and evidence are logged.
- **Bounded:** enforce startup, navigation, action and total-session budgets.
- **Resilient:** browser/process cleanup must run on errors and cancellation.
- **Modular:** deterministic checks must work without an LLM.
- **Extensible:** browser engines, framework adapters and detectors can be added independently.
- **Honest reporting:** separate confirmed observations from hypotheses and recommendations.

## 9. Initial implementation boundary

Phase 1 proves the execution and observation foundation. It does not attempt to behave autonomously. Do not add an LLM until the deterministic project-launch and browser-inspection pipeline is testable and reliable.
