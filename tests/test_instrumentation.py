"""Instrumentation integration tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.instrumentation import metrics


def test_metrics_endpoint_captures_request_stats(client: TestClient) -> None:
    metrics.reset()

    todos_response = client.get("/todos")
    assert todos_response.status_code == 200

    metrics_response = client.get("/internal/maintainability-metrics")
    assert metrics_response.status_code == 200
    payload = metrics_response.json()

    summary = payload["summary"]
    assert summary["observed_requests"] >= 1
    assert summary["db_queries_observed"] >= 1

    endpoints = payload["endpoints"]
    todos_entry = next(
        (item for item in endpoints if item["route"] == "/todos" and item["method"] == "GET"),
        None,
    )
    assert todos_entry is not None
    assert todos_entry["request_count"] >= 1
    assert todos_entry["avg_db_queries_per_request"] >= 1.0
