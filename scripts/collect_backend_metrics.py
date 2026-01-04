"""Collect baseline quality metrics for the backend codebase."""

from __future__ import annotations

import ast
import json
import statistics
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from radon.complexity import cc_visit  # type: ignore[import]

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = REPO_ROOT / "app"
BASELINE_DIR = REPO_ROOT / "metrics" / "baseline"


def _run_command(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Execute a subprocess command returning captured output."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
    )


def collect_lint_issues() -> int:
    """Return the number of Ruff lint findings for the app package."""
    cmd = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        str(APP_DIR),
        "--output-format",
        "json",
    ]
    result = _run_command(cmd)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"ruff failed: {result.stderr.strip()}")

    if not result.stdout.strip():
        return 0
    findings: list[dict[str, Any]] = json.loads(result.stdout)
    return len(findings)


def collect_complexity_stats() -> tuple[float, int]:
    """Compute average complexity and count of high complexity blocks."""
    complexities: list[float] = []
    for path in APP_DIR.rglob("*.py"):
        source_text = path.read_text(encoding="utf-8")
        for block in cc_visit(source_text):
            complexities.append(block.complexity)

    if not complexities:
        return 0.0, 0

    average_complexity = statistics.fmean(complexities)
    high_complexity_blocks = sum(1 for value in complexities if value > 10)
    return average_complexity, high_complexity_blocks


def collect_docstring_coverage() -> tuple[float, int, int]:
    """Calculate docstring coverage for functions and classes within app."""
    documented = 0
    total = 0
    for path in APP_DIR.rglob("*.py"):
        module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(module):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                total += 1
                if ast.get_docstring(node):
                    documented += 1

    if total == 0:
        return 100.0, documented, total

    coverage_pct = (documented / total) * 100
    return coverage_pct, documented, total


def collect_todo_comment_count() -> int:
    """Count TODO markers in the backend source tree."""
    todo_count = 0
    for path in APP_DIR.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            comment_index = line.find("#")
            if comment_index == -1:
                continue
            comment_text = line[comment_index + 1 :]
            if "TODO" in comment_text.upper():
                todo_count += 1
    return todo_count


def collect_test_coverage() -> float:
    """Run pytest with coverage and return overall percent covered."""
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    coverage_path = BASELINE_DIR / "coverage.json"
    if coverage_path.exists():
        coverage_path.unlink()

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "--cov=app",
        f"--cov-report=json:{coverage_path}",
        "-q",
    ]
    result = _run_command(cmd)
    if result.returncode != 0:
        raise RuntimeError(
            "pytest failed while collecting coverage:\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    coverage_data = json.loads(coverage_path.read_text(encoding="utf-8"))
    totals = coverage_data.get("totals", {})
    return float(totals.get("percent_covered", 0.0))


def main() -> None:
    """Collect metrics and persist them into the baseline directory."""
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)

    lint_findings = collect_lint_issues()
    average_complexity, high_complexity_blocks = collect_complexity_stats()
    docstring_coverage_pct, documented_count, documented_total = collect_docstring_coverage()
    todo_comment_count = collect_todo_comment_count()
    coverage_pct = collect_test_coverage()

    timestamp = datetime.now(UTC)
    metrics_payload = {
        "collected_at": timestamp.isoformat().replace("+00:00", "Z"),
        "metrics": {
            "lint_findings": lint_findings,
            "average_cyclomatic_complexity": round(average_complexity, 2),
            "high_complexity_blocks": high_complexity_blocks,
            "docstring_coverage_pct": round(docstring_coverage_pct, 2),
            "docstring_documented": documented_count,
            "docstring_total": documented_total,
            "todo_comment_count": todo_comment_count,
            "test_coverage_pct": round(coverage_pct, 2),
        },
    }

    snapshot_path = BASELINE_DIR / f"backend-metrics-{timestamp:%Y%m%dT%H%M%SZ}.json"
    snapshot_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    print(json.dumps(metrics_payload, indent=2))
    print(f"\nWrote metrics snapshot to {snapshot_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
