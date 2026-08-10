"""Conversational endpoint — memory + router + RAG. Phase 3 of the build.

The loop:
    1. Load session memory (summary + last N turns)
    2. Send question + tool menu to the LLM
    3. If it asks for tools, run them and feed results back
    4. Repeat until it produces a final answer (max 3 rounds)
    5. Persist the turn, including which tools ran (RULE 5: traceability)
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import ChatMessage
from app.schemas import ChatRequest, ChatResponse, ToolTrace
from app.services import costs, memory, tools
from app.services.openrouter import chat_completion, extract_text, extract_tool_calls

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])

MAX_TOOL_ROUNDS = 5
_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
_SYSTEM_PROMPTS = {
    "assistant": (_PROMPTS_DIR / "chat_system.md").read_text(encoding="utf-8"),
    "buying_guide": (_PROMPTS_DIR / "buying_guide_system.md").read_text(encoding="utf-8"),
}


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, db: Session = Depends(get_db)):
    session = memory.get_or_create_session(db, payload.session_id)

    system_prompt = _SYSTEM_PROMPTS.get(payload.mode, _SYSTEM_PROMPTS["assistant"])
    messages = [{"role": "system", "content": system_prompt}]
    messages += memory.build_context(db, session)
    messages.append({"role": "user", "content": payload.message})

    traces: list[ToolTrace] = []
    collected_sources: list[dict] = []
    answer = ""

    for _ in range(MAX_TOOL_ROUNDS):
        response = await chat_completion(messages, tools=tools.TOOL_DEFINITIONS)
        costs.record_call(
            db, purpose="chat", model=settings.chat_model,
            response=response, session_id=session.id,
        )
        tool_calls = extract_tool_calls(response)

        if not tool_calls:
            answer = extract_text(response)
            break

        messages.append(response["choices"][0]["message"])

        for call in tool_calls:
            fn = call["function"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}

            result = await tools.dispatch(db, fn["name"], args)
            collected_sources.extend(_extract_sources(result))
            traces.append(
                ToolTrace(
                    name=fn["name"],
                    arguments=args,
                    result_summary=json.dumps(result)[:300],
                )
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, default=str)[:6000],
                }
            )
    else:
        answer = "I could not resolve that after several attempts. Try rephrasing."

    memory.add_message(db, session, "user", payload.message)
    memory.add_message(
        db, session, "assistant", answer,
        tool_calls=[t.model_dump() for t in traces],
        sources=collected_sources,
    )
    await memory.maybe_summarise(db, session)

    return ChatResponse(
        session_id=str(session.id),
        answer=answer,
        tools_used=traces,
        sources=collected_sources,
    )


@router.get("/sessions/{session_id}/messages")
def get_history(session_id: str, db: Session = Depends(get_db)):
    """Full stored history for a session — this is the persistent chat memory."""
    session = memory.get_or_create_session(db, session_id)
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No messages for this session")
    return [
        {
            "role": m.role,
            "content": m.content,
            "tool_calls": m.tool_calls,
            "sources": m.sources,
            "created_at": m.created_at,
        }
        for m in rows
    ]


def _extract_sources(result: dict) -> list[dict]:
    """Pull product/chunk references out of a tool result for the traceability panel."""
    sources: list[dict] = []
    for product in result.get("products", []) or []:
        sources.append({"type": "product", "id": product.get("id"), "name": product.get("name")})
    for chunk in result.get("chunks", []) or []:
        sources.append(
            {
                "type": "chunk",
                "id": chunk.get("id"),
                "product_id": chunk.get("product_id"),
                "source": chunk.get("source"),
                "score": chunk.get("score"),
            }
        )
    return sources
