# BugScout Inspection Report

- URL: http://127.0.0.1:8000/
- Page title: Synthetic sample page
- Pages inspected: 1
- Findings: 1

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

Evidence: {"element": {"selector": "main > button:nth-of-type(1)", "tag": "button"}}


## Artifacts

- report.json: sanitized machine-readable report.
- report.html: standalone browser-readable report.
- page-*/page.png: captured screenshots.
- application.log: application output when launched by BugScout.
- memory.json: per-run exploration memory when enabled.

Findings are evidence-backed observations and may require manual reproduction.
