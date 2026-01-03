"""Maintainability-focused instrumentation utilities."""

from __future__ import annotations

import time
from collections import Counter
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from fastapi import APIRouter
from sqlalchemy import event
from sqlalchemy.engine import Engine
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


@dataclass
class RequestContext:
    """Holds per-request timing data while middleware executes."""

    method: str
    route: str
    start_time: float
    token: Token | None = None
    query_durations_ms: list[float] = field(default_factory=list)
    finished: bool = False


_request_state: ContextVar[RequestContext | None] = ContextVar(
    "maintainability_request_state",
    default=None,
)


@dataclass
class EndpointMetrics:
    """Aggregated request and query statistics for a single endpoint."""

    request_count: int = 0
    total_duration_ms: float = 0.0
    max_duration_ms: float = 0.0
    total_query_count: int = 0
    max_query_count: int = 0
    total_query_duration_ms: float = 0.0
    max_query_duration_ms: float = 0.0
    status_code_counts: Counter[int] = field(default_factory=Counter)


class MaintainabilityMetrics:
    """Collects request and database query measurements at runtime."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._endpoint_metrics: dict[tuple[str, str], EndpointMetrics] = {}
        self._request_count = 0
        self._db_query_count = 0
        self._total_request_duration_ms = 0.0
        self._total_db_query_duration_ms = 0.0
        self._last_reset = time.time()

    def reset(self) -> None:
        """Clear recorded metrics, establishing a new baseline."""
        with self._lock:
            self._endpoint_metrics.clear()
            self._request_count = 0
            self._db_query_count = 0
            self._total_request_duration_ms = 0.0
            self._total_db_query_duration_ms = 0.0
            self._last_reset = time.time()

    def start_request(self, method: str, route: str) -> RequestContext:
        """Begin tracking a request for instrumentation."""
        context = RequestContext(method=method, route=route, start_time=time.perf_counter())
        token = _request_state.set(context)
        context.token = token
        return context

    def record_query(self, duration_ms: float) -> None:
        """Append a captured query measurement to the active request context."""
        context = _request_state.get()
        if context is None or context.finished:
            return
        context.query_durations_ms.append(duration_ms)

    def finish_request(self, context: RequestContext, status_code: int) -> None:
        """Persist aggregated statistics for a completed request."""
        if context.finished:
            return

        duration_ms = (time.perf_counter() - context.start_time) * 1000
        query_count = len(context.query_durations_ms)
        total_query_time_ms = sum(context.query_durations_ms)
        max_query_duration_ms = max(context.query_durations_ms, default=0.0)

        with self._lock:
            endpoint_key = (context.method, context.route)
            endpoint_metrics = self._endpoint_metrics.setdefault(endpoint_key, EndpointMetrics())
            endpoint_metrics.request_count += 1
            endpoint_metrics.total_duration_ms += duration_ms
            endpoint_metrics.max_duration_ms = max(endpoint_metrics.max_duration_ms, duration_ms)
            endpoint_metrics.total_query_count += query_count
            endpoint_metrics.max_query_count = max(endpoint_metrics.max_query_count, query_count)
            endpoint_metrics.total_query_duration_ms += total_query_time_ms
            endpoint_metrics.max_query_duration_ms = max(
                endpoint_metrics.max_query_duration_ms,
                max_query_duration_ms,
            )
            endpoint_metrics.status_code_counts[status_code] += 1

            self._request_count += 1
            self._db_query_count += query_count
            self._total_request_duration_ms += duration_ms
            self._total_db_query_duration_ms += total_query_time_ms

        context.finished = True
        if context.token is not None:
            _request_state.reset(context.token)
            context.token = None

    def snapshot(self) -> dict[str, Any]:
        """Return a serialisable view of the recorded metrics."""
        with self._lock:
            endpoints_payload: list[dict[str, Any]] = []
            for (method, route), metrics in self._endpoint_metrics.items():
                avg_duration_ms = (
                    metrics.total_duration_ms / metrics.request_count
                    if metrics.request_count
                    else 0.0
                )
                avg_query_per_request = (
                    metrics.total_query_count / metrics.request_count
                    if metrics.request_count
                    else 0.0
                )
                avg_query_duration_ms = (
                    metrics.total_query_duration_ms / metrics.total_query_count
                    if metrics.total_query_count
                    else 0.0
                )
                endpoints_payload.append(
                    {
                        "method": method,
                        "route": route,
                        "request_count": metrics.request_count,
                        "avg_duration_ms": _format_decimal(avg_duration_ms),
                        "max_duration_ms": _format_decimal(metrics.max_duration_ms),
                        "avg_db_queries_per_request": _format_decimal(avg_query_per_request),
                        "max_db_queries_per_request": metrics.max_query_count,
                        "avg_db_query_duration_ms": _format_decimal(avg_query_duration_ms),
                        "max_db_query_duration_ms": _format_decimal(metrics.max_query_duration_ms),
                        "status_code_distribution": dict(metrics.status_code_counts),
                    }
                )

            endpoints_payload.sort(key=lambda item: item["request_count"], reverse=True)

            summary = {
                "observed_requests": self._request_count,
                "db_queries_observed": self._db_query_count,
                "avg_request_duration_ms": _format_decimal(
                    self._total_request_duration_ms / self._request_count
                    if self._request_count
                    else 0.0
                ),
                "avg_db_query_duration_ms": _format_decimal(
                    self._total_db_query_duration_ms / self._db_query_count
                    if self._db_query_count
                    else 0.0
                ),
                "avg_queries_per_request": _format_decimal(
                    self._db_query_count / self._request_count
                    if self._request_count
                    else 0.0
                ),
                "last_reset": datetime.fromtimestamp(self._last_reset, tz=UTC).isoformat(),
            }

        return {"summary": summary, "endpoints": endpoints_payload}


class MaintainabilityMiddleware(BaseHTTPMiddleware):
    """Middleware capturing request and query statistics."""

    def __init__(self, app) -> None:  # type: ignore[override]
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        context = metrics.start_request(request.method, route_path)

        try:
            response = await call_next(request)
        except Exception:
            metrics.finish_request(context, status_code=500)
            raise

        metrics.finish_request(context, status_code=response.status_code)
        return response


metrics = MaintainabilityMetrics()

metrics_router = APIRouter(prefix="/internal", tags=["internal"])


@metrics_router.get("/maintainability-metrics")
def get_maintainability_metrics() -> dict[str, Any]:
    """Expose aggregated instrumentation data for downstream tooling."""
    return metrics.snapshot()


def _format_decimal(value: float) -> float:
    """Round floating point values to a manageable precision."""
    return round(value, 4)


@event.listens_for(Engine, "before_cursor_execute", retval=False)
def _record_query_start(  # pragma: no cover - SQLAlchemy hook glue
    conn,
    cursor,
    statement,
    parameters,
    context,
    executemany,
) -> None:
    context._maintainability_query_start = time.perf_counter()  # type: ignore[attr-defined]


@event.listens_for(Engine, "after_cursor_execute", retval=False)
def _record_query_end(  # pragma: no cover - SQLAlchemy hook glue
    conn,
    cursor,
    statement,
    parameters,
    context,
    executemany,
) -> None:
    start = getattr(context, "_maintainability_query_start", None)  # type: ignore[attr-defined]
    if start is None:
        return
    duration_ms = (time.perf_counter() - start) * 1000
    metrics.record_query(duration_ms)
    delattr(context, "_maintainability_query_start")  # type: ignore[attr-defined]
