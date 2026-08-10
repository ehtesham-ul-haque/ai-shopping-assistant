"""Retrieval: how we find the right products and the right text.

Two complementary paths, deliberately kept separate (CLAUDE.md RULE 1):

  sql_filter_products()  -> facts:    price ranges, brand, stock, rating
  vector_search()        -> meaning:  "good for programming", "light to carry"
  hybrid_search()        -> both:     filter in SQL first, then rank by meaning

Filtering in SQL BEFORE the vector search is what makes this fast and accurate.
Searching 500 vectors and then throwing away the out-of-budget ones is the wrong order.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from app.config import settings
from app.services.embeddings import embed_query


def sql_filter_products(
    db: Session,
    *,
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    in_stock_only: bool = False,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Structured filtering. No AI involved — this is plain, deterministic SQL."""
    clauses = ["p.is_active = TRUE"]
    params: dict[str, Any] = {"limit": limit}

    if category:
        clauses.append("LOWER(c.name) = LOWER(:category)")
        params["category"] = category
    if brand:
        clauses.append("LOWER(b.name) = LOWER(:brand)")
        params["brand"] = brand
    if min_price is not None:
        clauses.append("p.price >= :min_price")
        params["min_price"] = min_price
    if max_price is not None:
        clauses.append("p.price <= :max_price")
        params["max_price"] = max_price
    if min_rating is not None:
        clauses.append("p.rating >= :min_rating")
        params["min_rating"] = min_rating
    if in_stock_only:
        clauses.append("p.stock > 0")

    query = sql_text(f"""
        SELECT p.id, p.sku, p.name, p.price, p.discount_pct, p.stock, p.rating,
               p.image_url, p.specs, c.name AS category, b.name AS brand
        FROM products p
        LEFT JOIN categories c ON c.id = p.category_id
        LEFT JOIN brands     b ON b.id = p.brand_id
        WHERE {' AND '.join(clauses)}
        ORDER BY p.rating DESC NULLS LAST, p.price ASC
        LIMIT :limit
    """)
    return [dict(r) for r in db.execute(query, params).mappings()]


def keyword_search(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Literal substring search over the SAME document_chunks text that
    vector_search ranks by meaning — deliberately the same table, so the
    landing page's keyword-vs-semantic contrast isn't comparing apples to
    oranges. No AI involved: plain SQL ILIKE.

    This exists to make RULE 1's point visible, not to be a good search
    engine. A Bengali query against English-only chunk text returns nothing
    here, while vector_search finds the right products anyway — that gap
    IS the demo.
    """
    top_k = top_k or settings.top_k
    stmt = sql_text("""
        SELECT dc.id, dc.product_id, dc.source, dc.content,
               p.name AS product_name, p.price, p.image_url
        FROM document_chunks dc
        JOIN products p ON p.id = dc.product_id AND p.is_active = TRUE
        WHERE dc.content ILIKE :pattern
        ORDER BY dc.id
        LIMIT :top_k
    """)
    rows = db.execute(stmt, {"pattern": f"%{query}%", "top_k": top_k}).mappings()
    return [dict(r) for r in rows]


async def vector_search(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    product_ids: list[int] | None = None,
    sources: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Semantic search over document_chunks using cosine distance.

    `<=>` is pgvector's cosine-distance operator: 0 means identical direction,
    2 means opposite. We convert to a 0-1 similarity score for readability.
    """
    top_k = top_k or settings.top_k
    vector = await embed_query(query)
    if not vector:
        return []

    clauses = ["dc.embedding IS NOT NULL"]
    params: dict[str, Any] = {"embedding": str(vector), "top_k": top_k}

    if product_ids:
        clauses.append("dc.product_id = ANY(:product_ids)")
        params["product_ids"] = product_ids
    if sources:
        clauses.append("dc.source = ANY(:sources)")
        params["sources"] = sources

    stmt = sql_text(f"""
        SELECT dc.id, dc.product_id, dc.source, dc.content,
               p.name AS product_name, p.price, p.image_url,
               1 - (dc.embedding <=> CAST(:embedding AS vector)) AS score
        FROM document_chunks dc
        JOIN products p ON p.id = dc.product_id AND p.is_active = TRUE
        WHERE {' AND '.join(clauses)}
        ORDER BY dc.embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
    """)
    return [dict(r) for r in db.execute(stmt, params).mappings()]


async def hybrid_search(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    **filters: Any,
) -> list[dict[str, Any]]:
    """SQL filter first, then semantic ranking within the surviving products."""
    candidates = sql_filter_products(db, limit=200, **filters)
    if not candidates:
        return []
    ids = [c["id"] for c in candidates]
    return await vector_search(db, query, top_k=top_k, product_ids=ids)


def get_product_details(db: Session, product_id: int) -> dict[str, Any] | None:
    """Full structured record for one product."""
    stmt = sql_text("""
        SELECT p.*, c.name AS category, b.name AS brand
        FROM products p
        LEFT JOIN categories c ON c.id = p.category_id
        LEFT JOIN brands     b ON b.id = p.brand_id
        WHERE p.id = :pid
    """)
    row = db.execute(stmt, {"pid": product_id}).mappings().first()
    return dict(row) if row else None


def compare_products(db: Session, product_ids: list[int]) -> dict[str, Any]:
    """Build a spec comparison table WITHOUT the LLM (CLAUDE.md RULE 2).

    The LLM is only allowed to narrate this table afterwards. If we let it recall
    specs from memory it will confidently invent numbers, which is the exact failure
    this project should demonstrate how to avoid.
    """
    products = [p for pid in product_ids if (p := get_product_details(db, pid))]
    if len(products) < 2:
        return {"error": "Need at least two valid products to compare.", "products": products}

    spec_keys: list[str] = []
    for p in products:
        for k in (p.get("specs") or {}):
            if k not in spec_keys:
                spec_keys.append(k)

    table = []
    for key in spec_keys:
        row = {"spec": key}
        for p in products:
            row[p["name"]] = (p.get("specs") or {}).get(key, "—")
        table.append(row)

    for label, field in (("price", "price"), ("rating", "rating"), ("stock", "stock")):
        row = {"spec": label}
        for p in products:
            value = p.get(field)
            row[p["name"]] = float(value) if isinstance(value, Decimal) else value
        table.append(row)

    return {
        "products": [{"id": p["id"], "name": p["name"]} for p in products],
        "table": table,
    }
