# ADR 0001: Initial BugScout Architecture

- **Status:** Accepted as the starting direction; subject to revision as implementation evidence accumulates.
- **Date:** 2026-12-10

## Context

BugScout is intended to become an autonomous QA agent that tests web applications from a developer-selected local project directory. The first milestone must establish reliable project intake, application startup, browser control and evidence collection before adding autonomous reasoning.

## Decisions

1. **Python for the initial engine.** It supports project inspection, process orchestration, structured data and Playwright.
2. **Playwright Python API as the browser-control layer.** Browser operations remain in a narrow internal adapter. MCP is not a required runtime dependency.
3. **Chromium as the first browser.** Cross-browser support is deferred.
4. **A custom agent loop before adopting an orchestration framework.** Add LangGraph or another framework only if real state complexity justifies it.
5. **Local-first model strategy remains the preferred direction, but the model choice is not fixed.** Phase 1 has no LLM dependency.
6. **DOM/accessibility observations are primary; screenshots are supporting evidence.** This avoids relying on vision-only interaction.
7. **Deterministic detectors remain independent of the LLM.** Console and network checks should work even when no model is configured.
8. **Explicit approval before startup execution.** Project scripts are arbitrary code and must not be run silently.
9. **No automatic dependency installation or source modification in Phase 1.**
10. **Start with JSON evidence and add SQLite when persistent session querying is needed.**

## Consequences

- The first release is intentionally narrower than the long-term product vision.
- Framework support will be adapter-based and incremental rather than claiming universal compatibility.
- A local CLI/folder-picker is sufficient for the first milestone; a dashboard is deferred.
- Agent reasoning, memory and multi-page exploration can be added without coupling them to process startup or browser telemetry.
- Safety and evidence contracts are foundational rather than late-stage additions.

## Revisit when

- Phase 1 reveals cross-platform process-management constraints.
- The local model selection and structured tool-call requirements are benchmarked.
- Session state becomes complex enough to justify a graph-based orchestration library.
- A desktop UI or sandboxed execution environment is selected.
