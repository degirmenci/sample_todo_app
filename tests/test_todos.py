"""Integration tests for todo endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
import re
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import database
from app.main import create_app
from app.models import PriorityLevel, Todo


@pytest.fixture()
def engine() -> Iterator[Engine]:
    """Provide an in-memory SQLite engine shared across a test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)
    previous_engine = database._engine  # type: ignore[attr-defined]
    database._engine = test_engine  # type: ignore[attr-defined]
    try:
        yield test_engine
    finally:
        database._engine = previous_engine  # type: ignore[attr-defined]
        SQLModel.metadata.drop_all(test_engine)
        test_engine.dispose()


@pytest.fixture()
def app_instance(engine: Engine) -> Iterator[FastAPI]:
    """Build a FastAPI app wired to the in-memory database."""
    app = create_app()

    def override_get_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[database.get_session] = override_get_session
    try:
        yield app
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def client(app_instance: FastAPI) -> Iterator[TestClient]:
    """Exposes a TestClient with the overridden dependencies."""
    with TestClient(app_instance) as test_client:
        yield test_client


@pytest.fixture()
def db_session(engine: Engine) -> Iterator[Session]:
    """Give tests direct access to the database for assertions."""
    with Session(engine) as session:
        yield session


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


def _assert_timestamp_format(timestamp: str) -> None:
    """Validate timestamp strings adhere to the documented ISO 8601 format."""
    timestamp_pattern = re.compile(
        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?$"
    )
    assert timestamp_pattern.match(timestamp), f"Unexpected timestamp format: {timestamp}"
    normalized = timestamp.replace("Z", "+00:00")
    # datetime.fromisoformat handles offsets and bare UTC timestamps interchangeably.
    datetime.fromisoformat(normalized)


def test_get_todo_returns_complete_payload(client: TestClient) -> None:
    created = client.post(
        "/todos",
        json={
            "title": "Read specs",
            "description": "Document expectations",
            "priority": PriorityLevel.high.value,
        },
    ).json()

    response = client.get(f"/todos/{created['id']}")

    assert response.status_code == 200
    payload = response.json()
    expected_fields = {
        "id",
        "title",
        "description",
        "is_completed",
        "priority",
        "created_at",
        "updated_at",
    }
    assert set(payload) == expected_fields
    assert payload["id"] == created["id"]
    assert payload["title"] == "Read specs"
    assert payload["description"] == "Document expectations"
    assert payload["priority"] == PriorityLevel.high.value
    assert payload["is_completed"] is False
    for timestamp_field in ("created_at", "updated_at"):
        _assert_timestamp_format(payload[timestamp_field])
    # Confirm timestamps survive round-trip parsing.
    first_seen = datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    second_seen = datetime.fromisoformat(payload["updated_at"].replace("Z", "+00:00"))
    assert second_seen >= first_seen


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


def test_get_missing_todo_returns_documented_payload(client: TestClient) -> None:
    response = client.get(f"/todos/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Todo not found"}


def test_create_todo_rejects_invalid_title(client: TestClient) -> None:
    response = client.post("/todos", json={"title": ""})

    assert response.status_code == 422


def test_create_todo_rejects_invalid_priority(client: TestClient) -> None:
    response = client.post("/todos", json={"title": "Invalid priority", "priority": "urgent"})

    assert response.status_code == 422
