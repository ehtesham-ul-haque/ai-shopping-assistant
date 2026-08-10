"""Cost dashboard — reads ai_call_logs so the user can see what the pipeline
actually spends (CLAUDE.md RULE 7). Phase 5.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AICallLog

router = APIRouter(prefix="/api/costs", tags=["costs"])

# Approximate, input-token-only rates in USD per million tokens, from README.md's
# pricing table. Completion/output token pricing isn't documented there, so the
# estimate below only prices prompt_tokens — it undercounts real spend. Treat it
# as a rough signal, not an invoice (RULE 2: don't state a number as exact when
# it isn't).
_INPUT_RATE_PER_M = {
    "moonshotai/kimi-k2.5": 0.375,
    "openai/text-embedding-3-small": 0.02,
}


@router.get("")
def cost_summary(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            AICallLog.purpose,
            AICallLog.model,
            func.count(AICallLog.id).label("calls"),
            func.coalesce(func.sum(AICallLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(AICallLog.completion_tokens), 0).label("completion_tokens"),
            func.avg(AICallLog.latency_ms).label("avg_latency_ms"),
        ).group_by(AICallLog.purpose, AICallLog.model)
    ).all()

    by_purpose = []
    total_calls = total_prompt = total_completion = 0.0
    total_estimated_usd = 0.0

    for r in rows:
        rate = _INPUT_RATE_PER_M.get(r.model)
        estimated_usd = (r.prompt_tokens / 1_000_000 * rate) if rate else None
        by_purpose.append(
            {
                "purpose": r.purpose,
                "model": r.model,
                "calls": r.calls,
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "avg_latency_ms": round(r.avg_latency_ms) if r.avg_latency_ms else None,
                "estimated_usd_prompt_only": round(estimated_usd, 4) if estimated_usd else None,
            }
        )
        total_calls += r.calls
        total_prompt += r.prompt_tokens
        total_completion += r.completion_tokens
        total_estimated_usd += estimated_usd or 0

    return {
        "by_purpose": by_purpose,
        "totals": {
            "calls": int(total_calls),
            "prompt_tokens": int(total_prompt),
            "completion_tokens": int(total_completion),
            "estimated_usd_prompt_only": round(total_estimated_usd, 4),
        },
        "note": (
            "estimated_usd_prompt_only prices prompt tokens using README's documented "
            "input rate; completion token pricing isn't published there, so real spend "
            "is higher than this figure."
        ),
    }
