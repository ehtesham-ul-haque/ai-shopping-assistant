"""Embedding helpers: text -> vector, plus chunking and hashing.

The content hash is the cost-saving mechanism: if a chunk's text has not changed
since last ingest, we do not pay to embed it again.
"""
from __future__ import annotations

import hashlib

from app.config import settings
from app.services.openrouter import embed


def content_hash(text: str) -> str:
    """Stable SHA-256 of a chunk's text, used to skip re-embedding."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def estimate_tokens(text: str) -> int:
    """Rough token count. Good enough for budgeting; not a real tokenizer."""
    return max(1, len(text) // 4)


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split long text into overlapping windows on sentence-ish boundaries.

    Overlap matters: without it, a fact that straddles a boundary becomes
    unretrievable. This is the single most common RAG bug.
    """
    size = size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap
    text = " ".join(text.split())
    if len(text) <= size:
        return [text] if text else []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind(". ", start + size // 2, end)
            if boundary != -1:
                end = boundary + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


async def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed text that will be STORED in the vector database."""
    return await embed(texts)


async def embed_query(text: str) -> list[float]:
    """Embed a user's question for searching. Returns a single vector."""
    vectors = await embed([text])
    return vectors[0] if vectors else []
