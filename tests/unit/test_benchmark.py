import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "benchmarks" / "run.py"
spec = importlib.util.spec_from_file_location("bugscout_benchmark", MODULE_PATH)
benchmark = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(benchmark)


def test_benchmark_reports_metrics_from_expected_and_negative_signatures():
    report = {
        "observation": {"pages_visited": 2, "elapsed_seconds": 3.5, "stop_reason": "queue_exhausted"},
        "findings": [
            {"id": "a", "category": "console", "title": "Browser console error", "url": "http://127.0.0.1:8000/", "evidence": {"text": "seed"}, "occurrence_count": 2},
            {"id": "b", "category": "accessibility", "title": "Unexpected issue", "url": "http://127.0.0.1:8000/about", "evidence": {}},
        ],
    }
    case = {
        "id": "unit-case", "expected_pages": 2,
        "expected_findings": [{"id": "seeded", "category": "console", "title_contains": "console error", "evidence_contains": "seed"}],
        "negative_controls": [{"id": "clean-control", "category": "accessibility", "title_contains": "Button has no accessible name", "path_suffix": "/about"}],
    }

    result = benchmark.score_report(report, case)

    assert result["counts"] == {
        "true_positive": 1, "false_positive": 1, "false_negative": 0,
        "true_negative": 1, "expected_defects": 1, "negative_controls": 1,
        "reported_findings": 2,
    }
    assert result["metrics"]["precision"] == 0.5
    assert result["metrics"]["recall"] == 1.0
    assert result["metrics"]["duplicate_finding_rate"] == 1 / 3
    assert result["metrics"]["exploration_completion_rate"] == 1.0


def test_benchmark_counts_triggered_negative_control_as_false_positive():
    report = {"observation": {"pages_visited": 1}, "findings": [
        {"id": "x", "category": "console", "title": "Browser console error", "url": "http://127.0.0.1:8000/about", "evidence": {}}
    ]}
    case = {"expected_findings": [], "negative_controls": [
        {"id": "clean-console", "category": "console", "title_contains": "Browser console error", "path_suffix": "/about"}
    ]}

    result = benchmark.score_report(report, case)

    assert result["counts"]["false_positive"] == 1
    assert result["counts"]["true_negative"] == 0
    assert result["metrics"]["false_positive_rate"] == 1.0
