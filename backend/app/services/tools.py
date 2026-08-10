"""THE ROUTER — the most important file in this project.

The LLM does not receive our database. It receives a menu of *tools* and decides
which to call for a given question. That decision IS the intelligence:

    "Show me phones under 30000"      -> search_products_sql
    "Which phone has better battery?" -> search_knowledge + compare_products
    "What does OLED mean?"            -> no tool at all, answer from general knowledge

Do not replace this with keyword matching. See CLAUDE.md RULE 3.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.services import retrieval

logger = logging.getLogger(__name__)

#: OpenAI-compatible tool schema. OpenRouter passes this straight through to Kimi.
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products_sql",
            "description": (
                "Find products by STRUCTURED criteria: price range, brand, category, "
                "rating, stock. Use this whenever the user mentions numbers, budgets, "
                "brands or availability."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "e.g. Laptop, Smartphone"},
                    "brand": {"type": "string"},
                    "min_price": {"type": "number"},
                    "max_price": {"type": "number"},
                    "min_rating": {"type": "number"},
                    "in_stock_only": {"type": "boolean"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": (
                "Semantic search over product descriptions, features, specifications, "
                "FAQs, warranty text and reviews. Use for MEANING-based questions such as "
                "'good for video editing', 'lightweight', 'what do reviewers complain about'. "
                "Works with Bengali and English queries."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The semantic query"},
                    "product_id": {
                        "type": "integer",
                        "description": "Restrict search to one product, if known",
                    },
                    "sources": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": ["description", "specification", "feature",
                                     "review", "faq", "warranty", "manual"],
                        },
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_details",
            "description": "Fetch the complete record for one product by its id.",
            "parameters": {
                "type": "object",
                "properties": {"product_id": {"type": "integer"}},
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_products",
            "description": (
                "Build an exact side-by-side specification table for 2-4 products. "
                "ALWAYS use this before comparing products. Never state specification "
                "numbers from your own memory."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_ids": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["product_ids"],
            },
        },
    },
]


async def dispatch(db: Session, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute one tool the LLM asked for and return a JSON-serialisable result."""
    logger.info("tool_call name=%s args=%s", name, arguments)

    if name == "search_products_sql":
        # The LLM generates these arguments, so never splat them straight into a
        # function call - an invented key would raise TypeError and kill the request.
        allowed = {"category", "brand", "min_price", "max_price",
                   "min_rating", "in_stock_only", "limit"}
        safe = {k: v for k, v in arguments.items() if k in allowed and v is not None}
        rows = retrieval.sql_filter_products(db, **safe)
        return {"count": len(rows), "products": _serialise(rows)}

    if name == "search_knowledge":
        product_id = arguments.pop("product_id", None)
        rows = await retrieval.vector_search(
            db,
            arguments["query"],
            product_ids=[product_id] if product_id else None,
            sources=arguments.get("sources"),
        )
        return {"count": len(rows), "chunks": _serialise(rows)}

    if name == "get_product_details":
        product = retrieval.get_product_details(db, arguments["product_id"])
        return {"product": _serialise(product) if product else None}

    if name == "compare_products":
        return _serialise(retrieval.compare_products(db, arguments["product_ids"]))

    return {"error": f"Unknown tool: {name}"}


def _serialise(value: Any) -> Any:
    """Make Decimals, datetimes and UUIDs JSON-safe before sending back to the LLM."""
    return json.loads(json.dumps(value, default=str))
