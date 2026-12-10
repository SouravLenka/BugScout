# Tests

Test organization:

- `unit/`: isolated tests for project analysis, policy, state and finding logic.
- `integration/`: process runner and Playwright integration tests.
- `fixtures/intentionally_buggy_app/`: controlled local app with known defects, used to measure detection quality.

The intentionally buggy fixture should use synthetic data only. Add tests alongside each implemented module; do not treat unimplemented architecture placeholders as passing functionality.
