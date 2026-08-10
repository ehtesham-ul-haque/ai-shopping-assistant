"""Review summarisation — map-reduce over reviews, not one giant prompt.

Why map-reduce: stuffing every review into a single prompt works for 3 reviews
but silently degrades once a product has 50+ — the model skims, cost balloons,
and older reviews get crowded out of the context window. Batching reviews,
summarising each batch (map), then combining those summaries (reduce) scales to
any review count with roughly flat per-batch cost. RULE 2 still applies: the
average rating is computed in Python from real numbers, never estimated by the
LLM — the LLM only narrates the qualitative themes.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Product, Review
from app.services import costs
from app.services.openrouter import chat_completion, extract_text

BATCH_SIZE = 5


def _batches(items: list[Review], size: int) -> list[list[Review]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


async def _map_summarise(db: Session, product_name: str, reviews: list[Review]) -> str:
    transcript = "\n".join(f"({r.rating}/5) {r.body}" for r in reviews)
    response = await chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "Summarise what these customer reviews say about the product in "
                    "under 60 words. Focus on recurring themes, not individual quotes."
                ),
            },
            {"role": "user", "content": f"{product_name} reviews:\n{transcript}"},
        ],
        temperature=0.2,
        # kimi-k2.5 emits a chain-of-thought "reasoning" block before the
        # actual answer, and that reasoning counts against max_tokens too —
        # a tight budget here cuts the response off mid-thought before any
        # visible content is written, leaving an empty summary. 400 leaves
        # room for both.
        max_tokens=400,
    )
    costs.record_call(db, purpose="review_summary_map", model=settings.chat_model, response=response)
    return extract_text(response)


async def _reduce_summarise(db: Session, product_name: str, batch_summaries: list[str]) -> str:
    joined = "\n---\n".join(batch_summaries)
    response = await chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "These are summaries of separate batches of customer reviews for the "
                    "same product. Combine them into one cohesive summary under 100 words. "
                    "Keep points that repeat across batches; note any disagreement between "
                    "batches rather than smoothing it over."
                ),
            },
            {"role": "user", "content": f"{product_name} batch summaries:\n{joined}"},
        ],
        temperature=0.2,
        max_tokens=500,
    )
    costs.record_call(db, purpose="review_summary_reduce", model=settings.chat_model, response=response)
    return extract_text(response)


async def summarise_reviews(db: Session, product_id: int) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if not product:
        return {"error": "Product not found"}

    reviews = list(
        db.execute(select(Review).where(Review.product_id == product_id).order_by(Review.id)).scalars()
    )
    rated = [r.rating for r in reviews if r.rating is not None]
    avg_rating = round(sum(rated) / len(rated), 2) if rated else None

    if not reviews:
        return {
            "product_id": product_id,
            "review_count": 0,
            "avg_rating": None,
            "summary": "No reviews yet for this product.",
            "batches": 0,
        }

    batches = _batches(reviews, BATCH_SIZE)
    batch_summaries = [await _map_summarise(db, product.name, b) for b in batches]

    summary = (
        batch_summaries[0]
        if len(batch_summaries) == 1
        else await _reduce_summarise(db, product.name, batch_summaries)
    )

    return {
        "product_id": product_id,
        "review_count": len(reviews),
        "avg_rating": avg_rating,
        "summary": summary or "Could not generate a summary right now — try again.",
        "batches": len(batches),
    }
