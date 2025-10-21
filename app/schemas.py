"""Pydantic schemas for request and response models."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .models import PriorityLevel


class TodoBase(BaseModel):
    """Base attributes shared by create and update operations."""

    title: str = Field(..., min_length=1, max_length=120)
    description: str | None = None


class TodoCreate(TodoBase):
    """Payload for creating a todo."""

    priority: PriorityLevel = Field(default=PriorityLevel.medium)
    is_completed: bool = Field(default=False)


class TodoUpdate(BaseModel):
    """Payload for partially updating a todo."""

    title: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = None
    is_completed: bool | None = None
    priority: PriorityLevel | str | None = None


class TodoRead(BaseModel):
    """Response model for todo details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None = None
    is_completed: bool
    priority: PriorityLevel
    created_at: datetime
    updated_at: datetime
