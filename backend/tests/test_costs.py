"""Tests for cost logging (CLAUDE.md RULE 7: every AI call must be logged)."""
from __future__ import annotations

from app.models import AICallLog
from app.services import costs


def test_record_call_stores_usage_from_response(db):
    fake_response = {
        "usage": {"prompt_tokens": 123, "completion_tokens": 45},
        "_latency_ms": 900,
    }

    costs.record_call(db, purpose="test_purpose", model="test-model", response=fake_response)

    row = db.query(AICallLog).filter_by(purpose="test_purpose").one()
    assert row.model == "test-model"
    assert row.prompt_tokens == 123
    assert row.completion_tokens == 45
    assert row.latency_ms == 900


def test_record_call_handles_missing_usage_gracefully(db):
    # Not every OpenRouter error path includes a usage block; record_call
    # must not crash when it's absent.
    costs.record_call(db, purpose="test_missing_usage", model="test-model", response={})

    row = db.query(AICallLog).filter_by(purpose="test_missing_usage").one()
    assert row.prompt_tokens is None
    assert row.completion_tokens is None


def test_costs_endpoint_aggregates_by_purpose_and_model(client, db):
    costs.record_call(
        db, purpose="chat", model="test-model",
        response={"usage": {"prompt_tokens": 100, "completion_tokens": 20}, "_latency_ms": 500},
    )
    costs.record_call(
        db, purpose="chat", model="test-model",
        response={"usage": {"prompt_tokens": 200, "completion_tokens": 30}, "_latency_ms": 700},
    )

    resp = client.get("/api/costs")
    assert resp.status_code == 200
    body = resp.json()

    row = next(r for r in body["by_purpose"] if r["purpose"] == "chat" and r["model"] == "test-model")
    assert row["calls"] == 2
    assert row["prompt_tokens"] == 300
    assert row["completion_tokens"] == 50
