"""Load data/products.json into the SQL tables.

Run:  python -m scripts.seed
Idempotent — running it twice will not duplicate products.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Brand, Category, Product, Review  # noqa: E402

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "products.json"


def slugify(value: str) -> str:
    return "-".join(value.lower().split())


def get_or_create(db, model, name: str):
    obj = db.execute(select(model).where(model.name == name)).scalar_one_or_none()
    if obj:
        return obj
    obj = model(name=name, slug=slugify(name))
    db.add(obj)
    db.flush()
    return obj


def main() -> None:
    if not DATA_FILE.exists():
        raise SystemExit(f"Missing {DATA_FILE}. Add product data first.")

    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    db = SessionLocal()
    created = skipped = 0

    try:
        for item in payload:
            existing = db.execute(
                select(Product).where(Product.sku == item["sku"])
            ).scalar_one_or_none()
            if existing:
                skipped += 1
                continue

            category = get_or_create(db, Category, item["category"])
            brand = get_or_create(db, Brand, item["brand"])

            product = Product(
                sku=item["sku"],
                name=item["name"],
                category_id=category.id,
                brand_id=brand.id,
                price=item["price"],
                discount_pct=item.get("discount_pct", 0),
                stock=item.get("stock", 0),
                rating=item.get("rating", 0),
                review_count=len(item.get("reviews", [])),
                image_url=item.get("image_url"),
                specs=item.get("specs", {}),
            )
            db.add(product)
            db.flush()

            for review in item.get("reviews", []):
                db.add(
                    Review(
                        product_id=product.id,
                        author=review.get("author"),
                        rating=review.get("rating"),
                        body=review["body"],
                    )
                )
            created += 1

        db.commit()
        print(f"Seed complete. Created {created} products, skipped {skipped} existing.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
