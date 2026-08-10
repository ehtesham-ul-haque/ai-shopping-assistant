"""Image search endpoint. Phase 4 of the build."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.schemas import VisionSearchResponse
from app.services import costs, retrieval, vision

router = APIRouter(prefix="/api/vision", tags=["vision"])
ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/search", response_model=VisionSearchResponse)
async def search_by_image(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"Allowed image types: {sorted(ALLOWED)}")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved = upload_dir / f"{uuid.uuid4().hex}{suffix}"
    saved.write_bytes(await file.read())

    # Step 1 — vision model returns STRUCTURED attributes, not a loose caption
    analysis, raw_response = await vision.analyse_image(saved)
    costs.record_call(db, purpose="vision", model=settings.vision_model, response=raw_response)

    if analysis.get("category") == "unknown":
        return VisionSearchResponse(analysis=analysis, matches=[])

    # Step 2 — narrow by category in SQL, then rank by meaning in the vector space
    matches = await retrieval.hybrid_search(
        db,
        analysis.get("search_phrase") or analysis.get("product_type", ""),
        category=analysis.get("category"),
    )
    if not matches:  # category may not exist in our catalogue; fall back to pure semantics
        matches = await retrieval.vector_search(db, analysis.get("search_phrase", ""))

    return VisionSearchResponse(analysis=analysis, matches=matches)
