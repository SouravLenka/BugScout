# BugScout

**Autonomous Software Testing Agent**

> Find Bugs Before Your Users Do.

BugScout inspects developer-selected local web projects, proposes a startup command, asks for explicit approval, launches the application, and collects structured browser evidence. Its long-term goal is bounded autonomous exploration that discovers, validates, and reports reproducible defects.

## Current status

**Phase 1 foundation: project analysis, approved process launch, local readiness checks, and read-only Playwright inspection are implemented.** The first release remains deliberately conservative. It does not yet autonomously click through an application or claim to identify every functional defect.

## Current capabilities

- Bounded project metadata scanning and conservative framework detection.
- Startup proposals for a limited set of common JavaScript and Python project layouts.
- Exact command and working-directory display, followed by a typed approval gate.
- Managed child process with captured output and bounded local readiness polling.
- Local-only browser navigation using Playwright Chromium.
- Bounded autonomous crawling of same-origin links (default 5 pages, maximum 10); external hosts and other local ports are excluded.
- Pluggable navigation planner: deterministic rule-based by default or a local Ollama model with strict JSON action contracts.
- Every model-proposed navigation is checked against observed links and deterministic origin, repeat-visit, depth and page-budget policy.
- Initial page title, visible text, links, buttons, forms, viewport dimensions and horizontal-overflow observation.
- Browser console errors, uncaught page exceptions and failed-request collection.
- Screenshot and JSON evidence output.
- Initial deterministic signals for HTTP failures, JavaScript exceptions, console errors, failed requests, horizontal overflow, unlabeled buttons and images missing alt attributes.
- Local JSON and Markdown reports with stable finding IDs, severity, confidence and raw evidence references.
- Unit tests and a GitHub Actions test/lint workflow.

Detection remains heuristic. A startup proposal is not a guarantee that an application will start successfully.

## Requirements

- Python 3.11+
- A supported runtime and dependencies already installed in the selected project.
- Playwright Chromium for browser inspection.

## Install

```powershell
python -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install -e ".[dev,browser]"
playwright install chromium
```

On macOS/Linux, activate with `source .venv/bin/activate`.

## Update an existing Windows checkout

The project is installed in editable mode. Normal Python source changes are immediately available; do not reinstall packages after every git pull. Run the updater from the repository root:

```powershell
.\\update.ps1
```

It fast-forwards the current Git branch and compares the pyproject.toml hash with the last successful dependency sync. It runs pip install -e ".[dev,browser]" and installs Chromium only when that dependency configuration changes (or on the first run). The script uses .venv directly and does not require manual activation.

## Analyze a project (no code execution)

```powershell
bugscout "C:/path/to/your/project"
bugscout "C:/path/to/your/project" --json
```

## Launch and inspect a local project

Choose a URL matching the startup command's configured port. BugScout will show the exact command, working directory and target URL. Type `YES` only after reviewing them.

```powershell
bugscout "C:/path/to/your/project" --launch --url http://127.0.0.1:5173 --max-pages 5

# Optional: use an Ollama model already running locally
bugscout "C:/path/to/your/project" --launch --url http://127.0.0.1:5173 --planner ollama --model qwen2.5:3b
```

A seeded test site is included at `tests/fixtures/buggy_web_app`. You can use it to exercise the workflow without installing a web framework:

```powershell
bugscout tests/fixtures/buggy_web_app --launch --url http://127.0.0.1:8000 --max-pages 5 --max-actions 20 --max-seconds 120
```

Review the proposed command and type `YES` when prompted. The fixture intentionally contains detectable issues and a second page for same-origin crawling.

Evidence is written under `bugscout-artifacts/<UTC timestamp>/`:

- `application.log` — application stdout/stderr.
- `page.png` — initial browser screenshot.
- `observation.json` — page structure and browser telemetry.

If the application does not become ready, inspect its log. BugScout does not install dependencies automatically.

## Safety boundaries

- No startup command runs without an explicit typed approval.
- Only analyzer-proposed commands and allowlisted executable names are accepted.
- Browser navigation and browser requests are restricted to loopback hosts.
- Exploration follows discovered same-origin page links with GET navigation only. It does not click buttons, submit forms, upload/download files or perform destructive actions.
- The child process receives a reduced environment rather than the full parent environment.
- BugScout does not edit project source files or automatically install dependencies.
- The selected project's startup code is still arbitrary code. Review it before approving execution and prefer disposable local test projects.

## Architecture and roadmap

See [architecture](docs/architecture.md), [roadmap](docs/roadmap.md), [safety model](docs/safety-model.md), and [architecture decisions](docs/decisions/0001-initial-architecture.md).

The next milestones are bounded interactive exploration, state memory, deterministic finding validation, deduplication and developer-friendly reports. The optional Ollama planner uses local inference only; its output is treated as an untrusted proposal and cannot bypass the deterministic policy.

## Tests

```powershell
python -m pip install -e ".[dev]"
pytest -q
ruff check src tests
```

The browser integration requires installing Playwright and Chromium separately.

## License

License to be selected before public distribution.
