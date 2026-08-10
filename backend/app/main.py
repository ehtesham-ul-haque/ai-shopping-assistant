"""FastAPI application entry point."""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.routers import chat, costs, products, search, vision

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)

app = FastAPI(
    title="AI Shopping Assistant",
    description="SQL + Vector DB + Embeddings + RAG + Vision + LLM, working together.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router)
app.include_router(search.router)
app.include_router(chat.router)
app.include_router(vision.router)
app.include_router(costs.router)


@app.get("/health")
def health():
    """Confirms the API is up, the database is reachable and pgvector is installed."""
    checks = {"api": "ok"}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            has_vector = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
        checks["database"] = "ok"
        checks["pgvector"] = "ok" if has_vector else "MISSING"
    except Exception as exc:  # noqa: BLE001 - health check reports any failure
        checks["database"] = f"error: {exc}"

    checks["openrouter_key"] = "set" if settings.openrouter_api_key else "MISSING"
    checks["chat_model"] = settings.chat_model
    checks["embedding_model"] = settings.embedding_model
    return checks
