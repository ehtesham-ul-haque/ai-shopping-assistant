"""Persist OpenRouter token usage into ai_call_logs.

CLAUDE.md RULE 7 (cost discipline): every AI call must be logged so the user can
see spend. openrouter.py stays a pure HTTP client with no DB dependency; callers
that already hold a Session use this helper right after they get a response back.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AICallLog


def record_call(
    db: Session,
    *,
    purpose: str,
    model: str,
    response: dict[str, Any],
    session_id: uuid.UUID | str | None = None,
) -> None:
    usage = response.get("usage") or {}
    db.add(
        AICallLog(
            session_id=uuid.UUID(str(session_id)) if session_id else None,
            purpose=purpose,
            model=model,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            latency_ms=response.get("_latency_ms"),
        )
    )
    db.commit()
