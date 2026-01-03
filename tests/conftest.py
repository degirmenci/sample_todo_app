"""Shared pytest fixtures for FastAPI todo integration tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import database
from app.main import create_app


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
    """Expose a TestClient with the overridden dependencies."""
    with TestClient(app_instance) as test_client:
        yield test_client


@pytest.fixture()
def db_session(engine: Engine) -> Iterator[Session]:
    """Give tests direct access to the database for assertions."""
    with Session(engine) as session:
        yield session
