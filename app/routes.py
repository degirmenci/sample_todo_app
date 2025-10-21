"""API route definitions for todo operations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from .database import get_session
from .models import PriorityLevel, Todo
from .schemas import TodoCreate, TodoRead, TodoUpdate

router = APIRouter(prefix="/todos", tags=["todos"])

SessionDep = Annotated[Session, Depends(get_session)]
CompletionFilter = Annotated[bool | None, Query()]
PriorityFilter = Annotated[PriorityLevel | None, Query()]


def _get_todo_or_404(todo_id: UUID, session: Session) -> Todo:
    todo = session.get(Todo, todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Todo not found")
    return todo


@router.post(
    "",
    response_model=TodoRead,
    status_code=status.HTTP_201_CREATED,
)
def create_todo(payload: TodoCreate, session: SessionDep) -> Todo:
    todo = Todo(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        is_completed=payload.is_completed,
    )
    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo


@router.get("", response_model=list[TodoRead])
def list_todos(
    session: SessionDep,
    is_completed: CompletionFilter = None,
    priority: PriorityFilter = None,
) -> list[Todo]:
    statement = select(Todo)
    if is_completed is not None:
        statement = statement.where(Todo.is_completed == is_completed)
    if priority is not None:
        statement = statement.where(Todo.priority == priority)
    return session.exec(statement).all()


@router.get("/{todo_id}", response_model=TodoRead)
def get_todo(todo_id: UUID, session: SessionDep) -> Todo:
    return _get_todo_or_404(todo_id, session)


@router.patch("/{todo_id}", response_model=TodoRead)
def update_todo(todo_id: UUID, payload: TodoUpdate, session: SessionDep) -> Todo:
    todo = _get_todo_or_404(todo_id, session)

    updated_fields = payload.model_dump(exclude_unset=True)

    if "priority" in updated_fields:
        priority_value = updated_fields["priority"]
        if priority_value is not None:
            try:
                normalized_priority = PriorityLevel(priority_value)
            except ValueError as exc:
                allowed_values = ", ".join(level.value for level in PriorityLevel)
                detail = (
                    f"Unsupported priority '{priority_value}'. "
                    f"Allowed values: {allowed_values}."
                )
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
            updated_fields["priority"] = normalized_priority

    for field_name, value in updated_fields.items():
        setattr(todo, field_name, value)

    todo.updated_at = datetime.now(UTC)

    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo


@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_todo(todo_id: UUID, session: SessionDep) -> None:
    todo = _get_todo_or_404(todo_id, session)
    session.delete(todo)
    session.commit()


@router.post("/{todo_id}/complete", response_model=TodoRead)
def complete_todo(todo_id: UUID, session: SessionDep) -> Todo:
    todo = _get_todo_or_404(todo_id, session)
    todo.is_completed = True
    todo.updated_at = datetime.now(UTC)
    session.add(todo)
    session.commit()
    session.refresh(todo)
    return todo
