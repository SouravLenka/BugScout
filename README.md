# BugScout

BugScout is a local-first command-line tool for mapping and inspecting developer-selected web projects. It proposes a supported local startup command, asks for typed approval before running it, explores same-origin pages with bounded Chromium automation, and writes evidence-backed reports.

## Current capabilities

- Bounded project metadata and source-map scanning without executing project code.
- Framework hints for Vite, Next.js, React, Vue, Angular, Svelte, Nuxt, Express, FastAPI, Flask, Django, and Streamlit. These are conservative detections, not a guarantee that a project can be launched.
- Startup proposals for common npm, pnpm, yarn, bun, Django, FastAPI, Flask, Streamlit, and static HTML layouts.
- Typed approval of the exact proposed command before application startup.
- Managed local startup, readiness polling, captured process output, and cleanup.
- Loopback-only Chromium inspection and deterministic breadth-first scheduling of observed same-origin links.
- Page, depth, action, and elapsed-time budgets; duplicate URL and page-state checks.
- Browser console, page exception, request failure, accessibility heuristic, responsive overflow, and basic timing observations.
- Optional local Ollama navigation planning. The deterministic policy remains responsible for origin and budget checks; no cloud model is required.
- Sanitized JSON, Markdown, and HTML reports with screenshots, memory, and source-location hints.
- A controlled synthetic fixture and benchmark runner for scoring a generated report against explicit expected finding and clean-control signatures.

Detection is heuristic. A clean report does not prove an application is defect-free. BugScout does not claim comprehensive WCAG conformance, visual regression coverage, authenticated workflow testing, or general-purpose benchmark accuracy.

## Requirements

- Python 3.11 or later.
- Playwright Chromium for browser inspection.
- The selected project's runtime and dependencies, installed by the developer.
- Optional: Ollama and a locally available model for model-guided link ordering.

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,browser]"
playwright install chromium
```

On macOS or Linux, activate with `source .venv/bin/activate`.

On Windows, the repository includes an updater that fast-forwards the current branch and syncs dependencies when `pyproject.toml` changes:

```powershell
.\update.ps1
```

It also registers the BugScout command for new PowerShell windows. Run `bugscout --activate` to open a separate PowerShell window with the project environment active, or call `bugscout.exe` directly from `.venv\Scripts`.

## Use

Analyze a project without launching it:

```powershell
bugscout "C:\path\to\your\web-app"
bugscout "C:\path\to\your\web-app" --json
```

Launch and inspect a project. BugScout prints the proposed command and asks you to type `YES` before it starts the project:

```powershell
bugscout "C:\path\to\your\web-app" --launch --url http://127.0.0.1:5173
```

Bound the run or select the optional local Ollama planner:

```powershell
bugscout . --launch --url http://127.0.0.1:5173 --max-pages 5 --max-actions 20 --max-seconds 120
bugscout . --launch --url http://127.0.0.1:5173 --planner ollama --model qwen2.5:3b
```

The default output directory is `bugscout-artifacts/<UTC timestamp>/`. It contains application logs when launched by BugScout, page screenshots and observation files, exploration memory, and `report.json`, `report.md`, and `report.html`.

The included fixture can be inspected without adding a web framework:

```powershell
bugscout tests/fixtures/buggy_web_app --launch --url http://127.0.0.1:8000
```

## Benchmark a report

Run BugScout against the controlled fixture, then score the resulting report:

```powershell
python benchmarks/run.py bugscout-artifacts/<run>/report.json
```

The runner writes machine-readable metrics to `benchmarks/results/latest.json`. You can pass `--case` and `--output` to select other case files or output paths. Metrics only describe the supplied report and case signatures; run this against real output before reporting any results.

## Safety boundaries

- Project analysis does not execute project code.
- Startup requires explicit typed approval and uses an analyzer-proposed command from an executable allowlist.
- The initial URL and crawler navigation are restricted to the exact loopback origin. Only observed links are eligible for navigation.
- Exploration is observational and does not submit forms or activate controls.
- Page, depth, action, and time limits are enforced.
- The selected project's startup code is still arbitrary code. Review it before approving execution and use disposable local projects where appropriate.
- Reports and memory remove URL queries and fragments and redact common credential fields and bearer tokens. Screenshots and application logs can still contain content displayed by the selected app, so review generated evidence before sharing it.

## Development

```powershell
pytest -q
ruff check src tests
```

The CI workflow installs Playwright Chromium and runs pytest and Ruff on Linux and Windows. See [architecture](docs/architecture.md), [safety model](docs/safety-model.md), [roadmap](docs/roadmap.md), and [tests](tests/README.md).

## License

BugScout is released under the MIT License. See [LICENSE](LICENSE).
