# BugScout Inspection Report

## Project

- Name: Synthetic demo app
- Type: web
- Frameworks: Vite
- Root: ./synthetic-demo
- Start URL: http://127.0.0.1:8000/
- Page title: Synthetic sample page

## Testing session

- Run ID: synthetic-run-001
- Started (UTC): 2025-01-01T12:00:00+00:00
- Planner: rule
- Pages inspected: 1 (1 loaded; 0 navigation failure(s))
- Page budget: 3
- Action budget: 10
- Elapsed: 1.25 seconds
- Stop reason: queue_exhausted

## Summary

- Findings: 1
- Severity: low 1
- Categories: accessibility 1

### Affected URLs

- http://127.0.0.1:8000/

## Responsive checks

| Page | Viewport | Width | Document width | Overflow |
|---|---|---:|---:|---|
| http://127.0.0.1:8000/ | mobile | 390 | 390 | No |

## Performance observations

| Page | DOM ready (ms) | Load event (ms) | Transfer (bytes) | Resources |
|---|---:|---:|---:|---:|
| http://127.0.0.1:8000/ | 180 | 240 | 8400 | 5 |

## Findings

### Button has no accessible name

- ID: BS-76F96477E8CA
- Severity: low
- Category: accessibility
- Confidence: high
- Status: observed_not_manually_verified
- Occurrences: 1
- URL: http://127.0.0.1:8000/

Observed: Synthetic example: a visible button has no text or accessible label.

Expected: Every interactive button should expose a programmatic accessible name.

Suggested reproduction sequence: `[{"action": "[REDACTED_URL]", "page": "http://127.0.0.1:8000/"}]`

Recommended fix: Provide an accessible label that describes the button action.

Evidence: `{"element": {"selector": "main &gt; button:nth-of-type(1)", "tag": "button"}}`


## Limitations

Findings are heuristic observations and have not been manually reproduced. A clean report does not prove the application is defect-free.

## Artifacts

- `report.json`: sanitized machine-readable report.
- `report.html`: standalone browser-readable report.
- `page-*/page.png`: captured screenshots.
- `application.log`: application output when launched by BugScout.
- `memory.json`: per-run exploration memory.
