# Phase 6 Release Validation

## End-to-end demo run

BugScout was run against the designated `SouravLenka/demo-test-web-app` repository in a temporary clone on Windows. The project analyzer identified React/Vite, six route declarations, one form, seven API path hints, and the `npm run dev` startup proposal. The exact command and target were shown and approved before launch.

The successful run used Chromium with `--interactive`, a 10-page ceiling, 50 navigation decisions, a 300-second time budget, and a 10-interaction ceiling. It visited nine unique same-origin URLs, including `/`, `/dashboard`, `/users`, `/settings`, `/login`, `/missing-page`, and three user detail routes. It produced eight findings matching the demo's seeded issue types:

- Icon-only button without an accessible name.
- Missing image alternative text and a missing local image resource.
- Horizontal overflow at dashboard desktop, tablet, and mobile sizes, plus users mobile width.
- An observed route rendering an explicit not-found page despite an HTTP 200 SPA response.

The run recorded nine blocked external font requests separately. It recorded no failed local requests, no non-GET requests, and no uncaught page exceptions. The demo contained no controls meeting the safe disclosure/tab allowlist, so the run recorded zero interaction attempts. The login page was inspected without entering or submitting credentials. BugScout stopped the Vite process after report generation; port 5173 had no listening process afterward.

The JSON, Markdown, HTML, screenshots, application log, and exploration memory were written outside the repository to the temporary validation artifacts directory.

## Engineering checks

- Windows local full suite: 94 tests passed.
- Ruff: `ruff check src tests benchmarks` passed.
- Phase 5 and Phase 6 changes are also checked by the repository's Windows/Linux GitHub Actions workflow.

## Limits

- This is one controlled demo run and is not a real-world precision or recall claim.
- Safe interactions were tested in the synthetic Chromium integration fixture; the demo app itself did not expose a qualifying disclosure or ARIA tab control.
- No live Ollama service was available, so model serving was not included in this end-to-end run. Ollama contracts, timeout behavior, malformed responses, and deterministic fallback are covered by unit tests.
- BugScout does not submit the demo login form or claim authenticated workflow coverage.
