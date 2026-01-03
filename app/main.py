"""Application entry point and FastAPI factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import init_db
from .instrumentation import MaintainabilityMiddleware, metrics_router
from .routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan hook to prepare application resources."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(title="Todo API", version="0.1.0", lifespan=lifespan)

    app.add_middleware(MaintainabilityMiddleware)
    app.include_router(router)
    app.include_router(metrics_router)
    return app


app = create_app()
