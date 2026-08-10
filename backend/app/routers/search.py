"""Search endpoints — semantic and hybrid. Phase 2 of the build."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import SearchRequest
from app.services import retrieval

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("/keyword")
def keyword_search(payload: SearchRequest, db: Session = Depends(get_db)):
    """Plain SQL substring match — no AI. Exists to contrast against
    /semantic on the landing page; see retrieval.keyword_search docstring."""
    hits = retrieval.keyword_search(db, payload.query, top_k=payload.top_k)
    return {"query": payload.query, "results": hits}


@router.post("/semantic")
async def semantic_search(payload: SearchRequest, db: Session = Depends(get_db)):
    """Pure meaning-based search over embedded product text."""
    hits = await retrieval.vector_search(db, payload.query, top_k=payload.top_k)
    return {"query": payload.query, "results": hits}


@router.post("/hybrid")
async def hybrid_search(payload: SearchRequest, db: Session = Depends(get_db)):
    """SQL filter first, then semantic ranking. Usually what you want."""
    hits = await retrieval.hybrid_search(
        db,
        payload.query,
        top_k=payload.top_k,
        category=payload.category,
        brand=payload.brand,
        min_price=payload.min_price,
        max_price=payload.max_price,
    )
    return {"query": payload.query, "results": hits}
