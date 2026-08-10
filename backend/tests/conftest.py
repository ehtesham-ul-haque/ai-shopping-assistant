"""Shared pytest fixtures.

These tests run against the REAL Postgres+pgvector database (the one from
docker-compose), not a mock or SQLite substitute — pgvector's `Vector` column
type and the `<=>` cosine-distance operator used in retrieval.py have no
SQLite equivalent, and faking them would mean testing something other than
what actually runs. No separate test database or Alembic migration is set up
either (CLAUDE.md: no Alembic, keep it inspectable) — instead every test runs
inside a transaction that is rolled back afterwards, so nothing written here
ever touches the real seeded catalogue.

Requires: `docker compose up -d` running and `scripts/seed.py` not required
(tests create their own throwaway rows).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import SessionLocal, engine, get_db
from app.main import app


@pytest.fixture()
def db() -> Session:
    """A session bound to a transaction that is always rolled back.

    `join_transaction_mode="create_savepoint"` matters here: several service
    functions under test (costs.record_call, memory.add_message) call
    `db.commit()` themselves. Without this, that commit would close out the
    outer transaction early and the rollback below would do nothing — tests
    would leak rows into the real database. With it, an internal commit only
    releases a SAVEPOINT nested inside the outer transaction, which the final
    rollback still discards.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db: Session) -> TestClient:
    """TestClient wired to the same rolled-back transaction as `db`, so
    assertions made through the API see fixture rows created directly via
    `db` in the same test."""
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
