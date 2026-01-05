#!/usr/bin/env python3
"""Collect backend quality metrics for baseline tracking."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "reports"
REPORTS_DIR.mkdir(exist_ok=True)
OBJECTIVE_BASELINE_PATH = REPORTS_DIR / "backend_quality_baseline.json"


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    returncode: int


def _run_module(module: str, *args: str, check: bool = True) -> CommandResult:
    """Execute a Python module in a subprocess and capture output."""
    process = subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if check and process.returncode not in (0, 1):
        raise RuntimeError(
            f"Command `{module} {' '.join(args)}` failed with code {process.returncode}\n"
            f"{process.stdout}\n{process.stderr}"
        )
    return CommandResult(process.stdout, process.stderr, process.returncode)


def _collect_lint() -> dict[str, Any]:
    result = _run_module("ruff", "check", "app", "tests", "--output-format", "json")
    violations: list[dict[str, Any]] = []
    if result.stdout.strip():
        violations = json.loads(result.stdout)
    code_counts: dict[str, int] = {}
    for violation in violations:
        code = violation.get("code", "UNKNOWN")
        code_counts[code] = code_counts.get(code, 0) + 1
    return {
        "violations": len(violations),
        "violation_codes": code_counts,
    }


def _collect_complexity() -> dict[str, Any]:
    result = _run_module("radon", "cc", "app", "-j", "-s")
    data = json.loads(result.stdout or "{}")
    complexities: list[float] = []
    top_offenders: list[dict[str, Any]] = []
    for file_path, blocks in data.items():
        for block in blocks:
            complexity = float(block.get("complexity", 0))
            complexities.append(complexity)
            top_offenders.append(
                {
                    "name": block.get("name"),
                    "complexity": complexity,
                    "rank": block.get("rank"),
                    "file": file_path,
                }
            )
    top_offenders.sort(key=lambda item: item["complexity"], reverse=True)
    threshold = 5
    above_threshold = sum(1 for value in complexities if value > threshold)
    count = len(complexities)
    average = sum(complexities) / count if count else 0.0
    return {
        "functions_analyzed": count,
        "average_complexity": round(average, 2),
        "over_threshold": above_threshold,
        "threshold": threshold,
        "top_functions": top_offenders[:5],
    }


def _collect_maintainability() -> dict[str, Any]:
    result = _run_module("radon", "mi", "app", "-j")
    data = json.loads(result.stdout or "{}")
    scores: list[float] = []
    file_scores: list[dict[str, Any]] = []
    for file_path, payload in data.items():
        if isinstance(payload, dict):
            value = float(payload.get("mi", 0.0))
            rank = payload.get("rank", "")
        else:
            value = float(payload)
            rank = ""
        scores.append(value)
        file_scores.append({"file": file_path, "mi": round(value, 2), "rank": rank})
    file_scores.sort(key=lambda item: item["mi"])
    average = sum(scores) / len(scores) if scores else 0.0
    return {
        "files_analyzed": len(scores),
        "average_mi": round(average, 2),
        "lowest_files": file_scores[:5],
    }


def _collect_type_checking() -> dict[str, Any]:
    result = _run_module(
        "mypy",
        "--hide-error-context",
        "--config-file",
        str(REPO_ROOT / "pyproject.toml"),
        "--strict",
        "app",
        check=False,
    )
    error_count = 0
    summary_line = ""
    for line in result.stdout.splitlines():
        if line.startswith("Found ") and " error" in line:
            summary_line = line.strip()
            parts = line.split()
            if len(parts) >= 2:
                try:
                    error_count = int(parts[1])
                except ValueError:
                    error_count = 0
            break
    sample_errors = [
        line.strip() for line in result.stdout.splitlines() if ":" in line
    ][:5]
    return {
        "error_count": error_count,
        "summary": summary_line or "No issues reported.",
        "sample": sample_errors,
    }


def _collect_docstrings() -> dict[str, Any]:
    result = _run_module(
        "interrogate.__main__",
        "app",
        "--config",
        str(REPO_ROOT / "pyproject.toml"),
        "--fail-under",
        "0",
        "-v",
    )
    coverage = 0.0
    missing = 0
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if "actual:" in stripped:
            fragment = stripped.split("actual:", maxsplit=1)[1]
            percent_text = fragment.split("%", maxsplit=1)[0].strip()
            try:
                coverage = float(percent_text)
            except ValueError:
                coverage = 0.0
        if stripped.startswith("| TOTAL"):
            parts = [part.strip() for part in stripped.split("|") if part.strip()]
            if len(parts) >= 3:
                try:
                    missing = int(parts[2])
                except ValueError:
                    missing = 0
    return {
        "coverage": coverage,
        "missing_count": missing,
    }


def _collect_tests() -> dict[str, Any]:
    coverage_path = REPORTS_DIR / "coverage.json"
    result = _run_module(
        "pytest",
        "--override-ini",
        "addopts=",
        "--cov=app",
        "--cov-report",
        f"json:{coverage_path}",
        "--cov-report",
        "term",
        "-q",
        check=False,
    )
    percent_covered = 0.0
    module_coverage: dict[str, float] = {}
    module_missing: dict[str, int] = {}
    if coverage_path.exists():
        coverage_data = json.loads(coverage_path.read_text())
        totals = coverage_data.get("totals", {})
        percent_covered = float(totals.get("percent_covered", 0.0))
        files = coverage_data.get("files", {})
        tracked = [
            "app/database.py",
            "app/routes.py",
            "app/main.py",
        ]
        for module_name in tracked:
            summary = files.get(module_name, {}).get("summary")
            if summary:
                module_coverage[module_name] = round(summary.get("percent_covered", 0.0), 2)
                module_missing[module_name] = int(summary.get("missing_lines", 0))
        coverage_path.unlink()
    return {
        "status_code": result.returncode,
        "coverage": round(percent_covered, 2),
        "module_coverage": module_coverage,
        "module_missing": module_missing,
    }


def _get_file_score(entries: list[dict[str, Any]], file_name: str) -> dict[str, Any]:
    for entry in entries:
        if entry.get("file") == file_name:
            return entry
    return {}


def _build_objective_baseline(
    metrics: dict[str, Any], timestamp: str
) -> dict[str, Any]:
    lint_metrics = metrics.get("lint", {})
    complexity_metrics = metrics.get("complexity", {})
    maintainability_metrics = metrics.get("maintainability", {})
    type_metrics = metrics.get("type_checking", {})
    doc_metrics = metrics.get("docstrings", {})
    tests_metrics = metrics.get("tests", {})

    maintainability_scores: list[dict[str, Any]] = maintainability_metrics.get(
        "lowest_files", []
    )
    routes_score = _get_file_score(maintainability_scores, "app/routes.py")
    schemas_score = _get_file_score(maintainability_scores, "app/schemas.py")

    top_functions: list[dict[str, Any]] = complexity_metrics.get("top_functions", [])
    max_complexity = max(
        (float(item.get("complexity", 0.0)) for item in top_functions), default=0.0
    )

    module_coverage: dict[str, Any] = tests_metrics.get("module_coverage", {})
    module_missing: dict[str, Any] = tests_metrics.get("module_missing", {})
    database_coverage = float(module_coverage.get("app/database.py", 0.0))
    database_missing = int(module_missing.get("app/database.py", 0))

    return {
        "generated_at": timestamp,
        "signals": {
            "lint_guardrail": {
                "metric": "lint.violations",
                "collector": {
                    "type": "python-module",
                    "command": "uv run --group dev ruff check app tests --output-format json",
                },
                "baseline": {
                    "value": int(lint_metrics.get("violations", 0)),
                    "unit": "violations",
                    "violation_codes": lint_metrics.get("violation_codes", {}),
                },
            },
            "type_safety": {
                "metric": "type_checking.error_count",
                "collector": {
                    "type": "python-module",
                    "command": (
                        "uv run --group dev mypy --hide-error-context --strict app"
                    ),
                },
                "baseline": {
                    "value": int(type_metrics.get("error_count", 0)),
                    "unit": "errors",
                    "summary": type_metrics.get("summary", ""),
                    "sample_errors": type_metrics.get("sample", []),
                },
            },
            "docstring_coverage": {
                "metric": "docstrings.coverage",
                "collector": {
                    "type": "python-module",
                    "command": (
                        "uv run --group dev interrogate app "
                        "--config pyproject.toml --fail-under 0 -v"
                    ),
                },
                "baseline": {
                    "value": float(doc_metrics.get("coverage", 0.0)),
                    "unit": "percent",
                    "missing_count": int(doc_metrics.get("missing_count", 0)),
                },
            },
            "maintainability_routes": {
                "metric": "maintainability.mi",
                "collector": {
                    "type": "python-module",
                    "command": "uv run --group dev radon mi app/routes.py -j",
                },
                "baseline": {
                    "value": float(routes_score.get("mi", 0.0)),
                    "unit": "mi",
                    "rank": routes_score.get("rank", ""),
                },
            },
            "maintainability_schemas": {
                "metric": "maintainability.mi",
                "collector": {
                    "type": "python-module",
                    "command": "uv run --group dev radon mi app/schemas.py -j",
                },
                "baseline": {
                    "value": float(schemas_score.get("mi", 0.0)),
                    "unit": "mi",
                    "rank": schemas_score.get("rank", ""),
                },
            },
            "complexity_guardrail": {
                "metric": "complexity.max",
                "collector": {
                    "type": "python-module",
                    "command": "uv run --group dev radon cc app -j -s",
                },
                "baseline": {
                    "highest_observed": max_complexity,
                    "average_complexity": float(
                        complexity_metrics.get("average_complexity", 0.0)
                    ),
                    "functions_analyzed": int(
                        complexity_metrics.get("functions_analyzed", 0)
                    ),
                    "unit": "cc score",
                    "over_threshold": int(
                        complexity_metrics.get("over_threshold", 0)
                    ),
                    "threshold": float(complexity_metrics.get("threshold", 0.0)),
                },
            },
            "database_coverage": {
                "metric": "tests.module_coverage",
                "collector": {
                    "type": "python-module",
                    "command": (
                        "uv run --group dev pytest --override-ini addopts= "
                        "--cov=app --cov-report term --cov-report json:reports/coverage.json"
                    ),
                },
                "baseline": {
                    "value": round(database_coverage, 2),
                    "unit": "percent",
                    "missing_lines": database_missing,
                },
            },
            "overall_test_coverage": {
                "metric": "tests.coverage",
                "collector": {
                    "type": "python-module",
                    "command": (
                        "uv run --group dev pytest --override-ini addopts= "
                        "--cov=app --cov-report term --cov-report json:reports/coverage.json"
                    ),
                },
                "baseline": {
                    "value": float(tests_metrics.get("coverage", 0.0)),
                    "unit": "percent",
                    "status_code": int(tests_metrics.get("status_code", 0)),
                },
            },
        },
    }


def main() -> int:
    metrics = {
        "lint": _collect_lint(),
        "complexity": _collect_complexity(),
        "maintainability": _collect_maintainability(),
        "type_checking": _collect_type_checking(),
        "docstrings": _collect_docstrings(),
        "tests": _collect_tests(),
    }
    timestamp = datetime.now(UTC).isoformat()
    payload = {
        "generated_at": timestamp,
        "metrics": metrics,
    }
    output_path = REPORTS_DIR / "quality_metrics.json"
    output_path.write_text(json.dumps(payload, indent=2))
    print(f"Wrote quality metrics to {output_path}")
    baseline_payload = _build_objective_baseline(metrics, timestamp)
    OBJECTIVE_BASELINE_PATH.write_text(json.dumps(baseline_payload, indent=2))
    print(f"Wrote objective baseline to {OBJECTIVE_BASELINE_PATH}")
    for key, value in metrics.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
