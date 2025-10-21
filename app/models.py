"""Database models for the todo application."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel


class PriorityLevel(str, Enum):
    """Enumerates allowed priority levels."""

    low = "low"
    medium = "medium"
    high = "high"


def utc_now() -> datetime:
    """Return the current timestamp in UTC."""
    return datetime.now(UTC)


class Todo(SQLModel, table=True):
    """SQLModel definition for a todo item."""

    id: UUID = Field(default_factory=uuid4, primary_key=True, nullable=False)
    title: str = Field(max_length=120, nullable=False)
    description: str | None = Field(default=None)
    is_completed: bool = Field(default=False, nullable=False)
    priority: PriorityLevel = Field(default=PriorityLevel.medium, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)
