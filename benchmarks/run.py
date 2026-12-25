"""Score an actual BugScout JSON report against a small controlled case file."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _contains(value: Any, needle: str) -> bool:
    if isinstance(value, dict):
        return any(_contains(child, needle) for child in value.values())
    if isinstance(value, list):
        return any(_contains(child, needle) for child in value)
    return needle.casefold() in str(value).casefold()


def _matches(finding: dict[str, Any], signature: dict[str, Any]) -> bool:
    if signature.get("category") and finding.get("category") != signature["category"]:
        return False
    if signature.get("title_contains", "").casefold() not in str(finding.get("title", "")).casefold():
        return False
    path_suffix = signature.get("path_suffix")
    if path_suffix and not urlsplit(str(finding.get("url", ""))).path.endswith(path_suffix):
        return False
    evidence_text = signature.get("evidence_contains")
    return not evidence_text or _contains(finding.get("evidence", {}), evidence_text)


def score_report(report: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    payload = report.get("observation", {})
    findings = [item for item in report.get("findings", []) if isinstance(item, dict)]
    remaining = list(findings)
    expected = case.get("expected_findings", [])
    matched = []
    missed = []
    for signature in expected:
        index = next((i for i, item in enumerate(remaining) if _matches(item, signature)), None)
        if index is None:
            missed.append(signature.get("id", signature.get("title_contains", "unnamed expected finding")))
        else:
            matched.append(signature.get("id", signature.get("title_contains", "matched")))
            remaining.pop(index)

    controls = case.get("negative_controls", [])
    triggered_controls = []
    for signature in controls:
        if any(_matches(item, signature) for item in findings):
            triggered_controls.append(signature.get("id", signature.get("title_contains", "unnamed control")))

    tp = len(matched)
    fn = len(missed)
    tn = len(controls) - len(triggered_controls)
    # A report finding may trigger a negative control and already appear in
    # `remaining`; count that one prediction once in the false-positive total.
    fp = max(len(remaining), len(triggered_controls))
    precision_denominator = tp + fp
    accuracy_denominator = tp + tn + fp + fn
    occurrence_total = sum(max(1, int(item.get("occurrence_count", 1))) for item in findings)
    repeated_total = sum(max(0, int(item.get("occurrence_count", 1)) - 1) for item in findings)
    expected_pages = int(case.get("expected_pages", 0))
    pages_inspected = int(payload.get("successful_pages", payload.get("pages_visited", 0)))
    elapsed = payload.get("elapsed_seconds")
    return {
        "case_id": case.get("id", "unnamed-case"),
        "report": report.get("observation", {}).get("report_path"),
        "counts": {
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "true_negative": tn,
            "expected_defects": len(expected),
            "negative_controls": len(controls),
            "reported_findings": len(findings),
        },
        "metrics": {
            "precision": tp / precision_denominator if precision_denominator else None,
            "recall": tp / len(expected) if expected else None,
            "false_positive_rate": fp / (fp + tn) if fp + tn else None,
            "missed_defect_rate": fn / len(expected) if expected else None,
            "detection_accuracy": (tp + tn) / accuracy_denominator if accuracy_denominator else None,
            "duplicate_finding_rate": repeated_total / occurrence_total if occurrence_total else 0.0,
            "exploration_completion_rate": min(1.0, pages_inspected / expected_pages) if expected_pages else None,
            "execution_time_seconds": elapsed,
        },
        "matched_expected": matched,
        "missed_expected": missed,
        "triggered_negative_controls": triggered_controls,
        "unmatched_reported_finding_ids": [item.get("id") for item in remaining],
        "exploration": {
            "pages_inspected": pages_inspected,
            "expected_pages": expected_pages,
            "stop_reason": payload.get("stop_reason"),
            "navigation_failures": payload.get("navigation_failures", 0),
        },
        "method_note": (
            "Metrics compare this report with the signatures in the selected case file. "
            "They describe this controlled run only and are not real-world performance claims."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="BugScout report.json from an actual run")
    parser.add_argument("--case", type=Path, default=root / "cases" / "buggy_web_app.json")
    parser.add_argument("--output", type=Path, default=root / "results" / "latest.json")
    args = parser.parse_args(argv)

    report = _load(args.report)
    case = _load(args.case)
    result = score_report(report, case)
    result["report"] = str(args.report.resolve())
    result["case_file"] = str(args.case.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Benchmark results: {args.output}")
    print(json.dumps(result["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
