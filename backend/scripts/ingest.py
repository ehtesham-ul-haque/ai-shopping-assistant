"""Chunk product text, embed it, and store the vectors in pgvector.

Run:  python -m scripts.ingest

Cost control: each chunk's SHA-256 is stored. On re-runs, unchanged chunks are
skipped, so you only pay to embed what actually changed.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import DocumentChunk, Product, Review  # noqa: E402
from app.services.embeddings import (  # noqa: E402
    chunk_text, content_hash, embed_documents, estimate_tokens,
)

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "products.json"


def build_chunks(product: Product, raw: dict, reviews: list[Review]) -> list[tuple[str, str]]:
    """Return (source, text) pairs to embed for one product."""
    out: list[tuple[str, str]] = []

    for piece in chunk_text(raw.get("description", "")):
        out.append(("description", f"{product.name}. {piece}"))

    specs = raw.get("specs", {})
    if specs:
        spec_text = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in specs.items())
        out.append(("specification", f"{product.name} specifications. {spec_text}"))

    for feature in raw.get("features", []):
        out.append(("feature", f"{product.name}. {feature}"))

    for faq in raw.get("faq", []):
        # Deliberately drop the boilerplate question text here. Many products share
        # near-identical FAQ questions ("Is this good for X?"); embedding the full
        # Q+A pair lets that repeated question dominate the vector and makes
        # semantically distinct products look alike. The answer alone, anchored to
        # the product name, keeps the embedding specific to this product.
        out.append(("faq", f"{product.name}. {faq['a']}"))

    if raw.get("warranty"):
        out.append(("warranty", f"{product.name} warranty. {raw['warranty']}"))

    for review in reviews:
        out.append(("review", f"{product.name} review ({review.rating}/5). {review.body}"))

    return out


async def main() -> None:
    catalogue = {item["sku"]: item for item in json.loads(DATA_FILE.read_text(encoding="utf-8"))}
    db = SessionLocal()
    pending: list[DocumentChunk] = []
    stale_ids: list[int] = []
    skipped = 0

    try:
        for product in db.execute(select(Product)).scalars():
            raw = catalogue.get(product.sku)
            if not raw:
                continue
            reviews = db.execute(
                select(Review).where(Review.product_id == product.id)
            ).scalars().all()

            desired = build_chunks(product, raw, reviews)
            desired_hashes = {content_hash(content) for _, content in desired}

            existing = db.execute(
                select(DocumentChunk).where(DocumentChunk.product_id == product.id)
            ).scalars().all()
            # A chunk whose hash no longer matches anything we would generate today
            # is stale — the source text changed or was removed. Without deleting
            # it, old and new phrasing coexist in search results and confuse
            # retrieval (this bit us: rewording an FAQ answer left the outdated
            # version searchable alongside the rewritten one).
            stale_ids.extend(c.id for c in existing if c.content_hash not in desired_hashes)
            existing_hashes = {c.content_hash for c in existing}

            for source, content in desired:
                digest = content_hash(content)
                if digest in existing_hashes:
                    skipped += 1
                    continue
                pending.append(
                    DocumentChunk(
                        product_id=product.id,
                        source=source,
                        content=content,
                        content_hash=digest,
                        token_estimate=estimate_tokens(content),
                    )
                )

        if stale_ids:
            db.query(DocumentChunk).filter(DocumentChunk.id.in_(stale_ids)).delete(
                synchronize_session=False
            )
            print(f"Removed {len(stale_ids)} stale chunks whose source text changed.")

        if not pending:
            db.commit()
            print(f"Nothing new to embed. {skipped} chunks already up to date.")
            return

        print(f"Embedding {len(pending)} new chunks ({skipped} unchanged, skipped)...")
        vectors = await embed_documents([c.content for c in pending])
        for chunk, vector in zip(pending, vectors, strict=True):
            chunk.embedding = vector
            db.add(chunk)

        db.commit()
        total_tokens = sum(c.token_estimate or 0 for c in pending)
        print(f"Stored {len(pending)} chunks. ~{total_tokens} tokens embedded.")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
