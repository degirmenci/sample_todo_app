"""Integration tests for todo endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import PriorityLevel, Todo


def test_create_todo_success(client: TestClient) -> None:
    response = client.post(
        "/todos",
        json={
            "title": "Write documentation",
            "description": "Keep it concise",
            "priority": PriorityLevel.high.value,
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["title"] == "Write documentation"
    assert payload["description"] == "Keep it concise"
    assert payload["priority"] == PriorityLevel.high.value
    assert payload["is_completed"] is False
    assert "id" in payload


def test_get_todo_returns_created_item(client: TestClient) -> None:
    created = client.post("/todos", json={"title": "Read specs"}).json()

    response = client.get(f"/todos/{created['id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == created["id"]
    assert payload["title"] == "Read specs"


def test_list_todos_supports_completion_filter(client: TestClient) -> None:
    client.post("/todos", json={"title": "Plan sprint"})
    client.post("/todos", json={"title": "Ship release", "is_completed": True})

    response = client.get("/todos", params={"is_completed": True})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["title"] == "Ship release"
    assert payload[0]["is_completed"] is True


def test_list_todos_supports_priority_filter(client: TestClient) -> None:
    client.post("/todos", json={"title": "Refactor", "priority": PriorityLevel.low.value})
    client.post("/todos", json={"title": "Fix critical bug", "priority": PriorityLevel.high.value})

    response = client.get("/todos", params={"priority": PriorityLevel.high.value})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["title"] == "Fix critical bug"
    assert payload[0]["priority"] == PriorityLevel.high.value


def test_update_todo_partial_fields(client: TestClient) -> None:
    created = client.post(
        "/todos",
        json={
            "title": "Polish readme",
            "description": "Initial draft",
            "priority": PriorityLevel.medium.value,
        },
    ).json()

    response = client.patch(
        f"/todos/{created['id']}",
        json={
            "title": "Polish README",
            "description": None,
            "priority": PriorityLevel.low.value,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["title"] == "Polish README"
    assert payload["description"] is None
    assert payload["priority"] == PriorityLevel.low.value


def test_complete_todo_marks_item_done(client: TestClient) -> None:
    created = client.post("/todos", json={"title": "Write unit tests"}).json()

    response = client.post(f"/todos/{created['id']}/complete")

    assert response.status_code == 200
    payload = response.json()
    assert payload["is_completed"] is True


def test_delete_todo_removes_record(client: TestClient, db_session: Session) -> None:
    created = client.post("/todos", json={"title": "Archive notes"}).json()
    todo_id = UUID(created["id"])

    response = client.delete(f"/todos/{created['id']}")

    assert response.status_code == 204
    assert db_session.get(Todo, todo_id) is None


def test_get_missing_todo_returns_404(client: TestClient) -> None:
    response = client.get("/todos/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["detail"] == "Todo not found"


def test_create_todo_rejects_invalid_title(client: TestClient) -> None:
    response = client.post("/todos", json={"title": ""})

    assert response.status_code == 422


def test_create_todo_rejects_invalid_priority(client: TestClient) -> None:
    response = client.post("/todos", json={"title": "Invalid priority", "priority": "urgent"})

    assert response.status_code == 422
