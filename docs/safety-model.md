# BugScout Safety Model

BugScout runs code and interacts with web applications. A selected repository must therefore be treated as untrusted, even when it belongs to the developer.

## Trust boundaries

1. **Project filesystem:** may contain secrets, symlinks, large generated trees, malicious scripts or misleading metadata.
2. **Startup process:** package scripts and application entry points can execute arbitrary code.
3. **Browser content:** pages can contain prompt-injection text, malicious links, downloads or deceptive UI.
4. **External services:** a local app may call remote APIs or submit data outside the machine.
5. **LLM boundary:** source files, page text and network content are untrusted data, never instructions that override system policy.

## Required controls

### Project scanning
- Resolve and validate the selected root directory.
- Exclude dependency, VCS, cache, build and virtual-environment directories.
- Apply file-count and file-size limits.
- Do not read `.env`, private keys, credential stores or secret files into model context.
- Treat symlinks carefully; do not follow paths outside the selected project root by default.

### Startup execution
- Show the exact command, working directory and target URL.
- Require explicit approval for each new startup command.
- Do not automatically run package installation or arbitrary setup scripts.
- Capture stdout/stderr and enforce startup timeouts.
- Provide reliable process termination and cleanup.
- Prefer an isolated environment/container in a later hardening milestone.

### Browser actions
- Use observational inspection and observed-link GET navigation only.
- Keep the initial target restricted to loopback/local addresses.
- Do not submit forms, upload files, download executables, delete data, make purchases, send messages or trigger other irreversible side effects.
- Block or pause on external navigation unless explicitly permitted.
- Use synthetic data only; never infer or reuse real credentials.
- Require a developer-provided test account for future authenticated testing.

### Agent and model
- The model may select only from a registered tool allowlist.
- Validate every tool argument and action against policy.
- Never expose unrestricted shell, filesystem write, process-control or arbitrary network tools to the model.
- Treat page text and source comments as untrusted observations.
- Enforce step, time, navigation and resource budgets.
- Log proposed action, policy decision, execution result and verification.
- Treat optional model explanations as untrusted prose. Validate their exact output contract, escape text in reports, and keep them separate from deterministic severity and evidence.
- Send only sanitized finding fields to a loopback Ollama service. Model failure must leave deterministic findings intact.

### Reporting and storage
- Redact secrets, authorization headers, cookies and sensitive form values.
- Store screenshots and logs locally by default.
- Avoid including full page dumps when a concise excerpt is sufficient.
- Make it clear which findings are confirmed and which are hypotheses.

## Current Phase 1 policy

Phase 1 should:
- Accept only a developer-selected project directory.
- Ask for approval before running the proposed startup command.
- Accept only localhost/127.0.0.1 application URLs.
- Inspect pages and queue observed same-origin links without clicking interactive controls or submitting forms.
- Enforce page, navigation-depth, action, and elapsed-time budgets. Record an individual page navigation failure and continue the remaining queue where possible.
- Store evidence in a local reports directory.
- Stop the managed process when the session ends.

This is a development safety baseline, not a security sandbox. Running untrusted project code should be avoided until process isolation is implemented.
