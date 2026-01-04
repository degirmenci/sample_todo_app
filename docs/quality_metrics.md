# Backend Quality Instrumentation

This repo lacks workflow permissions to automate the new quality gates, so we rely on a local runner or ad-hoc CLI execution until the GitHub token gains the `workflow` scope.

## Manual Runbook

1. Install dependencies once:
   ```bash
   uv sync --dev
   ```
2. Run the aggregator script whenever baseline or trend data is needed:
   ```bash
   uv run python scripts/collect_quality_metrics.py
   ```
   The script executes Ruff, pytest (with coverage), mypy, and Radon, then writes the aggregated payload to `metrics/quality_metrics.json` and prints it to the terminal.
3. Share results by committing the JSON file or attaching it to the tracking issue. Until workflows are restored, schedule a weekly reminder in your team calendar to capture the latest snapshot.

## Signals Captured

- **Lint debt** via Ruff violation counts, including a breakdown by rule prefix.
- **Test reliability** via pytest exit status and coverage percentage from coverage.py.
- **Static typing health** via mypy error counts and summary output.
- **Maintainability** via Radon maintainability index averages and a list of high-complexity call sites (complexity score > 7).

## Dependencies & Access

- No external services or credentials are required; everything runs locally.
- The script needs CPU and filesystem access to write into `metrics/`.
- When GitHub workflow permissions are enabled again, plug the script into CI by invoking the same command in the pipeline.
