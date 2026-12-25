# Tests

Test organization:

- `unit/`: isolated tests for project analysis, policy, state and finding logic.
- `integration/`: process runner and Playwright integration tests.
- `fixtures/buggy_web_app/`: controlled local app with known synthetic defects.
- `../benchmarks/`: report-scoring harness and expected signatures for the controlled fixture.

The fixture uses synthetic data only. Benchmark metrics describe only the report and case file supplied to the runner; they are not general accuracy claims. Add tests alongside each implemented module; do not treat unimplemented architecture placeholders as passing functionality.
