"""Collect baseline code-health metrics for the Todo backend.

This script analyzes the Python modules under ``app/`` and optionally runs the
test suite to capture execution time and code coverage. The resulting metrics
are written to stdout or an output JSON file.
"""

from __future__ import annotations

import argparse
import ast
import json
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_DIR = ROOT_DIR / "app"


@dataclass
class FunctionMetrics:
    """Holds per-function analysis results."""

    name: str
    module: str
    is_public: bool
    has_docstring: bool
    has_return_annotation: bool
    annotated_args: int
    total_args: int
    body_length: int
    branch_nodes: int


class FunctionCollector(ast.NodeVisitor):
    """AST visitor that collects metrics for each function."""

    def __init__(self, module_name: str):
        self.module_name = module_name
        self.results: list[FunctionMetrics] = []
        self._scope: list[str] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> Any:  # noqa: ANN401 (ast API)
        self._collect_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> Any:  # noqa: ANN401
        self._collect_function(node)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> Any:  # noqa: ANN401
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def _collect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        public = not node.name.startswith("_")
        docstring = ast.get_docstring(node) is not None

        total_args = len(node.args.args) + len(node.args.kwonlyargs)
        if node.args.vararg is not None:
            total_args += 1
        if node.args.kwarg is not None:
            total_args += 1

        annotated_args = sum(1 for arg in node.args.args if arg.annotation is not None)
        annotated_args += sum(1 for arg in node.args.kwonlyargs if arg.annotation is not None)
        if node.args.vararg is not None and node.args.vararg.annotation is not None:
            annotated_args += 1
        if node.args.kwarg is not None and node.args.kwarg.annotation is not None:
            annotated_args += 1

        body_length = getattr(node, "end_lineno", node.lineno) - node.lineno + 1
        branch_nodes = sum(
            isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp))
            for child in ast.walk(node)
        )

        qualified_name = ".".join(self._scope + [node.name]) if self._scope else node.name

        self.results.append(
            FunctionMetrics(
                name=qualified_name,
                module=self.module_name,
                is_public=public,
                has_docstring=docstring,
                has_return_annotation=node.returns is not None,
                annotated_args=annotated_args,
                total_args=total_args,
                body_length=body_length,
                branch_nodes=branch_nodes,
            )
        )


def iter_app_modules() -> list[tuple[str, Path]]:
    """Return module names and file paths under ``app/``."""
    modules: list[tuple[str, Path]] = []
    for path in APP_DIR.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        module = path.relative_to(APP_DIR).with_suffix("")
        modules.append((".".join(module.parts), path))
    return sorted(modules)


def analyze_functions() -> list[FunctionMetrics]:
    """Collect function metrics for all modules in the app package."""
    metrics: list[FunctionMetrics] = []
    for module_name, path in iter_app_modules():
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        collector = FunctionCollector(module_name)
        collector.visit(tree)
        metrics.extend(collector.results)
    return metrics


def collect_docstring_stats(functions: list[FunctionMetrics]) -> dict[str, Any]:
    """Compute docstring coverage statistics."""
    public_functions = [fn for fn in functions if fn.is_public]
    public_count = len(public_functions)
    documented_count = sum(fn.has_docstring for fn in public_functions)
    undocumented = [
        {"module": fn.module, "function": fn.name}
        for fn in public_functions
        if not fn.has_docstring
    ]
    coverage = documented_count / public_count if public_count else 1.0
    return {
        "public_function_count": public_count,
        "documented_function_count": documented_count,
        "docstring_coverage": round(coverage, 3),
        "undocumented_functions": undocumented,
    }


def collect_typing_stats(functions: list[FunctionMetrics]) -> dict[str, Any]:
    """Compute type-hint coverage statistics."""
    public_functions = [fn for fn in functions if fn.is_public]
    annotated_args = sum(fn.annotated_args for fn in public_functions)
    total_args = sum(fn.total_args for fn in public_functions)
    arg_coverage = annotated_args / total_args if total_args else 1.0
    return_coverage = (
        sum(fn.has_return_annotation for fn in public_functions) / len(public_functions)
        if public_functions
        else 1.0
    )
    missing_return = [
        {"module": fn.module, "function": fn.name}
        for fn in public_functions
        if not fn.has_return_annotation
    ]
    return {
        "typed_argument_ratio": round(arg_coverage, 3),
        "typed_return_ratio": round(return_coverage, 3),
        "missing_return_annotations": missing_return,
    }


