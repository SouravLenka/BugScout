# BugScout

**Autonomous Software Testing Agent**

> Find Bugs Before Your Users Do.

BugScout inspects developer-selected local web projects, proposes a startup command, asks for explicit approval, launches the application, and collects structured browser evidence. Its long-term goal is bounded autonomous exploration that discovers, validates, and reports reproducible defects.

## Current status

**The first MVP release is merged into `main`.** The current implementation provides bounded local exploration, source-aware project mapping, deterministic defect signals, responsive viewport checks, accessibility heuristics, performance observations and sanitized reports. It remains deliberately conservative: it follows observed same-origin links and does not submit forms or activate arbitrary controls.

## Current capabilities

- Bounded project metadata and source scanning with conservative framework detection.\n- Source map hints for routes, forms, API paths and components, with source file/line references.\n- Browser URL to source route correlation included in run evidence and reports.
- Startup proposals for a limited set of common JavaScript and Python project layouts.
- Exact command and working-directory display, followed by a typed approval gate.
- Managed child process with captured output and bounded local readiness polling.
- Local-only browser navigation using Playwright Chromium.
- Bounded autonomous crawling of same-origin links with page, action and time budgets.
- Pluggable navigation planner: deterministic rule-based by default or a local Ollama model with strict JSON action contracts.
- Deterministic policy checks for observed links, exact origin, repeat visits, depth and page budgets.
- Page-state fingerprints, per-run visited URL and element memory, action history, and duplicate-state loop prevention.
- Initial page title, visible text, links, buttons, forms, viewport dimensions and horizontal-overflow observation.
- Browser console errors, uncaught page exceptions and failed-request collection.
- Screenshot and JSON evidence output.
- Deterministic signals for HTTP failures, JavaScript exceptions, console errors, failed requests, missing resources, horizontal overflow, inaccessible controls, missing image alternatives, missing form labels, duplicate IDs and heading hierarchy issues.\n- Responsive checks at desktop, tablet and mobile viewport sizes.\n- Basic navigation timing and resource-transfer observations.\n- Finding evidence linked to page screenshots and likely source file/line locations.\n- Sanitized browser observations, including removal of URL query values before evidence persistence.\n- Chromium browser smoke tests on Linux and Windows CI runners.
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

## Start BugScout on Windows

### Open a dedicated BugScout shell

Run the updater once after cloning or updating BugScout:

```powershell
.\update.ps1
```

The updater adds BugScout's `.venv\Scripts` directory to your **user PATH**. If Windows blocks that change, it installs a `bugscout` function in your current-user PowerShell profile instead. Either way, the short command is available from new PowerShell windows and any working directory. Then run:

```powershell
bugscout --activate
```

BugScout opens a **separate Windows PowerShell window** in the BugScout repository with its virtual environment activated. The original terminal stays unchanged. In the new window, use commands such as:

```powershell
bugscout --help
bugscout "C:\path\to\your\web-app"
```

The PATH update applies automatically to new PowerShell windows. The updater also adds the path to its current session. This command supports Windows PowerShell and PowerShell 7 on Windows.

### Option A: Run with the full executable path (recommended)

From any PowerShell directory:

```powershell
& "C:\path\to\BugScout\.venv\Scripts\bugscout.exe" --help
& "C:\path\to\BugScout\.venv\Scripts\bugscout.exe" "C:\path\to\your\web-app" --launch --url http://127.0.0.1:5173
```

Replace the paths with your actual folders. Review the proposed startup command and type `YES` only when it is safe to run.

### Option B: Activate the virtual environment

Open PowerShell in the BugScout repository:

```powershell
.\.venv\Scripts\Activate.ps1
bugscout --help
```

Then move to the web project and run:

```powershell
cd "C:\path\to\your\web-app"
bugscout --launch --url http://127.0.0.1:5173
```

If PowerShell blocks activation scripts, use a session-only policy change:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Closing that PowerShell window resets the session-only policy. Alternatively, use Option A and avoid activation entirely.

### Common commands

| Task | Command |
|---|---|
| Show all options | `bugscout --help` |
| Analyze project only | `bugscout "C:\path\to\web-app"` |
| Print project map as JSON | `bugscout "C:\path\to\web-app" --json` |
| Launch and inspect | `bugscout "C:\path\to\web-app" --launch --url http://127.0.0.1:5173` |
| Use local Ollama planner | `bugscout . --launch --url http://127.0.0.1:5173 --planner ollama --model qwen2.5:3b` |

When the virtual environment is not activated, prefix these commands with the full path to `bugscout.exe` as shown in Option A.

## Analyze a project without launching it

```powershell
bugscout "C:/path/to/your/project"
bugscout "C:/path/to/your/project" --json
```

## Launch and inspect a local project explicitly

Choose a URL matching the startup command's configured port. BugScout will show the exact command, working directory and target URL. Type `YES` only after reviewing them.

```powershell
bugscout "C:/path/to/your/project" --launch --url http://127.0.0.1:5173 --max-pages 5 --max-actions 20 --max-seconds 120
```

A seeded test site is included at `tests/fixtures/buggy_web_app`. You can use it to exercise the workflow without installing a web framework:

```powershell
bugscout tests/fixtures/buggy_web_app --launch --url http://127.0.0.1:8000
```

Review the proposed command and type `YES` when prompted. The fixture intentionally contains detectable issues and a second page for same-origin crawling.

Evidence is written under `bugscout-artifacts/<UTC timestamp>/`:

- `application.log` — application stdout/stderr.
- `page-*/page.png` — screenshots for inspected pages.
- `page-*/observation.json` — page structure and browser telemetry.
- `memory.json` — visited URLs, page-state fingerprints, explored element keys and action history.
- `report.json`, `report.md` and `report.html` — normalized findings, project source map and run summary. Reports group duplicate candidates and redact URL query values, bearer tokens and sensitive evidence keys.

If the application does not become ready, inspect its log. BugScout does not install dependencies automatically.

## Safety boundaries

- No startup command runs without an explicit typed approval.
- Only analyzer-proposed commands and allowlisted executable names are accepted.
- Browser navigation and browser requests are restricted to the selected loopback origin.
- Exploration follows discovered same-origin page links with GET navigation only. It does not click buttons, submit forms, upload/download files or perform destructive actions.
- Authentication, risky controls and external navigation are not automated.
- The child process receives a reduced environment rather than the full parent environment.
- BugScout does not edit project source files or automatically install dependencies.
- Query strings and fragments are omitted from the persisted memory URLs to avoid retaining tokens or session values.
- The selected project's startup code is still arbitrary code. Review it before approving execution and prefer disposable local test projects.

## Architecture and roadmap

See [architecture](docs/architecture.md), [roadmap](docs/roadmap.md), [safety model](docs/safety-model.md), and [architecture decisions](docs/decisions/0001-initial-architecture.md).

The remaining advanced milestones are authenticated test-account workflows, safe interactive control adapters, reproduction-based confirmation, visual regression, additional browser engines and benchmarked false-positive/recall measurements. The optional Ollama planner uses local inference only; its output is treated as an untrusted proposal and cannot bypass deterministic policy.

## Tests

```powershell
pytest -q
ruff check src tests
```

The browser integration tests require Playwright and Chromium; the CI workflow installs Chromium and runs on Linux and Windows. The local install instructions above install Chromium for the current machine.

## License

License to be selected before public distribution.
