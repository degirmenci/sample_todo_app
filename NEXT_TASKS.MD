# Agent Tasks

This repository is ready for multi-agent collaboration. Each task below includes the required context so contributors can deliver value independently.

## SWE Task: Strengthen GET `/todos/{id}` Coverage

- **Background**: Current tests cover the happy path for retrieving a todo, but we lack regression coverage for serialization details and 404 handling nuances.
- **Acceptance Criteria**:
  - Add or update tests in `tests/test_todos.py` asserting datetime serialization format and field completeness for the `GET /todos/{id}` response.
  - Introduce a regression test validating that unknown UUIDs return the documented 404 payload.
  - Tests must pass with `uv run pytest`.
- **Suggested Prompts**: “Add serialization assertions for GET /todos/{id}” or “Extend todo retrieval tests with edge cases.”
- **Expected Deliverables**: Pull request updating `tests/test_todos.py` (and supporting fixtures if needed) with passing CI evidence.

## SWE Task: Extend PATCH Endpoint Priority Handling

- **Background**: PATCH already supports priority changes, but we want explicit validation around invalid transitions to prevent regressions.
- **Acceptance Criteria**:
  - Enhance route logic (likely `app/routes.py`) to guard against unsupported priority strings with descriptive errors.
  - Add pytest coverage for successful updates and failure cases.
  - Ensure linting via `uv run ruff check .` remains clean.
- **Suggested Prompts**: “Harden priority updates in PATCH /todos/{id}” or “Add validation for todo priority changes.”
- **Expected Deliverables**: Pull request touching `app/routes.py` and `tests/test_todos.py`, with updated documentation if behavior changes.

## SWE Task: Implement Substring Title Filtering

- **Background**: Users want to filter todos by title keywords alongside existing filters.
- **Acceptance Criteria**:
  - Introduce a new optional query parameter (e.g., `search`) on `GET /todos` supporting case-insensitive substring filtering.
  - Update or add tests capturing combined filters (priority + search).
  - Reflect the new parameter in the README API reference.
- **Suggested Prompts**: “Implement search query for todo listing” or “Support substring filtering on GET /todos.”
- **Expected Deliverables**: Pull request updating `app/routes.py`, relevant schemas if needed, tests, and README documentation.

## PM Task: Author Bulk Update API Design Doc

- **Background**: Stakeholders requested a bulk update endpoint to toggle statuses in batches; we need a plan before engineering begins.
- **Acceptance Criteria**:
  - Draft a design document outlining problem statement, proposed API contract, data model impact, validation rules, and open questions.
  - Include success metrics and rollout considerations.
  - Store the doc at `docs/bulk-update-design.md`.
- **Suggested Prompts**: “Write design doc for todo bulk update endpoint” or “Outline API proposal for batch completion.”
- **Expected Deliverables**: Markdown design doc committed under `docs/` with peer-review checklist section.

## PM Task: Create End-User Quickstart Guide

- **Background**: Customer success teams need a concise onboarding guide for external API consumers.
- **Acceptance Criteria**:
  - Author a Markdown guide covering setup, authentication assumptions (or lack thereof), sample curl commands, and troubleshooting tips.
  - Place the guide at `docs/quickstart.md`.
  - Ensure instructions align with the current README.
- **Suggested Prompts**: “Draft quickstart guide for todo API consumers” or “Create API onboarding instructions.”
- **Expected Deliverables**: Markdown document in `docs/` suitable for publication, reviewed for clarity and accuracy.
