"""Product endpoints — plain SQL, no AI. Phase 1 of the build."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import retrieval, reviews

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("")
def list_products(
    db: Session = Depends(get_db),
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock_only: bool = False,
    limit: int = Query(20, le=100),
):
    return retrieval.sql_filter_products(
        db,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock_only,
        limit=limit,
    )


@router.get("/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = retrieval.get_product_details(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.get("/{product_id}/review-summary")
async def review_summary(product_id: int, db: Session = Depends(get_db)):
    """Map-reduce review summary (Phase 5). avg_rating is computed in Python from
    real numbers (RULE 2) — the LLM only narrates the qualitative themes."""
    result = await reviews.summarise_reviews(db, product_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/compare")
def compare(product_ids: list[int], db: Session = Depends(get_db)):
    """Deterministic spec table. The LLM is not involved (CLAUDE.md RULE 2)."""
    if not 2 <= len(product_ids) <= 4:
        raise HTTPException(status_code=400, detail="Compare between 2 and 4 products")
    return retrieval.compare_products(db, product_ids)
