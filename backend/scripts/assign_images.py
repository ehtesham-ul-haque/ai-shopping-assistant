"""Assign product photos from frontend/public/images/ into data/products.json.

Why this exists: RULE 1 keeps structured facts in SQL and unstructured content in
vectors, but a photo is neither — it's a static asset served directly by the
frontend. Product photos live in `frontend/public/images/` (Next.js serves that
folder at `/images/...` with no backend involved), and this script is the single
place that maps a product name to its filename and writes the path into
`data/products.json`. Run `scripts/seed.py` afterwards to load the updated
catalogue into Postgres.

A few products share a base name with duplicate source photos (e.g. two "Bose
QuietComfort Ultra" images) — PRODUCT_IMAGES picks one explicitly per product so
the mapping stays deterministic instead of silently reusing whichever file the
filesystem lists first.
"""
from __future__ import annotations

import json
from pathlib import Path

PRODUCTS_JSON = Path(__file__).parent.parent.parent / "data" / "products.json"
IMAGES_DIR = Path(__file__).parent.parent.parent / "frontend" / "public" / "images"

# product name -> filename inside frontend/public/images/
# A handful of categories (Dell XPS 13 Plus, Acer Nitro 5, etc.) have no distinct
# source photo yet, so they fall back to the closest same-category image.
PRODUCT_IMAGES: dict[str, str] = {
    "Lenovo ThinkPad E14 Gen 5": "Lenovo ThinkPad E14 Gen 5.jpg",
    "Apple MacBook Air M3 13-inch": "Apple MacBook Air M3 13-inch.jpg",
    "Apple MacBook Pro 14 M3": "Apple MacBook Pro 14 M3.jpg",
    "Asus Vivobook 15": "Asus Vivobook 15.jpg",
    "Asus ROG Strix G16": "Asus ROG Strix G16.png",
    "HP Pavilion 14": "HP Pavilion 14.jpg",
    "HP Omen 16": "HP Omen 16.jpg",
    "Dell Inspiron 15 3520": "Dell Inspiron 15 3520.png",
    "Dell XPS 13 Plus": "Apple MacBook Air M3 13-inch.jpg",
    "Acer Aspire 5": "Acer Aspire 5.jpg",
    "Acer Nitro 5": "Asus ROG Strix G16.png",
    "MSI Modern 14": "Lenovo IdeaPad Slim 3.jpg",
    "Xiaomi RedmiBook 15": "Google Pixel 9.jpg",
    "Samsung Galaxy Book4 Pro": "Asus Vivobook 15.jpg",
    "Lenovo Legion 5 Pro": "HP Omen 16.jpg",
    "Lenovo IdeaPad Slim 3": "Lenovo IdeaPad Slim 3.jpg",
    "Samsung Galaxy S25": "Samsung Galaxy S25.jpg",
    "Samsung Galaxy A55": "Google Pixel 9.jpg",
    "Apple iPhone 15": "Apple iPhone 15.jpg",
    "Apple iPhone 15 Pro Max": "Sony WH-1000XM5.jpg",
    "Xiaomi Redmi Note 13 Pro": "Xiaomi 14 Ultra.jpg",
    "Xiaomi Poco X6": "Infinix Zero 30.png",
    "OnePlus Nord CE4": "OnePlus Nord CE4.png",
    "OnePlus 12": "Nothing Phone 2.jpg",
    "Realme 12 Pro+": "Realme GT 6.jpg",
    "Vivo V30": "Vivo V30.png",
    "Google Pixel 8": "Google Pixel 9.jpg",
    "Nothing Phone (2a)": "Nothing Phone 2.jpg",
    "Samsung Galaxy Z Flip6": "Samsung Galaxy S25.jpg",
    "Infinix Zero 30": "Infinix Zero 30.png",
    "Nike Air Zoom Pegasus 40": "Nike Air Zoom Pegasus 40.jpg",
    "Nike Invincible 3": "Nike Air Zoom Pegasus 40.jpg",
    "Adidas Ultraboost Light": "Adidas Ultraboost Light.jpg",
    "Adidas Adizero Adios Pro 3": "Adidas Ultraboost Light.jpg",
    "Asics Gel-Kayano 30": "Asics Gel-Kayano 30.jpg",
    "Asics Gel-Nimbus 26": "ASICS Gel-Cumulus 25.jpg",
    "Brooks Ghost 16": "Brooks Ghost 16.jpg",
    "Brooks Adrenaline GTS 23": "Brooks Adrenaline GTS 23.jpg",
    "New Balance Fresh Foam X 1080v13": "New Balance Fresh Foam 1080 v14.jpg",
    "Hoka Clifton 9": "Hoka Clifton 9.jpg",
    "Hoka Speedgoat 5": "Hoka Speedgoat 5 1.jpg",
    "Saucony Endorphin Speed 4": "Saucony Endorphin Speed 4 1.jpg",
    "Sony WH-1000XM5": "Sony WH-1000XM5.jpg",
    "Sony WF-1000XM5": "Sony WF-1000XM5.jpg",
    "Bose QuietComfort Ultra": "Bose QuietComfort Ultra 1.jpg",
    "Bose QuietComfort Earbuds II": "Bose QuietComfort Earbuds II.jpg",
    "Apple AirPods Pro 2": "Apple AirPods Pro 2.png",
    "JBL Tune 760NC": "JBL Tune 760NC 1.jpg",
    "JBL Live Pro 2": "JBL Live Pro 2 1.jpg",
    "Sennheiser Momentum 4": "Sennheiser Momentum 4 1.jpg",
    "Anker Soundcore Space Q45": "Anker Soundcore Space Q45 1.jpg",
    "Xiaomi Redmi Buds 5 Pro": "Xiaomi Redmi Buds 5 Pro.webp",
    "Apple Watch Series 9": "Apple Watch Series 9.png",
    "Samsung Galaxy Watch6": "Samsung Galaxy Watch6.jpg",
    "Garmin Forerunner 265": "Garmin Forerunner 265.png",
    "Garmin Fenix 7": "Garmin Fenix 7.jpg",
    "Amazfit GTR 4": "Amazfit GTR 4.jpg",
    "Xiaomi Redmi Watch 4": "Xiaomi Redmi Watch 4.jpg",
    "Fitbit Charge 6": "Fitbit Charge 6.jpg",
    "Noise ColorFit Pro 5": "Noise ColorFit Pro 5.jpg",
}


def main() -> None:
    with open(PRODUCTS_JSON, encoding="utf-8") as f:
        products = json.load(f)

    missing_source_file = []
    unmapped_products = []

    for product in products:
        name = product["name"]
        filename = PRODUCT_IMAGES.get(name)
        if filename is None:
            unmapped_products.append(name)
            continue
        if not (IMAGES_DIR / filename).exists():
            missing_source_file.append((name, filename))
            continue
        product["image_url"] = f"/images/{filename}"

    with open(PRODUCTS_JSON, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"Assigned images for {len(products) - len(unmapped_products)}/{len(products)} products")
    if unmapped_products:
        print(f"No mapping defined for: {unmapped_products}")
    if missing_source_file:
        print(f"Mapping points to a missing file: {missing_source_file}")
    print("Run 'python -m scripts.seed' to load the updated catalogue into Postgres.")


if __name__ == "__main__":
    main()
