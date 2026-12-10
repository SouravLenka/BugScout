# BugScout

**Autonomous AI-Powered Software Testing Agent**

> Find Bugs Before Your Users Do.

BugScout is designed to act as an autonomous QA engineer for locally running web applications. A developer selects a local project directory; BugScout analyzes the project, proposes a startup command for approval, launches the application in a controlled local test session, and explores it through browser automation. Its long-term goal is to combine deterministic browser checks, source-aware exploration, and AI reasoning to discover defects and produce reproducible, evidence-backed reports.

## Project status

**Current milestone: Phase 1 — Project Analyzer implemented; local launch and browser inspection next.**

The first working component inspects project metadata without executing project code. It detects a limited set of common JavaScript and Python frameworks, identifies package-manager lockfiles, and proposes a startup command only when a known pattern is present. Every proposal is explicitly marked as requiring approval.

## Current capabilities

- Bounded filesystem scan with depth and file-count limits.
- Skips dependency/build/cache directories and does not follow symlinks.
- Excludes environment files and common credential filenames.
- Detects React, Vite, Next.js, Vue, Angular, Svelte, Nuxt, Express, FastAPI, Flask, Django and Streamlit metadata.
- Detects npm, pnpm, Yarn and Bun lockfiles.
- Proposes a small set of common local startup commands.
- Prints a human-readable summary or machine-readable JSON.
- Does not execute startup commands, install dependencies, modify source files, or read application source into an LLM.

Detection is heuristic and intentionally conservative. An identified framework or startup proposal is not a guarantee that the application will run.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

python -m pip install -e ".[dev]"
bugscout .
```

Print the full manifest as JSON:

```bash
bugscout "C:/path/to/your/project" --json
```

Run the unit tests:

```bash
pytest
```

## Intended workflow

1. **Select project** — developer chooses a local project directory.
2. **Analyze project** — inspect project metadata, framework indicators, entry points and dependencies without ingesting the entire codebase into an LLM.
3. **Prepare environment** — identify a likely startup command and show it to the developer for approval.
4. **Launch locally** — start the app as a managed process and wait for its local URL to respond.
5. **Observe in browser** — use Playwright to inspect the DOM/accessibility structure, page state, screenshots, console messages and network failures.
6. **Explore intelligently** — later, an agent will select actions using an Observe → Analyze → Plan → Act → Verify loop.
7. **Validate and report** — verify candidate issues, deduplicate findings, attach evidence and produce actionable reports.

## Technical direction

| Area | Initial choice |
|---|---|
| Core engine | Python 3.11+ |
| Browser automation | Playwright for Python |
| Initial browser | Chromium |
| Agent orchestration | Small custom observe–reason–act loop initially |
| LLM | Local-first option under evaluation; not required for Phase 1 |
| Reports | JSON and Markdown initially |

See [system architecture](docs/architecture.md), [development roadmap](docs/roadmap.md), [safety model](docs/safety-model.md), and [architecture decisions](docs/decisions/0001-initial-architecture.md).

## Safety principles

- Never execute a project's startup command without showing the exact command and receiving developer approval.
- Treat the selected project and its scripts as untrusted input.
- Start with local test applications; do not target production systems or production data.
- Do not automatically install dependencies, edit source files, or submit sensitive forms.
- Keep browser actions bounded by time, step, navigation and resource budgets.
- Do not expose environment files, credentials, tokens or other secrets in model context or reports.
- Clearly distinguish observed evidence from AI-generated hypotheses.

## Development roadmap

- **Phase 1 — The Hands:** project analysis, approved local startup, browser inspection and evidence capture.
- **Phase 2 — The Brain:** constrained LLM-driven Observe–Analyze–Plan–Act–Verify loop.
- **Phase 3 — Memory:** state-aware multi-page exploration and loop prevention.
- **Phase 4 — Project understanding:** framework adapters and source-aware route/form mapping.
- **Phase 5 — Reporting:** validated, deduplicated, evidence-backed findings.
- **Phase 6 — Advanced QA:** accessibility, responsive, visual, performance and test generation.

## License

License to be selected before public distribution.
