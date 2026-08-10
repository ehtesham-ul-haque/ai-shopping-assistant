"""Endpoint tests for /api/products — pure SQL, no AI (CLAUDE.md Phase 1)."""
from __future__ import annotations

from tests.test_retrieval import make_product


def test_list_products_filters_by_category_and_price(client, db):
    make_product(db, name="API Cheap Laptop", price=40000, category="Laptop")
    make_product(db, name="API Pricey Laptop", price=300000, category="Laptop")
    db.flush()

    resp = client.get("/api/products", params={"category": "Laptop", "max_price": 100000})

    assert resp.status_code == 200
    names = {p["name"] for p in resp.json()}
    assert "API Cheap Laptop" in names
    assert "API Pricey Laptop" not in names


def test_get_product_404_for_missing_id(client):
    resp = client.get("/api/products/999999")
    assert resp.status_code == 404


def test_get_product_returns_details(client, db):
    product = make_product(db, name="API Detail Laptop", price=55000)
    db.flush()

    resp = client.get(f"/api/products/{product.id}")

    assert resp.status_code == 200
    assert resp.json()["name"] == "API Detail Laptop"


def test_compare_rejects_fewer_than_two_products(client, db):
    product = make_product(db, name="API Solo Laptop", price=1000)
    db.flush()

    resp = client.post("/api/products/compare", json=[product.id])

    assert resp.status_code == 400


def test_compare_rejects_more_than_four_products(client):
    resp = client.post("/api/products/compare", json=[1, 2, 3, 4, 5])
    assert resp.status_code == 400


def test_compare_returns_spec_table_for_two_products(client, db):
    p1 = make_product(db, name="API Compare A", price=10000, specs={"ram_gb": 8})
    p2 = make_product(db, name="API Compare B", price=20000, specs={"ram_gb": 16})
    db.flush()

    resp = client.post("/api/products/compare", json=[p1.id, p2.id])

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["products"]) == 2