def collect_complexity_stats(functions: list[FunctionMetrics]) -> dict[str, Any]:
    """Estimate function complexity via branch node counts."""
    branch_counts = [fn.branch_nodes for fn in functions if fn.is_public]
    average_branching = statistics.fmean(branch_counts) if branch_counts else 0.0
    high_complexity = [
        {"module": fn.module, "function": fn.name, "branch_nodes": fn.branch_nodes}
        for fn in functions
        if fn.is_public and fn.branch_nodes >= 5
    ]
    return {
        "average_branch_nodes": round(average_branching, 2),
        "functions_over_branch_threshold": high_complexity,
    }


def collect_ruff_metrics() -> dict[str, Any]:
    """Run ruff in JSON mode and summarize the findings."""
    commands = [
        ["ruff", "check", str(APP_DIR), "--output-format", "json"],
        [sys.executable, "-m", "ruff", "check", str(APP_DIR), "--output-format", "json"],
    ]
    for command in commands:
        try:
            result = subprocess.run(command, text=True, capture_output=True, check=False)
        except FileNotFoundError:
            continue
        if result.returncode != 0 and "No module named" in result.stderr:
            continue
        break
    else:  # pragma: no cover - defensive fallback
        return {"error": "Unable to execute ruff", "commands_tried": commands}

    if result.returncode not in (0, 1):
        return {
            "error": "ruff execution failed",
            "exit_code": result.returncode,
            "stderr": result.stderr.strip(),
        }
    findings = json.loads(result.stdout or "[]")
    return {
        "problem_count": len(findings),
        "has_findings": bool(findings),
    }


def collect_test_metrics(output_dir: Path) -> dict[str, Any]:
    """Run pytest with coverage and return execution metrics."""
    coverage_path = output_dir / "coverage.json"
    command = [
        sys.executable,
        "-m",
        "pytest",
        "--maxfail=1",
        "--disable-warnings",
        "-q",
        "--cov=app",
        f"--cov-report=json:{coverage_path}",
    ]
    start = time.perf_counter()
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
    except FileNotFoundError:
        return {
            "error": "pytest not available",
            "command": command,
        }
    duration = time.perf_counter() - start

    coverage_summary: dict[str, Any] = {}
    if coverage_path.exists():
        data = json.loads(coverage_path.read_text(encoding="utf-8"))
        totals = data.get("totals", {})
        file_summaries = {}
        for filename, info in data.get("files", {}).items():
            if not filename.startswith("app/"):
                continue
            summary = info.get("summary", {})
            file_summaries[filename] = {
                "percent_covered": summary.get("percent_covered"),
                "missing_lines": info.get("missing_lines", []),
            }

        coverage_summary = {
            "covered_lines": totals.get("covered_lines"),
            "num_statements": totals.get("num_statements"),
            "percent_covered": totals.get("percent_covered"),
            "files": file_summaries,
        }
        coverage_path.unlink()

    return {
        "exit_code": result.returncode,
        "duration_seconds": round(duration, 2),
        "coverage": coverage_summary,
        "stderr": result.stderr.strip(),
    }


def build_metrics(include_tests: bool) -> dict[str, Any]:
    """Aggregate all collected metrics into a single payload."""
    functions = analyze_functions()

    metrics: dict[str, Any] = {
        "docstrings": collect_docstring_stats(functions),
        "typing": collect_typing_stats(functions),
        "complexity": collect_complexity_stats(functions),
        "lint": collect_ruff_metrics(),
    }

    if include_tests:
        output_dir = ROOT_DIR / "metrics"
        output_dir.mkdir(exist_ok=True)
        metrics["tests"] = collect_test_metrics(output_dir)

    return metrics


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Collect code health metrics.")
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write metrics as JSON.",
    )
    parser.add_argument(
        "--include-tests",
        action="store_true",
        help="Run pytest with coverage to capture runtime and coverage metrics.",
    )
    return parser.parse_args()


def main() -> None:
    """Execute the CLI."""
    args = parse_args()
    metrics = build_metrics(include_tests=args.include_tests)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    else:
        print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
