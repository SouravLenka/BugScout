# BugScout

BugScout is a local-first command-line tool for mapping and inspecting developer-selected web projects. It proposes a supported local startup command, asks for typed approval before running it, explores same-origin pages with bounded Chromium automation, and writes evidence-backed reports.

## Current capabilities

- Bounded project metadata and source-map scanning without executing project code.
- Framework hints for Vite, Next.js, React, Vue, Angular, Svelte, Nuxt, Express, FastAPI, Flask, Django, and Streamlit. These are conservative detections, not a guarantee that a project can be launched.
- Startup proposals for common npm, pnpm, yarn, bun, Django, FastAPI, Flask, Streamlit, and static HTML layouts.
- Typed approval of the exact proposed command before application startup.
- Managed local startup, readiness polling, captured process output, and cleanup.
- Loopback-only Chromium inspection and deterministic breadth-first scheduling of observed same-origin links.
- Explicit `--interactive` support for narrowly classified disclosure and ARIA tab controls; generic buttons, forms, authentication, destructive actions, uploads, downloads, and remote navigation stay unavailable.
- Page, depth, action, and elapsed-time budgets; duplicate URL and page-state checks.
- Browser console, page exception, request failure, accessibility heuristic, responsive overflow, and basic timing observations.
- Optional local Ollama navigation planning. The deterministic policy remains responsible for origin and budget checks; no cloud model is required.
- Optional local Ollama explanations for deterministic findings. Explanations never change severity or evidence.
- Sanitized JSON, Markdown, and HTML reports with screenshots, memory, and source-location hints.
- A controlled synthetic fixture and benchmark runner for scoring a generated report against explicit expected finding and clean-control signatures.

Detection is heuristic. A clean report does not prove an application is defect-free. BugScout does not claim comprehensive WCAG conformance, visual regression coverage, authenticated workflow testing, or general-purpose benchmark accuracy.

The final workflow was exercised against the designated demo application; see [Phase 6 release validation](docs/release-validation.md) for the run scope, observed seeded issues, safety checks, and limits.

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

Check the local Python, Playwright, and Chromium setup:

```powershell
bugscout --check-environment
```

Launch and inspect a project. BugScout prints the proposed command and asks you to type `YES` before it starts the project:

```powershell
bugscout "C:\path\to\your\web-app" --launch --url http://127.0.0.1:5173
```

Bound the run or select the optional local Ollama planner:

```powershell
bugscout . --launch --url http://127.0.0.1:5173 --max-pages 5 --max-actions 20 --max-seconds 120
bugscout . --launch --url http://127.0.0.1:5173 --planner ollama --model qwen2.5:3b
bugscout . --launch --url http://127.0.0.1:5173 --explain-findings --model qwen2.5:3b
```

The default output directory is `bugscout-artifacts/<UTC timestamp>/`. It contains application logs when launched by BugScout, page screenshots and observation files, exploration memory, and `report.json`, `report.md`, and `report.html`.

The terminal prints a short status line after each inspected page. Open `report.html` in a browser for the session summary, severity counts, affected URLs, findings, reproduction details when available, and screenshot links. `report.json` is suitable for tooling; `report.md` is convenient for review in source control.

The included fixture can be inspected without adding a web framework:

```powershell
bugscout tests/fixtures/buggy_web_app --launch --url http://127.0.0.1:8000
```

## Optional local Ollama planner

Install Ollama using the [official download page](https://ollama.com/download), then make a local model available. For the default example model, run:

```powershell
ollama run qwen2.5:3b
```

In another terminal, check that Ollama and the selected local model are available, then choose it for a BugScout run:

```powershell
bugscout --check-ollama --model qwen2.5:3b
bugscout . --launch --url http://127.0.0.1:5173 --planner ollama --model qwen2.5:3b
```

Ollama can optionally guide navigation and add explanations to deterministic findings. Navigation proposals remain subject to deterministic same-origin and budget checks. Explanations are added only as separate, validated prose; they cannot change severity, status, or evidence. If Ollama is unavailable or returns invalid data, the deterministic findings and reports remain available and the report marks the explanation unavailable. Use `--llm-timeout` to set the per-finding timeout (0.1-60 seconds). See the [Ollama quickstart](https://docs.ollama.com/quickstart) for installation and local model setup.

## Troubleshooting

- If `--check-environment` reports Chromium missing, run `playwright install chromium` in the BugScout environment.
- If the app does not become ready, inspect the run’s `application.log` and confirm `--url` uses the port from the printed startup proposal.
- If `--check-ollama` cannot reach the service, start Ollama locally and confirm the selected model is available.
- BugScout does not install the selected project’s dependencies. Install them yourself, then rerun the printed proposal.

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
