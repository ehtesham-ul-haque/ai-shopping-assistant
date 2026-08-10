"""Integration tests for retrieval.py — the SQL-facts / vector-meaning split
that CLAUDE.md RULE 1 is built on. Runs against real Postgres (see conftest.py).
"""
from __future__ import annotations

from app.models import Brand, Category, Product
from app.services import retrieval


def make_product(db, *, name="Test Laptop", price=50000, brand="TestBrand",
                  category="Laptop", stock=5, rating=4.5, specs=None):
    cat = db.query(Category).filter_by(name=category).first()
    if not cat:
        cat = Category(name=category, slug=category.lower())
        db.add(cat)
        db.flush()

    br = db.query(Brand).filter_by(name=brand).first()
    if not br:
        br = Brand(name=brand, slug=brand.lower())
        db.add(br)
        db.flush()

    product = Product(
        sku=f"TEST-{name}-{price}",
        name=name,
        category_id=cat.id,
        brand_id=br.id,
        price=price,
        stock=stock,
        rating=rating,
        specs=specs or {},
    )
    db.add(product)
    db.flush()
    return product


def test_sql_filter_products_respects_category_and_price(db):
    cheap = make_product(db, name="Cheap Laptop", price=30000, category="Laptop")
    make_product(db, name="Expensive Laptop", price=200000, category="Laptop")
    make_product(db, name="Cheap Phone", price=25000, category="Smartphone")
    db.flush()

    results = retrieval.sql_filter_products(db, category="Laptop", max_price=100000)

    names = {r["name"] for r in results}
    assert cheap.name in names
    assert "Expensive Laptop" not in names
    assert "Cheap Phone" not in names  # wrong category, even though cheap enough


def test_sql_filter_products_in_stock_only(db):
    make_product(db, name="In Stock", price=1000, stock=5)
    make_product(db, name="Out of Stock", price=1000, stock=0)
    db.flush()

    results = retrieval.sql_filter_products(db, in_stock_only=True, max_price=2000)

    names = {r["name"] for r in results}
    assert "In Stock" in names
    assert "Out of Stock" not in names


def test_get_product_details_returns_none_for_missing_id(db):
    assert retrieval.get_product_details(db, 999_999) is None


def test_get_product_details_returns_full_record(db):
    product = make_product(db, name="Detail Laptop", price=75000)
    db.flush()

    result = retrieval.get_product_details(db, product.id)

    assert result is not None
    assert result["name"] == "Detail Laptop"
    assert float(result["price"]) == 75000


def test_compare_products_requires_at_least_two(db):
    product = make_product(db, name="Solo Laptop", price=1000)
    db.flush()

    result = retrieval.compare_products(db, [product.id])

    assert "error" in result


def test_compare_products_builds_spec_table_from_real_numbers(db):
    # RULE 2: the comparison table must come from stored specs, not an LLM
    # guess — this test locks in that the numbers round-trip untouched.
    p1 = make_product(db, name="Laptop A", price=50000, specs={"ram_gb": 8})
    p2 = make_product(db, name="Laptop B", price=90000, specs={"ram_gb": 16})
    db.flush()

    result = retrieval.compare_products(db, [p1.id, p2.id])

    ram_row = next(row for row in result["table"] if row["spec"] == "ram_gb")
    assert ram_row["Laptop A"] == 8
    assert ram_row["Laptop B"] == 16
    price_row = next(row for row in result["table"] if row["spec"] == "price")
    assert price_row["Laptop A"] == 50000.0
    assert price_row["Laptop B"] == 90000.0
