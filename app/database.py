"""Database session handling for the todo application."""

from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

DEFAULT_DATABASE_URL = "sqlite:///./todo.db"

_engine: Engine | None = None


def get_engine() -> Engine:
    """Create (or reuse) the global database engine."""
    global _engine
    if _engine is None:
        database_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        _engine = create_engine(database_url, connect_args=connect_args)
    return _engine


def init_db() -> None:
    """Create database tables if they do not exist."""
    SQLModel.metadata.create_all(bind=get_engine())


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session per-request."""
    with Session(get_engine()) as session:
        yield session
