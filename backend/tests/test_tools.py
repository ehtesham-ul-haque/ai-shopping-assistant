"""Tests for the router's dispatch table (services/tools.py) — CLAUDE.md RULE 3.

search_knowledge is intentionally not covered here: it calls OpenRouter's
embeddings endpoint, and a unit test suite shouldn't spend real API tokens or
depend on network access to pass. The SQL-backed tools below cover the parts
of dispatch() that don't need a live model call.
"""
from __future__ import annotations

import pytest

from app.services import tools
from tests.test_retrieval import make_product


async def test_dispatch_unknown_tool_returns_error(db):
    result = await tools.dispatch(db, "not_a_real_tool", {})
    assert "error" in result


async def test_dispatch_search_products_sql_drops_unknown_arguments(db):
    make_product(db, name="Router Laptop", price=40000)
    db.flush()

    # The LLM generates these arguments; an invented key must not crash the
    # call by being splatted straight into sql_filter_products().
    result = await tools.dispatch(
        db, "search_products_sql", {"max_price": 100000, "made_up_field": "oops"}
    )

    assert "count" in result
    assert result["count"] >= 1


async def test_dispatch_get_product_details_missing_product(db):
    result = await tools.dispatch(db, "get_product_details", {"product_id": 999_999})
    assert result["product"] is None


async def test_dispatch_get_product_details_found(db):
    product = make_product(db, name="Fetchable Laptop", price=60000)
    db.flush()

    result = await tools.dispatch(db, "get_product_details", {"product_id": product.id})

    assert result["product"]["name"] == "Fetchable Laptop"


async def test_dispatch_compare_products(db):
    p1 = make_product(db, name="Compare A", price=10000, specs={"ram_gb": 8})
    p2 = make_product(db, name="Compare B", price=20000, specs={"ram_gb": 16})
    db.flush()

    result = await tools.dispatch(db, "compare_products", {"product_ids": [p1.id, p2.id]})

    assert len(result["products"]) == 2


def test_tool_definitions_are_valid_openai_schema():
    # A malformed tool schema would silently break every chat request, so
    # assert the shape tools.py hands to OpenRouter is at least well-formed.
    for definition in tools.TOOL_DEFINITIONS:
        assert definition["type"] == "function"
        fn = definition["function"]
        assert fn["name"]
        assert fn["description"]
        assert fn["parameters"]["type"] == "object"
