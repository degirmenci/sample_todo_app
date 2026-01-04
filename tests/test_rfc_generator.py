from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rfc_generator import generate_rfc_document


def test_generate_rfc_document_sections() -> None:
    doc = generate_rfc_document(
        feature_name="Skill Version Compare",
        problem_statement="Operators can't detect regressions across skill versions quickly.",
        proposal_count=2,
    )

    assert doc["recommended_option"]
    assert "Instrumented Comparison Dashboards" in doc["proposal"]
    assert "| Option |" in doc["alternatives"]
    assert "Skill Version Compare" in doc["summary"]
    assert doc["timeline"].count("|") > 4


def test_generate_rfc_document_with_invalid_count() -> None:
    with pytest.raises(ValueError):
        generate_rfc_document(
            feature_name="Skill Version Compare",
            problem_statement="Operators can't detect regressions across skill versions quickly.",
            proposal_count=5,
        )


def test_rfc_draft_endpoint_returns_sections() -> None:
    client = TestClient(app)
    problem = "Operators can't detect regressions across skill versions quickly."
    response = client.post(
        "/todos/skills/rfc-draft",
        json={
            "feature_name": "Skill Version Compare",
            "problem_statement": problem,
            "proposal_count": 2,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    expected_keys = {
        "recommended_option",
        "summary",
        "background",
        "proposal",
        "alternatives",
        "impact",
        "risks",
        "open_questions",
        "decision_log",
        "timeline",
        "resources",
    }
    assert expected_keys.issubset(payload.keys())
