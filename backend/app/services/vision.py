"""Vision pipeline: uploaded image -> structured attributes -> product matches.

Why structured JSON instead of a plain caption (CLAUDE.md RULE 4):
a caption like "a running shoe" throws away colour, material and style, so a white
shoe and a black shoe become identical in the vector space. By forcing the vision
model to emit fields we can (a) filter in SQL on category and (b) build a much richer
search phrase for the vector step.
"""
from __future__ import annotations

import base64
import io
import json
import logging
from pathlib import Path

from PIL import Image

from app.config import settings
from app.services.openrouter import chat_completion, extract_text

logger = logging.getLogger(__name__)

VISION_SYSTEM_PROMPT = """You analyse product photographs for a shopping search engine.

Return ONLY a JSON object, no markdown fences, no commentary, with these keys:
{
  "category":      "single best product category, e.g. Laptop, Smartphone, Running Shoe",
  "product_type":  "more specific type",
  "brand_guess":   "brand name if a logo is clearly visible, else null",
  "colors":        ["primary colour", "secondary colour"],
  "materials":     ["visible material"],
  "attributes":    ["notable visual features"],
  "search_phrase": "one natural-language sentence describing this product as a shopper would",
  "confidence":    0.0
}

If the image is not a product, set category to "unknown" and confidence to 0."""


def encode_image(path: str | Path) -> str:
    """Downscale then base64-encode. Smaller images cost fewer input tokens."""
    with Image.open(path) as img:
        img = img.convert("RGB")
        img.thumbnail((settings.max_image_px, settings.max_image_px))
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


async def analyse_image(path: str | Path) -> tuple[dict, dict]:
    """Send the image to Kimi K2.5 and get structured attributes back.

    Returns (analysis, raw_response) — the raw response carries token usage so
    the caller (which holds a DB session) can log it via services.costs.
    """
    b64 = encode_image(path)
    response = await chat_completion(
        [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Analyse this product image."},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                    },
                ],
            },
        ],
        model=settings.vision_model,
        temperature=0.1,
        max_tokens=500,
    )

    raw = extract_text(response).strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(raw), response
    except json.JSONDecodeError:
        logger.warning("Vision model returned non-JSON: %s", raw[:200])
        return {"category": "unknown", "search_phrase": raw[:300], "confidence": 0.0}, response
