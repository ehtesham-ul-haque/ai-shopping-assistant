"""Pydantic request/response models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProductOut(BaseModel):
    id: int
    sku: str
    name: str
    price: float
    discount_pct: float = 0
    stock: int = 0
    rating: float | None = None
    category: str | None = None
    brand: str | None = None
    image_url: str | None = None
    specs: dict[str, Any] = Field(default_factory=dict)


class SearchRequest(BaseModel):
    query: str
    top_k: int | None = None
    category: str | None = None
    brand: str | None = None
    min_price: float | None = None
    max_price: float | None = None


class ChunkHit(BaseModel):
    id: int
    product_id: int
    product_name: str
    source: str
    content: str
    score: float


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    #: "assistant" (default) answers directly; "buying_guide" asks clarifying
    #: questions first for open-ended needs. See prompts/buying_guide_system.md.
    mode: str = "assistant"


class ToolTrace(BaseModel):
    """RULE 5: every answer must show which tools ran and what they returned."""
    name: str
    arguments: dict[str, Any]
    result_summary: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    tools_used: list[ToolTrace] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class VisionSearchResponse(BaseModel):
    analysis: dict[str, Any]
    matches: list[dict[str, Any]]
