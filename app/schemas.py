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
    priority: PriorityLevel | None = None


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


class RfcDraftRequest(BaseModel):
    """Payload for generating an RFC draft."""

    feature_name: str = Field(..., min_length=3, max_length=120)
    problem_statement: str = Field(..., min_length=15)
    proposal_count: int = Field(default=2, ge=1, le=3)


class RfcDraftResponse(BaseModel):
    """Structured sections returned by the RFC draft generator."""

    recommended_option: str
    summary: str
    background: str
    proposal: str
    alternatives: str
    impact: str
    risks: str
    open_questions: str
    decision_log: str
    timeline: str
    resources: str
