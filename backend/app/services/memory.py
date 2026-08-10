"""Chat memory — conversation history that survives a server restart.

Storage: chat_sessions (one per conversation) + chat_messages (one per turn).

We never send the entire thread back to the model. Instead:
    [rolling summary of old turns] + [last N messages] + [new message]
That keeps token cost flat no matter how long the conversation gets.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ChatMessage, ChatSession
from app.services import costs
from app.services.openrouter import chat_completion, extract_text

SUMMARY_TRIGGER = 20  # summarise once a session exceeds this many messages


def get_or_create_session(db: Session, session_id: str | None) -> ChatSession:
    if session_id:
        session = db.get(ChatSession, uuid.UUID(str(session_id)))
        if session:
            return session
    session = ChatSession()
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def add_message(
    db: Session,
    session: ChatSession,
    role: str,
    content: str,
    *,
    tool_calls: list | None = None,
    sources: list | None = None,
    image_path: str | None = None,
) -> ChatMessage:
    message = ChatMessage(
        session_id=session.id,
        role=role,
        content=content,
        tool_calls=tool_calls or [],
        sources=sources or [],
        image_path=image_path,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def recent_messages(db: Session, session: ChatSession, limit: int | None = None) -> list[ChatMessage]:
    limit = limit or settings.max_history_messages
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    return list(reversed(db.execute(stmt).scalars().all()))


def build_context(db: Session, session: ChatSession) -> list[dict[str, Any]]:
    """Assemble the message list we actually send to the LLM."""
    messages: list[dict[str, Any]] = []
    if session.summary:
        messages.append({
            "role": "system",
            "content": f"Summary of earlier conversation:\n{session.summary}",
        })
    for m in recent_messages(db, session):
        if m.role in ("user", "assistant"):
            messages.append({"role": m.role, "content": m.content})
    return messages


def count_messages(db: Session, session: ChatSession) -> int:
    return db.query(ChatMessage).filter(ChatMessage.session_id == session.id).count()


async def maybe_summarise(db: Session, session: ChatSession) -> None:
    """Compress old turns into session.summary once the thread gets long."""
    if count_messages(db, session) < SUMMARY_TRIGGER:
        return

    history = recent_messages(db, session, limit=SUMMARY_TRIGGER)
    transcript = "\n".join(f"{m.role}: {m.content}" for m in history)
    response = await chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "Summarise this shopping conversation in under 150 words. Keep: what the "
                    "user is looking for, their budget, products already discussed, and any "
                    "stated preferences. Write in the language the user used."
                ),
            },
            {"role": "user", "content": transcript},
        ],
        temperature=0.2,
        # kimi-k2.5's chain-of-thought "reasoning" counts against max_tokens
        # too (see services/reviews.py) — too tight a budget here risks an
        # empty summary that silently discards the conversation's memory.
        max_tokens=600,
    )
    costs.record_call(
        db, purpose="summarise", model=settings.chat_model,
        response=response, session_id=session.id,
    )
    summary = extract_text(response)
    if summary:
        session.summary = summary
    db.commit()
