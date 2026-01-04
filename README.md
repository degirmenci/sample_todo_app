# Sample Todo App

<CI_BADGE_PLACEHOLDER>

FastAPI-powered todo API backed by SQLite and SQLModel. The service offers fully validated CRUD endpoints complete with filtering, partial updates, and completion workflows.

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (package and workflow manager)

## Setup

1. Install dependencies (app + dev tooling):
   ```bash
   uv sync --dev
   ```
2. Run the API locally with auto-reload:
   ```bash
   uv run uvicorn app.main:app --reload
   ```
   By default the service stores data in `todo.db` in the project root.

## Quality Checks

- Lint: `uv run ruff check .`
- Format (optional): `uv run ruff format .`
- Tests (includes coverage): `uv run pytest`

## API Reference

### Create Todo

- **POST** `/todos`
- **Request**:
  ```json
  {
    "title": "Write docs",
    "description": "Keep it concise",
    "priority": "high",
    "is_completed": false
  }
  ```
- **Response** `201`:
  ```json
  {
    "id": "0f8fad5b-d9cb-469f-a165-70867728950e",
    "title": "Write docs",
    "description": "Keep it concise",
    "priority": "high",
    "is_completed": false,
    "created_at": "2024-01-01T12:00:00Z",
    "updated_at": "2024-01-01T12:00:00Z"
  }
  ```

### List Todos

- **GET** `/todos`
- Optional query params: `is_completed=true|false`, `priority=low|medium|high`
- Response `200`: array of todo objects.

### Get Todo

- **GET** `/todos/{todo_id}`
- Returns `404` if the UUID does not exist.

### Update Todo

- **PATCH** `/todos/{todo_id}`
- Body accepts any subset of: `title`, `description`, `is_completed`, `priority`.

### Delete Todo

- **DELETE** `/todos/{todo_id}` → `204` with empty body.

### Complete Todo

- **POST** `/todos/{todo_id}/complete` → Marks todo as complete and returns updated resource.

### Generate RFC Draft

- **POST** `/todos/skills/rfc-draft`
- **Request**:
  ```json
  {
    "feature_name": "Skill Version Compare",
    "problem_statement": "Operators can't detect regressions across skill versions quickly.",
    "proposal_count": 2
  }
  ```
- **Response** `200`:
  ```json
  {
    "recommended_option": "Instrumented Comparison Dashboards",
    "summary": "...",
    "background": "...",
    "proposal": "...",
    "alternatives": "...",
    "impact": "...",
    "risks": "...",
    "open_questions": "...",
    "decision_log": "...",
    "timeline": "...",
    "resources": "..."
  }
  ```

## Smoke Test Checklist

1. `uv sync --dev`
2. `uv run uvicorn app.main:app --reload`
3. Create a todo via `curl -X POST http://localhost:8000/todos -H "Content-Type: application/json" -d '{"title": "Smoke"}'`
4. Confirm listing with `curl http://localhost:8000/todos`
5. Run quality gates: `uv run ruff check . && uv run pytest`

## Project Structure

```
.
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── routes.py
│   └── schemas.py
├── tests/
│   ├── __init__.py
│   └── test_todos.py
├── AGENTS.MD
├── LICENSE
├── README.md
├── pyproject.toml
└── .github/workflows/ci.yml
├── NEXT_TASKS.MD
```

## CI

Automated checks run via GitHub Actions (`.github/workflows/ci.yml`) performing dependency sync, linting, and tests on each push and pull request.
