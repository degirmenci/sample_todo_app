#!/usr/bin/env python3
"""Collect backend quality signals to support OKR tracking."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from radon.complexity import cc_visit
from radon.metrics import mi_visit

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = REPO_ROOT / "app"
METRICS_DIR = REPO_ROOT / "metrics"


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    returncode: int


def run_command(command: list[str], *, check: bool) -> CommandResult:
    """Execute a command and optionally enforce a zero exit status."""
    process = subprocess.run(
        command,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
    )
    if check and process.returncode != 0:
        raise RuntimeError(
            f"Command {' '.join(command)} failed with exit code {process.returncode}\n"
            f"stdout:\n{process.stdout}\n\nstderr:\n{process.stderr}"
        )
    return CommandResult(
        stdout=process.stdout,
        stderr=process.stderr,
        returncode=process.returncode,
    )


def collect_lint_metrics() -> dict[str, Any]:
    """Capture Ruff violation counts."""
    result = run_command(
        ["ruff", "check", "app", "--exit-zero", "--output-format", "json"],
        check=False,
    )
    payload = json.loads(result.stdout or "[]")
    category_counts: dict[str, int] = {}
    for violation in payload:
        code: str = violation.get("code", "UNKNOWN")
        prefix = code[:2]
        category_counts[prefix] = category_counts.get(prefix, 0) + 1
    return {
        "tool": "ruff",
        "return_code": result.returncode,
        "total_violations": len(payload),
        "violations_by_prefix": category_counts,
    }


def collect_test_metrics(coverage_path: Path) -> dict[str, Any]:
    """Run pytest with coverage JSON reporting."""
    coverage_path.parent.mkdir(parents=True, exist_ok=True)
    result = run_command(
        [
            "pytest",
            "--maxfail=1",
            "--disable-warnings",
            f"--cov-report=json:{coverage_path}",
        ],
        check=True,
    )

    coverage_data = json.loads(coverage_path.read_text())
    try:
        coverage_path.unlink(missing_ok=True)
    except TypeError:  # pragma: no cover - Python <3.8 compatibility guard
        if coverage_path.exists():
            coverage_path.unlink()
    totals = coverage_data.get("totals", {})
    percent_covered = float(totals.get("percent_covered", 0.0))
    database_summary = (
        coverage_data.get("files", {})
        .get("app/database.py", {})
        .get("summary", {})
    )
    return {
        "tool": "pytest",
        "return_code": result.returncode,
        "tests_passed": result.returncode == 0,
        "percent_covered": percent_covered,
        "covered_lines": totals.get("covered_lines", 0),
        "num_statements": totals.get("num_statements", 0),
        "skipped": totals.get("num_statements", 0) - totals.get("covered_lines", 0),
        "database_percent_covered": float(database_summary.get("percent_covered", 0.0)),
    }


def collect_typecheck_metrics() -> dict[str, Any]:
    """Count mypy type-checking errors without failing the script."""
    result = run_command(
        [
            "mypy",
            "app",
            "--hide-error-context",
            "--hide-error-codes",
            "--no-pretty",
        ],
        check=False,
    )
    stdout_lines = result.stdout.splitlines()
    error_lines = [line for line in stdout_lines if ": error:" in line]
    summary_line = next((line for line in stdout_lines if line.startswith("Found ")), "")
    success = any(line.startswith("Success:") for line in stdout_lines)
    error_count = len(error_lines)
    if not success and not error_lines and result.returncode != 0:
        # Treat non-standard failures (e.g., configuration issues) as fatal.
        raise RuntimeError(
            "mypy returned a non-zero status without producing parseable errors.\n"
            f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
        )
    return {
        "tool": "mypy",
        "return_code": result.returncode,
        "success": success,
        "error_count": error_count,
        "errors": error_lines,
        "summary": summary_line or (stdout_lines[-1] if stdout_lines else ""),
    }


def collect_complexity_metrics() -> dict[str, Any]:
    """Generate maintainability and complexity statistics using Radon."""
    mi_scores: list[float] = []
    complex_blocks: list[dict[str, Any]] = []
    for py_file in APP_DIR.rglob("*.py"):
        source_text = py_file.read_text()
        try:
            mi_scores.append(mi_visit(source_text, True))
        except Exception as exc:  # pragma: no cover - defensive
            raise RuntimeError(f"Failed to compute maintainability for {py_file}") from exc
        for block in cc_visit(source_text):
            complexity = block.complexity
            if complexity > 7:
                complex_blocks.append(
                    {
                        "name": block.fullname,
                        "file": str(py_file.relative_to(REPO_ROOT)),
                        "complexity": complexity,
                        "lineno": block.lineno,
                    }
                )
    average_mi = mean(mi_scores) if mi_scores else 0.0
    worst_mi = min(mi_scores) if mi_scores else 0.0
    return {
        "tool": "radon",
        "average_mi": round(average_mi, 2),
        "worst_mi": round(worst_mi, 2),
        "high_complexity_blocks": complex_blocks,
        "high_complexity_count": len(complex_blocks),
    }


def build_metrics(output_path: Path | None) -> dict[str, Any]:
    """Collect all metrics and optionally persist them."""
    timestamp = datetime.now(UTC).isoformat()
    coverage_path = METRICS_DIR / "coverage.json"
    metrics = {
        "collected_at": timestamp,
        "lint": collect_lint_metrics(),
        "tests": collect_test_metrics(coverage_path),
        "types": collect_typecheck_metrics(),
        "complexity": collect_complexity_metrics(),
        "notes": "Refresh metrics via `uv run python scripts/collect_quality_metrics.py`.",
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(metrics, indent=2))
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect backend quality metrics.")
    parser.add_argument(
        "--output",
        type=Path,
        default=METRICS_DIR / "quality_metrics.json",
        help="Optional path to dump metrics as JSON.",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Do not write metrics to disk; print to stdout only.",
    )
    args = parser.parse_args()

    output_path: Path | None = None if args.no_write else args.output
    try:
        metrics = build_metrics(output_path)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1

    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
